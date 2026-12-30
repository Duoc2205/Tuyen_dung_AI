"""Luồng xử lý CV sau khi tải lên: đọc (OCR nếu cần) -> ẩn danh -> trích xuất -> lưu -> thông báo.

Chạy nền (BackgroundTasks); phần nặng chạy trong threadpool để không chặn event loop.
Trích xuất: LLM kèm trích dẫn (tdai.extract_llm) khi có ANTHROPIC_API_KEY; không có khóa hoặc LLM lỗi -> bộ quy tắc (tdai.parser).
Sau trích xuất: embedding CV (pgvector) + gợi ý nhóm ngành (kNN trên tin đã biết).
"""
import logging

from starlette.concurrency import run_in_threadpool

from tdai.anonymize import anonymize_cv
from tdai.extract_llm import extract as llm_extract
from tdai.parser import CVParser
from tdai.readers import read_cv

from ..config import settings
from ..db import SessionLocal
from ..models import CV, ParseStatus
from ..realtime import notify
from . import llm

log = logging.getLogger(__name__)
_parser = None


def _get_parser():
    global _parser
    if _parser is None:
        _parser = CVParser()
    return _parser


def extract(anon: str) -> tuple[dict, str]:
    """Trả (parsed, method). Ưu tiên LLM có kiểm tra trích dẫn; dự phòng bằng quy tắc."""
    if settings.llm_extract and settings.anthropic_api_key:
        try:
            return llm_extract(anon, llm.complete_json), "llm"
        except Exception:
            log.exception("Trích xuất LLM lỗi, dùng bộ quy tắc")
    return _get_parser().parse(anon), "rule"


def _process(cv_id: int, owner_name: str) -> tuple[int, dict]:
    """Ba bước: (1) đánh dấu đang xử lý, (2) đọc file + ẩn danh + trích xuất + embedding — phần nặng, chạy KHÔNG giữ kết
    nối CSDL (nhiều CV cùng lúc không làm cạn pool kết nối của các yêu cầu khác), (3) ghi kết quả, nhóm ngành, chấm lại."""
    with SessionLocal() as db:
        cv = db.get(CV, cv_id)
        if cv is None:                      # CV đã bị chủ sở hữu xóa trước khi kịp xử lý
            return None, {}
        cv.parse_status = ParseStatus.processing
        path = cv.file_path
        db.commit()

    error = vec = None
    try:
        text, method = read_cv(path)
        if not text.strip():
            raise ValueError("Không đọc được nội dung CV (file rỗng hoặc ảnh quá mờ)")
        # che cả họ tên chủ tài khoản — bản ẩn danh là bản duy nhất đưa vào xử lý/LLM
        anon, _ = anonymize_cv(text, [owner_name] if owner_name else [])
        parsed, parse_method = extract(anon)
        parsed.pop("experience_ranges", None)
        try:  # embedding: lỗi ở đây không làm hỏng kết quả trích xuất
            from .embedding import embed_cv
            vec = embed_cv(parsed, anon[:300])
        except Exception:
            log.exception("Không tính được embedding cho CV %s", cv_id)
    except Exception as e:  # lỗi của một CV không được làm sập worker
        log.exception("Xử lý CV %s lỗi", cv_id)
        error = str(e)[:500]

    with SessionLocal() as db:
        cv = db.get(CV, cv_id)
        if cv is None:                      # bị xóa trong lúc đang phân tích
            return None, {}
        if error:
            cv.parse_status, cv.parse_error = ParseStatus.failed, error
        else:
            cv.text_anonymized = anon
            cv.parsed = {**parsed, "read_method": method}
            cv.parse_method = parse_method
            if vec is not None:
                cv.embedding = vec
                try:
                    from .recommend import suggest_categories
                    cv.category_suggestions = suggest_categories(db, vec, text=anon)
                except Exception:
                    log.exception("Không gợi ý được nhóm ngành cho CV %s", cv_id)
            cv.parse_status, cv.parse_error = ParseStatus.done, None
            try:  # phân tích lại CV -> cập nhật điểm các hồ sơ đã nộp bằng CV này
                from .scoring import rescore
                rescore(db, cv_id=cv.id)
            except Exception:
                log.exception("Không chấm lại được hồ sơ của CV %s", cv_id)
        db.commit()
        return cv.owner_id, {"cv_id": cv.id, "status": cv.parse_status.value, "error": cv.parse_error}


async def process_cv(cv_id: int, owner_name: str):
    owner_id, payload = await run_in_threadpool(_process, cv_id, owner_name)
    if owner_id is not None:
        await notify(owner_id, "cv_parsed", payload)
