"""Embedding CV/JD cho hệ thống (cùng mô hình và cách dựng văn bản với thực nghiệm: tdai.embed).

Mô hình nạp lười (lần gọi đầu) vì tốn RAM/thời gian; dùng chung một instance trong tiến trình.
"""
import threading

from sqlalchemy import select

from tdai.embed import Encoder, cv_struct_text, jd_struct_text

from ..config import settings
from ..models import Job

_enc = None
_lock = threading.Lock()
# Số lượt chạy mô hình cùng lúc: torch trên CPU đã tự dùng nhiều luồng cho một lượt; nhiều lượt chạy song song chỉ tranh
# CPU làm lượt nào cũng chậm (đo bằng Locust: 7 tin mới + 14 CV cùng lúc). Lượt phải chờ thì chờ ở đây, không giữ kết nối CSDL.
_infer = threading.BoundedSemaphore(settings.embed_concurrency)


class _Limited:
    """Bọc Encoder: mọi lời gọi encode đi qua semaphore."""
    def __init__(self, enc: Encoder):
        self._enc = enc

    def encode(self, *a, **kw):
        with _infer:
            return self._enc.encode(*a, **kw)

    def __getattr__(self, name):
        return getattr(self._enc, name)


def encoder() -> Encoder:
    global _enc
    with _lock:
        if _enc is None:
            _enc = _Limited(Encoder(settings.embed_model))
    return _enc


def job_struct(job: Job) -> dict:
    return {"title": job.title, "skills": [s.lower() for s in job.skills or []],
            "text": f"{job.title}. {job.requirements} {job.description}"}


def _cv_rec(parsed: dict, summary: str) -> dict:
    return {"title": parsed.get("title"), "technical_skills": parsed.get("technical_skills") or [],
            "experience": [], "education": [], "summary": summary}


def embed_cv(parsed: dict, summary: str = "") -> list[float]:
    return encoder().encode([cv_struct_text(_cv_rec(parsed, summary))], "cv")[0].tolist()


def embed_cvs(parsed_list: list[dict], summary: str = ""):
    """Mã hóa nhiều bản CV trong MỘT lần gọi mô hình (nhanh hơn gọi lần lượt), trả mảng (n, d)."""
    return encoder().encode([cv_struct_text(_cv_rec(p, summary)) for p in parsed_list], "cv")


def embed_jobs(jobs: list[Job]):
    if not jobs:
        return
    vecs = encoder().encode([jd_struct_text(job_struct(j)) for j in jobs], "jd")
    for j, v in zip(jobs, vecs):
        j.embedding = v.tolist()


def embed_missing_jobs(db, batch=256) -> int:
    n = 0
    while True:
        jobs = db.scalars(select(Job).where(Job.embedding.is_(None)).limit(batch)).all()
        if not jobs:
            return n
        embed_jobs(jobs)
        db.commit()
        n += len(jobs)
        print(f"  ... {n}", flush=True)
