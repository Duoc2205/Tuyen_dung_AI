import time
from collections import Counter

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Category, Company, Job, Role, SavedJob, User
from ..schemas import JobIn, JobOut, Page
from ..security import require

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("", response_model=Page)
def list_jobs(q: str | None = None, category: str | None = None, location: str | None = None,
              salary_min: float | None = Query(None, ge=0), exp_max: int | None = Query(None, ge=0),
              sort: str = Query("new", pattern="^(new|salary)$"),
              page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    """Danh sách tin đang mở (công khai), lọc từ khóa/nhóm ngành/địa điểm/lương/kinh nghiệm.
    Đây là tìm kiếm thường; gợi ý theo CV (thuật toán so khớp) nằm ở /api/match."""
    stmt = select(Job).where(Job.is_open.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.requirements.ilike(like)))
    if category:
        stmt = stmt.where(Job.category == category)
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
    if salary_min is not None:  # tin có mức lương (tối đa, hoặc tối thiểu nếu không ghi tối đa) đạt mức mong muốn
        stmt = stmt.where(func.coalesce(Job.salary_max, Job.salary_min) >= salary_min)
    if exp_max is not None:
        stmt = stmt.where(Job.exp_months <= exp_max)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    order = ((func.coalesce(Job.salary_max, Job.salary_min).desc().nulls_last(), Job.id.desc()) if sort == "salary"
             else (Job.created_at.desc(), Job.id.desc()))
    rows = db.scalars(stmt.order_by(*order).offset((page - 1) * size).limit(size)).all()
    return Page(total=total, items=[JobOut.model_validate(r) for r in rows])


_OVERVIEW: dict = {"at": 0.0, "data": None}
OVERVIEW_TTL = 300  # giây — trang chủ công khai, tránh quét toàn bộ tin mỗi lượt xem


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    """Số liệu công khai cho trang chủ (tính từ tin đang mở, cache 5 phút): số tin, nhóm ngành, ứng viên,
    tin theo nhóm ngành, lương trung bình theo nhóm ngành, địa điểm và kỹ năng được tuyển nhiều nhất."""
    now = time.monotonic()
    if _OVERVIEW["data"] is not None and now - _OVERVIEW["at"] < OVERVIEW_TTL:
        return _OVERVIEW["data"]
    open_ = Job.is_open.is_(True)
    by_cat = db.execute(select(Job.category, func.count()).where(open_).group_by(Job.category)
                        .order_by(func.count().desc())).all()
    # lương: điểm giữa khoảng (hoặc mức duy nhất được ghi), triệu VND/tháng; chỉ nhóm có >= 20 tin ghi lương
    mid = (func.coalesce(Job.salary_min, Job.salary_max) + func.coalesce(Job.salary_max, Job.salary_min)) / 2
    sal = db.execute(select(Job.category, func.avg(mid), func.count()).where(open_, mid.is_not(None))
                     .group_by(Job.category)).all()
    locs, skills = Counter(), Counter()
    for loc, sk in db.execute(select(Job.location, Job.skills).where(open_)):
        locs.update({x.strip() for x in (loc or "").split(",") if x.strip()})
        skills.update({x.strip().lower() for x in sk or [] if 2 <= len(x.strip()) <= 30})
    data = {"jobs_open": db.scalar(select(func.count()).where(open_)),
            "companies": db.scalar(select(func.count(Company.id))),
            "categories": db.scalar(select(func.count(Category.slug))),
            "candidates": db.scalar(select(func.count()).where(User.role == Role.candidate)),
            "by_category": [{"category": c, "count": n} for c, n in by_cat if c],
            "salary_by_category": sorted(({"category": c, "avg": round(float(a), 1), "count": n}
                                          for c, a, n in sal if c and n >= 20), key=lambda r: -r["avg"]),
            "top_locations": [{"location": k, "count": n} for k, n in locs.most_common(8)],
            "top_skills": [{"skill": k, "count": n} for k, n in skills.most_common(15)]}
    _OVERVIEW.update(at=now, data=data)
    return data


@router.get("/mine", response_model=list[JobOut])
def my_jobs(user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    return db.scalars(select(Job).where(Job.company_id == user.company_id).order_by(Job.created_at.desc())).all()


@router.get("/saved", response_model=list[JobOut])
def saved_jobs(user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Việc làm ứng viên đã lưu, mới lưu trước (gồm cả tin đã đóng để ứng viên biết)."""
    rows = db.scalars(select(SavedJob).where(SavedJob.user_id == user.id)
                      .order_by(SavedJob.created_at.desc(), SavedJob.id.desc())).unique().all()
    return [r.job for r in rows]


@router.put("/{job_id}/save", status_code=204)
def save_job(job_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Lưu tin (gọi lại nhiều lần vẫn chỉ lưu một bản)."""
    if not db.get(Job, job_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    if not db.scalar(select(SavedJob.id).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)):
        db.add(SavedJob(user_id=user.id, job_id=job_id))
        db.commit()


@router.delete("/{job_id}/save", status_code=204)
def unsave_job(job_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Bỏ lưu tin."""
    row = db.scalar(select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id))
    if row:
        db.delete(row)
        db.commit()


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    return job


@router.get("/{job_id}/similar", response_model=list[JobOut])
def similar_jobs(job_id: int, k: int = Query(6, ge=1, le=20), db: Session = Depends(get_db)):
    """Việc làm tương tự: láng giềng gần nhất theo embedding (pgvector), cùng cách với gợi ý theo CV."""
    from ..services.recommend import nearest_jobs
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    if job.embedding is None:
        return []
    return [j for j, _ in nearest_jobs(db, job.embedding, n=k + 1) if j.id != job.id][:k]


@router.post("", response_model=JobOut, status_code=201)
def create_job(body: JobIn, bg: BackgroundTasks, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    job = Job(**body.model_dump(), company_id=user.company_id, created_by=user.id, source="user")
    db.add(job)
    db.commit()
    _OVERVIEW["data"] = None  # số liệu trang chủ đổi
    bg.add_task(_embed_job, job.id)
    bg.add_task(_alert_candidates, job.id)  # chạy sau khi đã có vector của tin
    return job


@router.post("/check")
def check_job_draft(body: JobIn, job_id: int | None = None, user: User = Depends(require(Role.recruiter)),
                    db: Session = Depends(get_db)):
    """Kiểm tra tin trước khi đăng/lưu: câu chữ phân biệt đối xử, độ đầy đủ, so với tin tương tự (kỹ năng, lương,
    kinh nghiệm, nhóm ngành) và số ứng viên phù hợp trong hệ thống. Chỉ gợi ý — NTD tự quyết định sửa hay không."""
    from ..services.job_check import check_job
    return check_job(db, body, exclude_id=job_id)


async def _alert_candidates(job_id: int):
    """Tin mới -> báo (Socket.IO + chuông) cho ứng viên có CV đạt điểm phù hợp. Điểm do thuật toán so khớp tính."""
    from starlette.concurrency import run_in_threadpool

    from ..config import settings
    from ..db import SessionLocal
    from ..realtime import notify
    from ..services.recommend import candidates_for_job

    def find():
        with SessionLocal() as db:
            job = db.get(Job, job_id)
            if not job or not job.is_open:
                return None, []
            return job.title, candidates_for_job(db, job, settings.job_alert_min_score, settings.job_alert_max)
    title, hits = await run_in_threadpool(find)
    for uid, score in hits:
        await notify(uid, "job_match", {"job_id": job_id, "job_title": title, "score": round(score, 4)})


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
    _OVERVIEW["data"] = None  # số liệu trang chủ đổi
    bg.add_task(_embed_job, job.id)
    return job


@router.delete("/{job_id}", status_code=204)
def close_job(job_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Đóng tin (không xóa cứng để giữ lịch sử ứng tuyển)."""
    _own_job(job_id, user, db).is_open = False
    db.commit()
    _OVERVIEW["data"] = None  # số liệu trang chủ đổi
