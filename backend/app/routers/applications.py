from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, Application, Job, ParseStatus, Role, User
from ..realtime import notify
from ..schemas import ApplicationOut, ApplicationUpdate, ApplyIn
from ..security import require
from ..services.scoring import score_cv_job

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.post("", response_model=ApplicationOut, status_code=201)
async def apply(body: ApplyIn, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    job = db.get(Job, body.job_id)
    if not job or not job.is_open:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tin tuyển dụng không tồn tại hoặc đã đóng")
    cv = db.get(CV, body.cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    if cv.parse_status != ParseStatus.done:
        raise HTTPException(status.HTTP_409_CONFLICT, "CV chưa phân tích xong")
    if db.scalar(select(Application).where(Application.job_id == job.id, Application.candidate_id == user.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bạn đã ứng tuyển vị trí này")
    sem = None
    if cv.embedding is not None and job.embedding is not None:
        import numpy as np
        sem = float(np.dot(np.asarray(cv.embedding), np.asarray(job.embedding)))  # vector đã chuẩn hóa L2
    br = score_cv_job(cv.parsed, job, semantic=sem)
    app = Application(job_id=job.id, cv_id=cv.id, candidate_id=user.id, score=br["total"], score_breakdown=br)
    db.add(app)
    db.commit()
    if job.created_by:
        await notify(job.created_by, "new_application", {"job_id": job.id, "application_id": app.id, "score": app.score})
    return app


@router.get("/mine", response_model=list[ApplicationOut])
def my_applications(user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    return db.scalars(select(Application).where(Application.candidate_id == user.id)
                      .order_by(Application.created_at.desc())).all()


@router.get("/job/{job_id}", response_model=list[ApplicationOut])
def ranked_for_job(job_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Ứng viên của một tin, xếp theo điểm giảm dần (kèm giải thích trong score_breakdown)."""
    job = db.get(Job, job_id)
    if not job or job.company_id != user.company_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    return db.scalars(select(Application).where(Application.job_id == job_id)
                      .order_by(Application.score.desc().nulls_last(), Application.created_at)).all()


@router.patch("/{app_id}", response_model=ApplicationOut)
async def update_application(app_id: int, body: ApplicationUpdate, user: User = Depends(require(Role.recruiter)),
                             db: Session = Depends(get_db)):
    app = db.get(Application, app_id)
    job = db.get(Job, app.job_id) if app else None
    if not app or not job or job.company_id != user.company_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy hồ sơ ứng tuyển")
    changed = body.status is not None and body.status != app.status
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(app, k, v)
    db.commit()
    if changed:
        await notify(app.candidate_id, "application_status", {"application_id": app.id, "status": app.status.value})
    return app
