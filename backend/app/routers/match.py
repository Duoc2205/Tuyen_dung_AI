from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, ParseStatus, Role, User
from ..schemas import JobOut
from ..security import require
from ..services.recommend import recommend_jobs

router = APIRouter(prefix="/api/match", tags=["match"])


class JobMatch(BaseModel):
    job: JobOut
    score: float
    breakdown: dict


@router.get("/jobs", response_model=list[JobMatch])
def jobs_for_cv(cv_id: int, category: str | None = None, k: int = Query(20, ge=1, le=50),
                user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Gợi ý việc làm cho CV: truy hồi bằng pgvector rồi xếp hạng lại bằng thuật toán có giải thích."""
    cv = db.get(CV, cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    if cv.parse_status != ParseStatus.done or cv.embedding is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "CV chưa phân tích xong")
    return [JobMatch(job=JobOut.model_validate(j), score=b["total"], breakdown=b)
            for j, b in recommend_jobs(db, cv, k=k, category=category)]
