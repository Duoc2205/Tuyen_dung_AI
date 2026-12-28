"""Gợi ý việc làm và nhóm ngành cho CV.

Hai bước (truy hồi rồi xếp hạng lại):
  1. pgvector: lấy N tin đang mở gần CV nhất theo cosine embedding (nhanh, dùng chỉ mục vector)
  2. xếp hạng lại bằng score_cv_job (kỹ năng, học vấn, kinh nghiệm, độ tương đồng ngữ nghĩa) -> có giải thích
Nhóm ngành: kNN trên các tin đã biết trong CSDL (tdai.industry, cùng thuật toán với thực nghiệm).
"""
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from tdai.industry import TUNED, IndustryKNN

from ..models import CV, EXTERNAL_SOURCES, Job
from .scoring import score_cv_job


def nearest_jobs(db: Session, vec, n=100, only_open=True):
    dist = Job.embedding.cosine_distance(vec)
    stmt = select(Job, (1 - dist).label("sim")).where(Job.embedding.is_not(None))
    if only_open:
        stmt = stmt.where(Job.is_open.is_(True))
    return db.execute(stmt.order_by(dist).limit(n)).all()


def recommend_jobs(db: Session, cv: CV, k=20, n=100, category: str | None = None):
    if cv.embedding is None:
        return []
    rows = nearest_jobs(db, cv.embedding, n)
    out = []
    for job, sim in rows:
        if category and job.category != category:
            continue
        br = score_cv_job(cv.parsed or {}, job, semantic=float(sim))
        out.append((job, br))
    out.sort(key=lambda x: -x[1]["total"])
    return out[:k]


def nearest_cvs(db: Session, job: Job, n=300) -> list[tuple[int, dict, float]]:
    """CV gần tin nhất (pgvector) của ứng viên bật báo việc và còn hoạt động: [(owner_id, parsed, sim)] — dữ liệu thuần,
    dùng được sau khi đóng phiên CSDL."""
    from ..models import ParseStatus, Role, User
    if job.embedding is None:
        return []
    dist = CV.embedding.cosine_distance(job.embedding)
    rows = db.execute(select(CV.owner_id, CV.parsed, (1 - dist).label("sim")).join(User, User.id == CV.owner_id)
                      .where(CV.embedding.is_not(None), CV.parse_status == ParseStatus.done, User.role == Role.candidate,
                             User.is_active.is_(True), User.job_alerts.is_(True))
                      .order_by(dist).limit(n)).all()
    return [(r.owner_id, r.parsed or {}, float(r.sim)) for r in rows]


def rank_candidates(job: Job, rows: list[tuple[int, dict, float]], min_score: float, limit: int) -> list[tuple[int, float]]:
    """Chấm lại bằng score_cv_job, mỗi ứng viên lấy CV điểm cao nhất (chỉ tính toán, không truy vấn CSDL)."""
    best: dict[int, float] = {}
    for owner, parsed, sim in rows:
        total = score_cv_job(parsed, job, semantic=sim)["total"]
        if total >= min_score and total > best.get(owner, -1):
            best[owner] = total
    return sorted(best.items(), key=lambda x: -x[1])[:limit]


_CLASS_COUNTS: dict = {"at": 0.0, "data": None}


def class_counts(db: Session) -> dict:
    """Số tin mỗi nhóm ngành (có vector) — để hiệu chỉnh cỡ nhóm trong kNN; cache 10 phút."""
    import time

    from sqlalchemy import func
    if _CLASS_COUNTS["data"] is None or time.monotonic() - _CLASS_COUNTS["at"] > 600:
        rows = db.execute(select(Job.category, func.count()).where(Job.embedding.is_not(None), Job.category.is_not(None),
                                                                   Job.source.not_in(EXTERNAL_SOURCES))
                          .group_by(Job.category)).all()
        _CLASS_COUNTS.update(at=time.monotonic(), data={c: n for c, n in rows})
    return _CLASS_COUNTS["data"]


def suggest_categories(db: Session, vec, top=3):
    """kNN nhóm ngành trên các tin đã biết trong CSDL, cùng cấu hình đã hiệu chỉnh trên val (tdai.industry.TUNED):
    k láng giềng gần nhất (pgvector), phiếu sim^p, chia theo cỡ nhóm^alpha. Chỉ dùng tin trong hệ thống (VietJobs, NTD đăng):
    nhóm ngành của tin nguồn ngoài do chính kNN này gán nên không làm "tin đã biết"."""
    k = TUNED["k"]
    rows = db.execute(select(Job.source_id, Job.id, Job.category, Job.embedding)
                      .where(Job.embedding.is_not(None), Job.category.is_not(None), Job.source.not_in(EXTERNAL_SOURCES))
                      .order_by(Job.embedding.cosine_distance(vec)).limit(k)).all()
    if not rows:
        return None
    knn = IndustryKNN(**TUNED).fit(np.stack([np.asarray(r.embedding) for r in rows]), [r.category for r in rows],
                                   [r.source_id or f"job_{r.id}" for r in rows], class_counts=class_counts(db))
    return knn.predict(np.asarray(vec)[None, :], top=top)[0]["top"]
