from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Job, Role, User
from ..schemas import JobIn, JobOut, Page
from ..security import require

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("", response_model=Page)
def list_jobs(q: str | None = None, category: str | None = None, mine: bool = False,
              page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
              db: Session = Depends(get_db)):
    """Danh sách tin đang mở (công khai). Lọc từ khóa đơn giản ở đây; gợi ý theo CV nằm ở /api/match."""
    stmt = select(Job).where(Job.is_open.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.requirements.ilike(like)))
    if category:
        stmt = stmt.where(Job.category == category)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Job.created_at.desc(), Job.id.desc()).offset((page - 1) * size).limit(size)).all()
    return Page(total=total, items=[JobOut.model_validate(r) for r in rows])


@router.get("/mine", response_model=list[JobOut])
def my_jobs(user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    return db.scalars(select(Job).where(Job.company_id == user.company_id).order_by(Job.created_at.desc())).all()


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    return job


@router.post("", response_model=JobOut, status_code=201)
def create_job(body: JobIn, bg: BackgroundTasks, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    job = Job(**body.model_dump(), company_id=user.company_id, created_by=user.id, source="user")
    db.add(job)
    db.commit()
    bg.add_task(_embed_job, job.id)
    return job


def _embed_job(job_id: int):
    """Tính vector cho tin mới/sửa (chạy nền) để tin xuất hiện trong gợi ý việc làm; chấm lại hồ sơ của tin."""
    from ..db import SessionLocal
    from ..services.embedding import embed_jobs
    from ..services.scoring import rescore
    with SessionLocal() as db:
        job = db.get(Job, job_id)
        if job:
            embed_jobs([job])
            rescore(db, job_id=job.id)  # tin đã sửa -> chấm lại hồ sơ đã nộp theo yêu cầu mới
            db.commit()


def _own_job(job_id: int, user: User, db: Session) -> Job:
    job = db.get(Job, job_id)
    if not job or job.company_id != user.company_id:  # nhà tuyển dụng chỉ thấy tin của công ty mình
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    return job


@router.put("/{job_id}", response_model=JobOut)
def update_job(job_id: int, body: JobIn, bg: BackgroundTasks, user: User = Depends(require(Role.recruiter)),
               db: Session = Depends(get_db)):
    job = _own_job(job_id, user, db)
    for k, v in body.model_dump().items():
        setattr(job, k, v)
    job.embedding = None  # nội dung đổi -> tính lại vector
    db.commit()
    bg.add_task(_embed_job, job.id)
    return job


@router.delete("/{job_id}", status_code=204)
def close_job(job_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Đóng tin (không xóa cứng để giữ lịch sử ứng tuyển)."""
    _own_job(job_id, user, db).is_open = False
    db.commit()
