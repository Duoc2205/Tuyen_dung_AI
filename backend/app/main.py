"""Điểm vào backend.  Chạy dev:  uvicorn app.main:asgi --reload --app-dir backend

`asgi` = FastAPI + Socket.IO (đường dẫn /socket.io).
"""
from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, update

from .config import settings
from .db import SessionLocal, init_db
from .models import CV, Category, Job, ParseStatus, Role, User
from .realtime import sio
from .routers import admin, applications, auth, chat, cvs, interviews, jobs, match, notifications, talent
from .security import hash_password
from .validation import handler as validation_handler

CATEGORIES = [  # 16 nhóm ngành VietJobs
    "công_nghệ_thông_tin_kỹ_thuật_số", "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng", "marketing_truyền_thông_quảng_cáo_nội_dung",
    "tài_chính_kế_toán_ngân_hàng_bảo_hiểm", "nhân_sự_hành_chính_pháp_chế_tư_vấn", "sản_xuất_lao_động_phổ_thông_cơ_khí",
    "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí", "xây_dựng_kiến_trúc_bất_động_sản", "du_lịch_nhà_hàng_khách_sạn_dịch_vụ",
    "logistics_vận_tải_chuỗi_cung_ứng", "kỹ_thuật_điện_điện_tử_viễn_thông", "giáo_dục_đào_tạo_nghiên_cứu",
    "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học", "ngôn_ngữ_dịch_thuật", "nông_nghiệp_năng_lượng_môi_trường", "nhóm_nghề_khác",
]


def seed():
    with SessionLocal() as db:
        for slug in CATEGORIES:
            if not db.get(Category, slug):
                name = slug.replace("_", " ")
                db.add(Category(slug=slug, name=name[0].upper() + name[1:]))
        email, pw = settings.admin_email, settings.admin_password  # đọc cả từ .env (os.getenv thì không)
        if email and pw and not db.scalar(select(User).where(User.role == Role.admin)):
            db.add(User(email=email.lower(), password_hash=hash_password(pw), full_name="Quản trị viên", role=Role.admin))
        # backend chạy một tiến trình: lúc khởi động không còn tác vụ phân tích nào đang chạy -> CV còn "đang phân tích"
        # là do lần chạy trước bị dừng giữa chừng; để nguyên thì CV kẹt mãi (không xóa, không ứng tuyển được)
        db.execute(update(CV).where(CV.parse_status.in_([ParseStatus.pending, ParseStatus.processing]))
                   .values(parse_status=ParseStatus.failed,
                           parse_error="Máy chủ khởi động lại khi đang phân tích — hãy bấm Phân tích lại"))
        db.execute(update(Job).where(Job.source == "user", Job.work_type.is_(None)).values(work_type="full_time"))
        fill_subcategories(db)
        db.commit()


def fill_subcategories(db, batch: int = 5000) -> int:
    """Tin chưa có lĩnh vực con (tin nạp trước khi có tdai.taxonomy) -> gán theo tiêu đề/kỹ năng. Đổi bảng từ khóa thì
    đặt lại cột subcategory = NULL rồi khởi động lại để gán lại."""
    from tdai.taxonomy import subcategory
    n = 0
    while rows := db.execute(select(Job.id, Job.category, Job.title, Job.skills)
                             .where(Job.subcategory.is_(None), Job.category.is_not(None)).limit(batch)).all():
        db.execute(update(Job), [{"id": r.id, "subcategory": subcategory(r.category, r.title, r.skills)} for r in rows])
        n += len(rows)
    return n


def warm_up():
    """Nạp sẵn mô hình embedding + bộ trích xuất + bộ nhận dạng ý định của chatbot (mất ~8 s) ngay khi khởi động, để CV/tìm việc đầu tiên không phải chờ."""
    import logging
    try:
        from .services import chat_intent
        from .services.cv_pipeline import _get_parser
        from .services.embedding import encoder
        encoder().encode(["khởi động"], "cv")
        _get_parser()
        chat_intent._model()
    except Exception:  # không có mô hình (vd. môi trường test) thì để nạp lười như cũ
        logging.getLogger(__name__).exception("warm_up lỗi")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.app_env == "prod" and (bad := settings.production_problems()):
        raise RuntimeError("Cấu hình chưa an toàn để triển khai: " + "; ".join(bad))
    init_db()
    seed()
    if settings.warm_up:
        import threading
        threading.Thread(target=warm_up, daemon=True).start()
    task = None
    if settings.automation_interval > 0:
        import asyncio

        from .services.automation import loop
        task = asyncio.create_task(loop(settings.automation_interval))
    yield
    if task:
        task.cancel()


app = FastAPI(title="Hệ thống tuyển dụng thông minh", version="0.1.0", lifespan=lifespan)
app.add_exception_handler(RequestValidationError, validation_handler)  # lỗi dữ liệu 422 bằng tiếng Việt
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth, jobs, cvs, applications, interviews, talent, admin, match, chat, notifications):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


asgi = socketio.ASGIApp(sio, other_asgi_app=app)
