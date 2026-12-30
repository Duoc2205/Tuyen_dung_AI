"""Gợi ý việc làm và nhóm ngành cho CV.

Hai bước (truy hồi rồi xếp hạng lại):
  1. pgvector: lấy N tin đang mở gần CV nhất theo cosine embedding (nhanh, dùng chỉ mục vector)
  2. xếp hạng lại bằng score_cv_job (kỹ năng, học vấn, kinh nghiệm, độ tương đồng ngữ nghĩa) -> có giải thích
Nhóm ngành: kNN trên các tin đã biết trong CSDL (tdai.industry, cùng thuật toán với thực nghiệm).
Tin từ trang ngoài chỉ gợi ý cho CV cùng nhóm ngành (industry_ok) — đo ở scripts/eval/eval_sources.py.
"""
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from tdai.industry import TUNED, IndustryKNN, align

from ..models import CV, EXTERNAL_SOURCES, Job
from .scoring import score_cv_job


def industry_ok(job, cats: list | None) -> bool:
    """Tin từ trang ngoài chỉ đưa vào gợi ý / báo việc của CV khi nhóm ngành của tin nằm trong top-3 nhóm ngành gợi ý cho CV
    (kNN). Tin ngoài không có yêu cầu học vấn, kinh nghiệm có cấu trúc nên điểm thuật toán kém phân biệt hơn, dễ chen vào
    gợi ý của ngành khác. Tin trong hệ thống và CV chưa có nhóm ngành gợi ý: không lọc."""
    if job.source not in EXTERNAL_SOURCES or not cats:
        return True
    return job.category in {c["category"] for c in cats}


def nearest_jobs(db: Session, vec, n=100, only_open=True, where=()):
    dist = Job.embedding.cosine_distance(vec)
    stmt = select(Job, (1 - dist).label("sim")).where(Job.embedding.is_not(None), *where)
    if only_open:
        stmt = stmt.where(Job.is_open.is_(True))
    return db.execute(stmt.order_by(dist).limit(n)).all()


def recommend_jobs(db: Session, cv: CV, k=20, n=100, category: str | None = None, subcategory: str | None = None,
                   work_type: str | None = None, origin: str | None = None):
    """Bộ lọc (nhóm ngành, lĩnh vực con, hình thức, nguồn) áp ngay trong truy vấn vector — không lọc sau N tin gần nhất,
    nên lĩnh vực nhỏ vẫn đủ kết quả. Thứ hạng vẫn do score_cv_job."""
    if cv.embedding is None:
        return []
    where = []
    for col, val in ((Job.category, category), (Job.subcategory, subcategory), (Job.work_type, work_type)):
        if val:
            where.append(col == val)
    if origin == "internal":
        where.append(Job.source.not_in(EXTERNAL_SOURCES))
    elif origin == "external":
        where.append(Job.source.in_(EXTERNAL_SOURCES))
    out = []
    for job, sim in nearest_jobs(db, cv.embedding, n, where=where):
        if not category and not industry_ok(job, cv.category_suggestions):
            continue  # ứng viên tự chọn nhóm ngành thì không lọc thêm
        br = score_cv_job(cv.parsed or {}, job, semantic=float(sim))
        out.append((job, br))
    out.sort(key=lambda x: -x[1]["total"])
    return out[:k]


def nearest_cvs(db: Session, job: Job, n=300) -> list[tuple[int, dict, float]]:
    """CV gần tin nhất (pgvector) của ứng viên bật báo việc và còn hoạt động (tin ngoài: chỉ CV cùng nhóm ngành, industry_ok):
    [(owner_id, parsed, sim)] — dữ liệu thuần, dùng được sau khi đóng phiên CSDL."""
    from ..models import ParseStatus, Role, User
    if job.embedding is None:
        return []
    dist = CV.embedding.cosine_distance(job.embedding)
    rows = db.execute(select(CV.owner_id, CV.parsed, CV.category_suggestions, (1 - dist).label("sim"))
                      .join(User, User.id == CV.owner_id)
                      .where(CV.embedding.is_not(None), CV.parse_status == ParseStatus.done, User.role == Role.candidate,
                             User.is_active.is_(True), User.job_alerts.is_(True))
                      .order_by(dist).limit(n)).all()
    return [(r.owner_id, r.parsed or {}, float(r.sim)) for r in rows if industry_ok(job, r.category_suggestions)]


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


def suggest_categories(db: Session, vec, top=3, text: str | None = None):
    """kNN nhóm ngành trên các tin đã biết trong CSDL, cùng cấu hình đã hiệu chỉnh trên val (tdai.industry.TUNED):
    k láng giềng gần nhất (pgvector), phiếu sim^p, chia theo cỡ nhóm^alpha. Chỉ dùng tin trong hệ thống (VietJobs, NTD đăng):
    nhóm ngành của tin nguồn ngoài do chính kNN này gán nên không làm "tin đã biết".
    text: văn bản CV — CV tiếng Anh được dời về phía JD tiếng Việt trước khi tìm (tdai.industry.align); tin thì bỏ trống."""
    if text:
        vec = align(vec, text)
    k = TUNED["k"]
    rows = db.execute(select(Job.source_id, Job.id, Job.category, Job.embedding)
                      .where(Job.embedding.is_not(None), Job.category.is_not(None), Job.source.not_in(EXTERNAL_SOURCES))
                      .order_by(Job.embedding.cosine_distance(vec)).limit(k)).all()
    if not rows:
        return None
    knn = IndustryKNN(**TUNED).fit(np.stack([np.asarray(r.embedding) for r in rows]), [r.category for r in rows],
                                   [r.source_id or f"job_{r.id}" for r in rows], class_counts=class_counts(db))
    return knn.predict(np.asarray(vec)[None, :], top=top)[0]["top"]
