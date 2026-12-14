import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import CV, Role, User
from ..schemas import CVOut
from ..security import require
from ..services.cv_pipeline import process_cv

router = APIRouter(prefix="/api/cvs", tags=["cvs"])
ALLOWED = {".pdf", ".docx", ".png", ".jpg", ".jpeg"}


@router.post("", response_model=CVOut, status_code=201)
async def upload_cv(bg: BackgroundTasks, file: UploadFile = File(...),
                    user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Chỉ nhận PDF, DOCX, PNG, JPG")
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File vượt quá {settings.max_upload_mb} MB")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "File rỗng")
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


@router.post("/{cv_id}/reparse", response_model=CVOut)
def reparse(cv_id: int, bg: BackgroundTasks, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    cv = get_cv(cv_id, user, db)
    bg.add_task(process_cv, cv.id, user.full_name)
    return cv
