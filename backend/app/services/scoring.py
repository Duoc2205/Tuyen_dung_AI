"""Chấm điểm CV–JD: dùng chung mã với thực nghiệm (tdai.scoring) + chấm lại hồ sơ ứng tuyển.

Điểm lưu sẵn trong Application để NTD xếp hạng nhanh; khi đầu vào đổi (NTD sửa tin, ứng viên phân tích lại CV,
hiệu chỉnh trọng số) thì chấm lại để bảng xếp hạng không lệch. Thuật toán chấm — không dùng LLM.
"""
import numpy as np
from sqlalchemy import select

from tdai.scoring import SEM_HI, SEM_LO, WEIGHTS, score_cv_job, semantic_part  # noqa: F401

from ..models import CV, Application, Job, ParseStatus


def score_application(cv: CV, job: Job) -> dict:
    """Điểm + giải thích cho một cặp CV–tin (vector đã chuẩn hóa L2 -> tích vô hướng = cosine)."""
    sem = None
    if cv.embedding is not None and job.embedding is not None:
        sem = float(np.dot(np.asarray(cv.embedding), np.asarray(job.embedding)))
    return score_cv_job(cv.parsed, job, semantic=sem)


def rescore(db, *, job_id: int | None = None, cv_id: int | None = None) -> int:
    """Chấm lại các hồ sơ của một tin / một CV (bỏ trống cả hai = tất cả). Trả số hồ sơ đã cập nhật; chưa commit."""
    q = select(Application)
    if job_id is not None:
        q = q.where(Application.job_id == job_id)
    if cv_id is not None:
        q = q.where(Application.cv_id == cv_id)
    n = 0
    for app in db.scalars(q).all():
        cv, job = db.get(CV, app.cv_id), db.get(Job, app.job_id)
        if not cv or not job or cv.parse_status != ParseStatus.done or not cv.parsed:
            continue
        br = score_application(cv, job)
        app.score, app.score_breakdown = br["total"], br
        n += 1
    return n
