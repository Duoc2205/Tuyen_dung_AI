import time
from collections import Counter

import numpy as np

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from tdai.taxonomy import OTHER, OTHER_NAME, SUBCATEGORIES, WORK_TYPES, subcategory as sub_of

from ..models import EXTERNAL_SOURCES, Category, Company, Job, Role, SavedJob, User
from ..schemas import JobIn, JobOut, JobOwnerOut, Page
from ..security import require

router = APIRouter(prefix="/api/jobs", tags=["jobs"])
WORK_TYPE_RX = "^(" + "|".join(WORK_TYPES) + ")$"


@router.get("", response_model=Page)
def list_jobs(q: str | None = None, category: str | None = None, location: str | None = None,
              salary_min: float | None = Query(None, ge=0), exp_max: int | None = Query(None, ge=0),
              subcategory: str | None = None, work_type: str | None = Query(None, pattern=WORK_TYPE_RX),
              origin: str | None = Query(None, pattern="^(internal|external)$"),
              sort: str = Query("new", pattern="^(new|salary)$"),
              page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    """Danh sách tin đang mở (công khai), lọc từ khóa/nhóm ngành/lĩnh vực con/hình thức làm việc/nguồn/địa điểm/lương/kinh nghiệm.
    Đây là tìm kiếm thường; gợi ý theo CV (thuật toán so khớp) nằm ở /api/match."""
    stmt = _scope(select(Job).where(Job.is_open.is_(True)), work_type, origin)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.requirements.ilike(like)))
    if category:
        stmt = stmt.where(Job.category == category)
        if subcategory:
            stmt = stmt.where(Job.subcategory == subcategory)
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
    if salary_min is not None:  # tin có mức lương (tối đa, hoặc tối thiểu nếu không ghi tối đa) đạt mức mong muốn
        stmt = stmt.where(func.coalesce(Job.salary_max, Job.salary_min) >= salary_min)
    if exp_max is not None:
        stmt = stmt.where(Job.exp_months <= exp_max)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    order = ((func.coalesce(Job.salary_max, Job.salary_min).desc().nulls_last(), Job.id.desc()) if sort == "salary"
             else (Job.created_at.desc(), Job.id.desc()))
    if origin is None:  # xem chung: tin trong hệ thống trước, tin trang ngoài (mới lấy về, thường "mới" hơn) sau
        order = (Job.source.in_(EXTERNAL_SOURCES), *order)
    rows = db.scalars(stmt.order_by(*order).offset((page - 1) * size).limit(size)).all()
    return Page(total=total, items=[JobOut.model_validate(r) for r in rows])


def _scope(stmt, work_type: str | None, origin: str | None):
    if work_type:
        stmt = stmt.where(Job.work_type == work_type)
    if origin == "internal":
        stmt = stmt.where(Job.source.not_in(EXTERNAL_SOURCES))
    elif origin == "external":
        stmt = stmt.where(Job.source.in_(EXTERNAL_SOURCES))
    return stmt


_FACETS: dict = {}


@router.get("/facets")
def facets(work_type: str | None = Query(None, pattern=WORK_TYPE_RX), origin: str | None = Query(None, pattern="^(internal|external)$"),
           db: Session = Depends(get_db)):
    """Bộ đếm cho trang tìm việc (công khai, cache 5 phút): số tin đang mở theo nhóm ngành -> lĩnh vực con (bấm một lĩnh vực
    ra các lĩnh vực con của ngành đó), theo hình thức làm việc và theo nguồn."""
    key, now = (work_type, origin), time.monotonic()
    hit = _FACETS.get(key)
    if hit and now - hit[0] < OVERVIEW_TTL:
        return hit[1]
    open_ = Job.is_open.is_(True)
    rows = db.execute(_scope(select(Job.category, Job.subcategory, func.count()).where(open_, Job.category.is_not(None)),
                             work_type, origin).group_by(Job.category, Job.subcategory)).all()
    cats: dict[str, dict] = {}
    for cat, sub, n in rows:
        c = cats.setdefault(cat, {"category": cat, "count": 0, "subs": {}})
        c["count"] += n
        c["subs"][sub or OTHER] = c["subs"].get(sub or OTHER, 0) + n
    for c in cats.values():
        names = {s: name for s, name, _ in SUBCATEGORIES.get(c["category"], [])} | {OTHER: OTHER_NAME}
        c["subs"] = sorted(({"slug": s, "name": names.get(s, s), "count": n} for s, n in c["subs"].items()),
                           key=lambda x: (x["slug"] == OTHER, -x["count"]))
    by_type = dict(db.execute(_scope(select(Job.work_type, func.count()).where(open_), None, origin).group_by(Job.work_type)).all())
    by_src = dict(db.execute(_scope(select(Job.source, func.count()).where(open_), work_type, None)
                             .where(Job.source.in_(EXTERNAL_SOURCES)).group_by(Job.source)).all())
    data = {"total": sum(c["count"] for c in cats.values()), "all_work_types": sum(by_type.values()),
            "categories": sorted(cats.values(), key=lambda c: -c["count"]),
            "work_types": [{"slug": k, "name": v, "count": by_type.get(k, 0)} for k, v in WORK_TYPES.items()],
            "sources": [{"source": k, "count": by_src.get(k, 0)} for k in EXTERNAL_SOURCES]}
    _FACETS[key] = (now, data)
    return data


def clear_caches():
    """Dữ liệu tin đổi -> bỏ cache số liệu trang chủ, thị trường, bộ đếm lĩnh vực."""
    _OVERVIEW["data"] = None
    _MARKET.clear()
    _FACETS.clear()


_OVERVIEW: dict = {"at": 0.0, "data": None}
OVERVIEW_TTL = 300  # giây — trang chủ công khai, tránh quét toàn bộ tin mỗi lượt xem


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    """Số liệu công khai cho trang chủ (tính từ tin đang mở, cache 5 phút): số tin, nhóm ngành, ứng viên,
    tin theo nhóm ngành, lương trung bình theo nhóm ngành, địa điểm và kỹ năng được tuyển nhiều nhất."""
    now = time.monotonic()
    if _OVERVIEW["data"] is not None and now - _OVERVIEW["at"] < OVERVIEW_TTL:
        return _OVERVIEW["data"]
    open_ = and_(Job.is_open.is_(True), Job.source.not_in(EXTERNAL_SOURCES))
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
            "external_open": db.scalar(select(func.count()).where(Job.is_open.is_(True), Job.source.in_(EXTERNAL_SOURCES))),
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


_MARKET: dict = {}
EXP_BANDS = [(0, 0, "Không yêu cầu"), (1, 11, "Dưới 1 năm"), (12, 35, "1–2 năm"), (36, 59, "3–4 năm"), (60, 10**6, "Từ 5 năm")]


def _quant(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0, "p25": None, "median": None, "p75": None}
    q = np.quantile(xs, [.25, .5, .75])
    return {"n": len(xs), "p25": round(float(q[0]), 1), "median": round(float(q[1]), 1), "p75": round(float(q[2]), 1)}


@router.get("/market")
def market(category: str | None = None, db: Session = Depends(get_db)):
    """Thị trường việc làm (công khai, cache 5 phút theo nhóm ngành): lương (triệu/tháng, điểm giữa khoảng lương)
    theo kinh nghiệm và nhóm ngành, kỹ năng/địa điểm tuyển nhiều, yêu cầu học vấn và kinh nghiệm. Thống kê mô tả trên tin đang mở."""
    if category and not db.get(Category, category):  # khóa bộ nhớ đệm chỉ là nhóm ngành có thật (không phình theo chuỗi lạ)
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy nhóm ngành")
    now = time.monotonic()
    hit = _MARKET.get(category)
    if hit and now - hit[0] < OVERVIEW_TTL:
        return hit[1]
    stmt = select(Job.category, Job.location, Job.skills, Job.salary_min, Job.salary_max, Job.exp_months, Job.edu_min
                  ).where(Job.is_open.is_(True), Job.source.not_in(EXTERNAL_SOURCES))
    if category:
        stmt = stmt.where(Job.category == category)
    rows = db.execute(stmt).all()
    n = len(rows)
    sal_all, by_band, by_cat = [], {b[2]: [] for b in EXP_BANDS}, {}
    band_n, edu, locs, skills = Counter(), Counter(), Counter(), Counter()
    for cat, loc, sk, lo, hi, exp, edu_min in rows:
        band = next(b[2] for b in EXP_BANDS if b[0] <= (exp or 0) <= b[1])
        band_n[band] += 1
        edu[edu_min or "khong_yeu_cau"] += 1
        locs.update({x.strip() for x in (loc or "").split(",") if x.strip()})
        skills.update({x.strip().lower() for x in sk or [] if 2 <= len(x.strip()) <= 30})
        if lo or hi:
            mid = ((lo or hi) + (hi or lo)) / 2
            if 0 < mid <= 200:  # bỏ giá trị bất thường (lỗi nhập đơn vị)
                sal_all.append(mid)
                by_band[band].append(mid)
                by_cat.setdefault(cat, []).append(mid)
    data = {
        "category": category, "jobs": n, "with_salary": len(sal_all),
        "salary": _quant(sal_all),
        "salary_by_experience": [{"band": b[2], **_quant(by_band[b[2]])} for b in EXP_BANDS],
        "salary_by_category": sorted(({"category": c, **_quant(v)} for c, v in by_cat.items() if c and len(v) >= 20),
                                     key=lambda r: -r["median"]) if not category else [],
        "experience": [{"band": b[2], "count": band_n[b[2]]} for b in EXP_BANDS],
        "education": [{"level": k, "count": v} for k, v in edu.most_common()],
        "top_skills": [{"skill": k, "count": v, "share": round(v / n, 3)} for k, v in skills.most_common(20)] if n else [],
        "top_locations": [{"location": k, "count": v} for k, v in locs.most_common(10)],
    }
    _MARKET[category] = (now, data)
    return data


@router.get("/mine", response_model=list[JobOwnerOut])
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


def check_input(db: Session, body: JobIn) -> None:
    """Lỗi dữ liệu tin trả 422 rõ ràng (không để CSDL từ chối thành lỗi 500)."""
    from ..services.automation import today_vn
    if body.category and not db.get(Category, body.category):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nhóm ngành không hợp lệ")
    if body.salary_min is not None and body.salary_max is not None and body.salary_min > body.salary_max:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Lương tối thiểu lớn hơn lương tối đa")
    if body.is_open and body.deadline and body.deadline < today_vn():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Hạn nộp hồ sơ đã qua — chọn hạn mới để mở tin")


@router.post("", response_model=JobOwnerOut, status_code=201)
def create_job(body: JobIn, bg: BackgroundTasks, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    check_input(db, body)
    job = Job(**body.model_dump(), company_id=user.company_id, created_by=user.id, source="user")
    job.subcategory = sub_of(job.category, job.title, job.skills)
    db.add(job)
    db.commit()
    clear_caches()  # số liệu trang chủ, thị trường, bộ đếm lĩnh vực đổi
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
    from ..services.recommend import nearest_cvs, rank_candidates

    def find():
        with SessionLocal() as db:
            job = db.get(Job, job_id)
            if not job or not job.is_open:
                return None, []
            rows = nearest_cvs(db, job)
        # chấm điểm (CPU) sau khi đã trả kết nối CSDL
        return job.title, rank_candidates(job, rows, settings.job_alert_min_score, settings.job_alert_max)
    title, hits = await run_in_threadpool(find)
    for uid, score in hits:
        await notify(uid, "job_match", {"job_id": job_id, "job_title": title, "score": round(score, 4)})


async def _embed_job(job_id: int):
    """Tính vector cho tin mới/sửa (chạy nền) để tin xuất hiện trong gợi ý việc làm; chấm lại hồ sơ của tin,
    rồi sàng lọc sơ bộ theo ngưỡng mới (nếu NTD bật) và báo cho ứng viên được chuyển trạng thái."""
    from starlette.concurrency import run_in_threadpool

    from ..db import SessionLocal
    from ..services.automation import auto_review, send
    from ..services.embedding import embed_jobs
    from ..services.scoring import rescore

    def work():
        with SessionLocal() as db:
            draft = db.get(Job, job_id)
        if not draft:
            return []
        embed_jobs([draft])  # chạy mô hình ngoài phiên CSDL (không giữ kết nối trong lúc tính)
        with SessionLocal() as db:
            job = db.get(Job, job_id)
            if not job:
                return []
            job.embedding = draft.embedding
            rescore(db, job_id=job.id)  # tin đã sửa -> chấm lại hồ sơ đã nộp theo yêu cầu mới
            events = auto_review(db, job)
            db.commit()
            return events
    await send(await run_in_threadpool(work))


def _own_job(job_id: int, user: User, db: Session) -> Job:
    job = db.get(Job, job_id)
    if not job or job.company_id != user.company_id:  # nhà tuyển dụng chỉ thấy tin của công ty mình
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    return job


@router.put("/{job_id}", response_model=JobOwnerOut)
def update_job(job_id: int, body: JobIn, bg: BackgroundTasks, user: User = Depends(require(Role.recruiter)),
               db: Session = Depends(get_db)):
    job = _own_job(job_id, user, db)
    check_input(db, body)
    for k, v in body.model_dump().items():
        setattr(job, k, v)
    job.subcategory = sub_of(job.category, job.title, job.skills)
    job.embedding = None  # nội dung đổi -> tính lại vector
    db.commit()
    clear_caches()  # số liệu trang chủ, thị trường, bộ đếm lĩnh vực đổi
    bg.add_task(_embed_job, job.id)
    return job


@router.delete("/{job_id}", status_code=204)
def close_job(job_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Đóng tin (không xóa cứng để giữ lịch sử ứng tuyển)."""
    _own_job(job_id, user, db).is_open = False
    db.commit()
    clear_caches()  # số liệu trang chủ, thị trường, bộ đếm lĩnh vực đổi
