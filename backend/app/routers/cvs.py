import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import CV, Application, ChatMessage, ParseStatus, Role, User
from ..schemas import CVOut
from ..security import require
from ..services.cv_pipeline import process_cv

router = APIRouter(prefix="/api/cvs", tags=["cvs"])
ALLOWED = {".pdf", ".docx", ".png", ".jpg", ".jpeg"}
# chữ ký đầu file: chặn file bị đổi đuôi (vd. .exe/.html đặt tên .pdf); DOCX là gói ZIP
MAGIC = {".pdf": (b"%PDF-",), ".docx": (b"PK\x03\x04",), ".png": (b"\x89PNG\r\n\x1a\n",),
         ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",)}


@router.post("", response_model=CVOut, status_code=201)
def upload_cv(bg: BackgroundTasks, file: UploadFile = File(...),
              user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Chỉ nhận PDF, DOCX, PNG, JPG")
    if db.scalar(select(func.count(CV.id)).where(CV.owner_id == user.id)) >= settings.max_cvs_per_user:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Mỗi tài khoản lưu tối đa {settings.max_cvs_per_user} CV — hãy xóa bớt CV cũ trước khi tải lên")
    data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"File vượt quá {settings.max_upload_mb} MB")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "File rỗng")
    if not data.startswith(MAGIC[ext]):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Nội dung file không đúng định dạng " + ext.upper().lstrip("."))
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.upload_dir / f"{uuid.uuid4().hex}{ext}"  # tên ngẫu nhiên: không lộ tên file gốc, không ghi đè
    path.write_bytes(data)
    cv = CV(owner_id=user.id, filename=Path(file.filename).name[:255], file_path=str(path))
    db.add(cv)
    db.commit()
    bg.add_task(process_cv, cv.id, user.full_name)
    return cv


@router.get("", response_model=list[CVOut])
def my_cvs(user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    return db.scalars(select(CV).where(CV.owner_id == user.id).order_by(CV.created_at.desc())).all()


@router.get("/{cv_id}", response_model=CVOut)
def get_cv(cv_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    cv = db.get(CV, cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    return cv


def remove_cv(db: Session, cv: CV) -> None:
    """Xóa CV khỏi CSDL và xóa file gốc trên đĩa (không commit)."""
    db.execute(delete(ChatMessage).where(ChatMessage.cv_id == cv.id))
    Path(cv.file_path).unlink(missing_ok=True)
    db.delete(cv)


@router.delete("/{cv_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cv(cv_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Ứng viên xóa CV của mình (cả file gốc, văn bản, kết quả trích xuất, hội thoại trợ lý).
    Không xóa khi CV đang phân tích hoặc đang gắn với hồ sơ ứng tuyển (phải rút hồ sơ trước)."""
    cv = get_cv(cv_id, user, db)
    if cv.parse_status in (ParseStatus.pending, ParseStatus.processing):
        raise HTTPException(status.HTTP_409_CONFLICT, "CV đang được phân tích, hãy thử lại sau ít giây")
    n = db.scalar(select(func.count(Application.id)).where(Application.cv_id == cv.id))
    if n:
        raise HTTPException(status.HTTP_409_CONFLICT, f"CV đang dùng cho {n} hồ sơ ứng tuyển — hãy rút hồ sơ trước khi xóa")
    remove_cv(db, cv)
    db.commit()


@router.post("/{cv_id}/reparse", response_model=CVOut)
def reparse(cv_id: int, bg: BackgroundTasks, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    cv = get_cv(cv_id, user, db)
    if cv.parse_status in (ParseStatus.pending, ParseStatus.processing):
        raise HTTPException(status.HTTP_409_CONFLICT, "CV đang được phân tích, hãy chờ kết quả")
    cv.parse_status = ParseStatus.pending
    db.commit()
    bg.add_task(process_cv, cv.id, user.full_name)
    return cv
