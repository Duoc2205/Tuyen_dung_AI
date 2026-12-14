"""Gợi ý việc làm và nhóm ngành cho CV.

Hai bước (truy hồi rồi xếp hạng lại):
  1. pgvector: lấy N tin đang mở gần CV nhất theo cosine embedding (nhanh, dùng chỉ mục vector)
  2. xếp hạng lại bằng score_cv_job (kỹ năng, học vấn, kinh nghiệm, độ tương đồng ngữ nghĩa) -> có giải thích
Nhóm ngành: kNN trên các tin đã biết trong CSDL (tdai.industry, cùng thuật toán với thực nghiệm).
"""
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from tdai.industry import IndustryKNN

from ..models import CV, Job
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


def suggest_categories(db: Session, vec, k=30, top=3):
    rows = db.execute(select(Job.source_id, Job.id, Job.category, Job.embedding)
                      .where(Job.embedding.is_not(None), Job.category.is_not(None))
                      .order_by(Job.embedding.cosine_distance(vec)).limit(k)).all()
    if not rows:
        return None
    knn = IndustryKNN(k=k).fit(np.stack([np.asarray(r.embedding) for r in rows]), [r.category for r in rows],
                               [r.source_id or f"job_{r.id}" for r in rows])
    return knn.predict(np.asarray(vec)[None, :], top=top)[0]["top"]
