import secrets
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import cast, func, or_, select
from sqlalchemy.types import Date
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, EXTERNAL_SOURCES, Application, Category, ChatMessage, Company, Job, ParseStatus, Role, User
from ..schemas import JobOwnerOut, Page, UserOut
from .. import login_guard
from ..security import hash_password, require
from ..services.automation import today_vn
from ..services import report as rp
from .auth import anonymize_member, purge_candidate
from .jobs import clear_caches, overview

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_only = require(Role.admin)


@router.get("/users", response_model=list[UserOut])
def list_users(role: Role | None = None, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    stmt = select(User).order_by(User.created_at.desc())
    if role:
        stmt = stmt.where(User.role == role)
    return db.scalars(stmt).all()


class ActiveIn(BaseModel):
    is_active: bool


@router.patch("/users/{user_id}", response_model=UserOut)
def set_active(user_id: int, body: ActiveIn, me: User = Depends(admin_only), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy người dùng")
    if u.id == me.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể tự khóa tài khoản của mình")
    u.is_active = body.is_active
    db.commit()
    return u


def _other_user(db: Session, user_id: int, me: User) -> User:
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy người dùng")
    if u.id == me.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Dùng trang Hồ sơ cá nhân cho tài khoản của chính bạn")
    return u


@router.post("/users/{user_id}/password")
def reset_password(user_id: int, me: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Người dùng quên mật khẩu (hệ thống không gửi email): cấp mật khẩu tạm, mọi phiên cũ mất hiệu lực, gỡ khóa đăng nhập
    do nhập sai. Mật khẩu tạm chỉ trả về một lần để quản trị chuyển cho người dùng; người dùng nên đổi ngay."""
    u = _other_user(db, user_id, me)
    if not u.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Tài khoản đang bị khóa — mở khóa trước khi cấp mật khẩu tạm")
    temp = secrets.token_urlsafe(9)
    u.password_hash, u.password_changed_at = hash_password(temp), datetime.now(timezone.utc)
    db.commit()
    login_guard.reset(u.email)
    return {"temp_password": temp}


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, me: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Xóa tài khoản theo yêu cầu của người dùng (NĐ 13/2023): ứng viên -> xóa hẳn cùng mọi dữ liệu như khi tự xóa;
    nhà tuyển dụng -> xóa thông tin cá nhân, khóa đăng nhập, giữ tin và lịch sử tuyển dụng của công ty."""
    u = _other_user(db, user_id, me)
    if u.role == Role.admin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không xóa tài khoản quản trị")
    if u.role == Role.candidate:
        purge_candidate(db, u)
    else:
        anonymize_member(db, u)
    db.commit()


@router.get("/stats")
def stats(days: int = Query(30, ge=7, le=180), _: User = Depends(admin_only), db: Session = Depends(get_db)):
    def by(col):
        return {str(k.value if hasattr(k, "value") else k): v for k, v in db.execute(select(col, func.count()).group_by(col)).all()}

    # ngày theo giờ Việt Nam (CSDL lưu UTC)
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    start = datetime.now(tz).date() - timedelta(days=days - 1)
    since = datetime.combine(start, time.min, tzinfo=tz)

    def per_day(model):
        d = cast(func.timezone("Asia/Ho_Chi_Minh", model.created_at), Date)
        return {str(k): v for k, v in db.execute(select(d, func.count()).where(model.created_at >= since).group_by(d)).all()}
    series = {"users": per_day(User), "cvs": per_day(CV), "applications": per_day(Application)}
    timeline = [{"date": str(start + timedelta(days=i)), **{k: v.get(str(start + timedelta(days=i)), 0) for k, v in series.items()}}
                for i in range(days)]
    return {
        "users_by_role": by(User.role),
        "jobs_open": db.scalar(select(func.count()).where(Job.is_open.is_(True))),
        "jobs_total": db.scalar(select(func.count(Job.id))),
        "jobs_by_category": by(Job.category),
        "cvs_by_status": by(CV.parse_status),
        "cvs_by_method": by(CV.parse_method),
        "applications_by_status": by(Application.status),
        "avg_score": db.scalar(select(func.avg(Application.score))),
        "timeline": timeline,
        "companies": db.scalar(select(func.count(Company.id))),
        "users_locked": db.scalar(select(func.count()).where(User.is_active.is_(False))),
        "jobs_by_source": by(Job.source),
        "chat": {"questions": db.scalar(select(func.count()).where(ChatMessage.role == "user")),
                 "by_source": {str(k): v for k, v in db.execute(
                     select(ChatMessage.source, func.count()).where(ChatMessage.role == "assistant")
                     .group_by(ChatMessage.source)).all()}},
        "recent_users": [{"id": u.id, "full_name": u.full_name, "email": u.email, "role": u.role.value,
                          "created_at": u.created_at.isoformat()}
                         for u in db.scalars(select(User).order_by(User.created_at.desc()).limit(6))],
        "top_companies": [{"name": n, "jobs": j, "applications": a} for n, j, a in db.execute(
            select(Company.name, func.count(func.distinct(Job.id)), func.count(Application.id))
            .join(Job, Job.company_id == Company.id).outerjoin(Application, Application.job_id == Job.id)
            .group_by(Company.id).order_by(func.count(Application.id).desc(), func.count(func.distinct(Job.id)).desc())
            .limit(5)).all()],
        "skills_gap": skills_gap(db),
        # quy trình tuyển dụng toàn hệ thống (phễu, thời gian, phỏng vấn, thư mời) — cùng cách tính với báo cáo của NTD
        "pipeline": rp.build(db, db.scalars(select(Application)).all(), per_job=False),
    }


def skills_gap(db: Session, top: int = 10) -> list[dict]:
    """Cung - cầu kỹ năng: kỹ năng được tin đang mở yêu cầu nhiều nhất và tỷ lệ CV (đã phân tích) có kỹ năng đó."""
    demand = overview(db)["top_skills"][:top]  # dùng lại số liệu trang chủ (cache 5 phút)
    cvs = [{x.lower() for x in (p or {}).get("technical_skills") or []}
           for p in db.scalars(select(CV.parsed).where(CV.parse_status == ParseStatus.done))]
    return [{"skill": d["skill"], "jobs": d["count"],
             "cv_share": (sum(d["skill"] in c for c in cvs) / len(cvs)) if cvs else None} for d in demand]


@router.get("/jobs", response_model=Page)
def all_jobs(q: str | None = None, state: str = Query("all", pattern="^(all|open|closed)$"), source: str | None = None,
             page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
             _: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Quản lý tin tuyển dụng toàn hệ thống (kể cả tin đã đóng)."""
    stmt = select(Job)
    if q:
        stmt = stmt.where(or_(Job.title.ilike(f"%{q.strip()}%"), Job.location.ilike(f"%{q.strip()}%")))
    if state != "all":
        stmt = stmt.where(Job.is_open.is_(state == "open"))
    if source == "external":  # mọi nguồn việc làm ngoài
        stmt = stmt.where(Job.source.in_(EXTERNAL_SOURCES))
    elif source:
        stmt = stmt.where(Job.source == source)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Job.created_at.desc(), Job.id.desc()).offset((page - 1) * size).limit(size)).all()
    return Page(total=total, items=[JobOwnerOut.model_validate(r) for r in rows])


class JobState(BaseModel):
    is_open: bool


@router.patch("/jobs/{job_id}", response_model=JobOwnerOut)
def set_job_state(job_id: int, body: JobState, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Ẩn (đóng) hoặc mở lại tin vi phạm/hết hạn."""
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    if body.is_open and job.deadline and job.deadline < today_vn():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Tin đã quá hạn nộp hồ sơ — nhà tuyển dụng cần gia hạn trước khi mở lại")
    job.is_open = body.is_open
    db.commit()
    clear_caches()  # số liệu trang chủ đổi
    return job


class CategoryIO(BaseModel):
    slug: str
    name: str


@router.get("/categories", response_model=list[CategoryIO])
def categories(db: Session = Depends(get_db)):  # công khai: giao diện cần để lọc
    return [CategoryIO(slug=c.slug, name=c.name) for c in db.scalars(select(Category).order_by(Category.name))]


@router.put("/categories", response_model=CategoryIO)
def upsert_category(body: CategoryIO, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    c = db.get(Category, body.slug) or Category(slug=body.slug)
    c.name = body.name
    db.add(c)
    db.commit()
    return body


@router.delete("/categories/{slug}", status_code=204)
def delete_category(slug: str, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    cat = db.get(Category, slug)
    if not cat:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy nhóm ngành")
    if db.scalar(select(func.count()).where(Job.category == slug)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Nhóm ngành đang có tin tuyển dụng, không thể xóa")
    db.delete(cat)
    db.commit()


# ---- nguồn việc làm ngoài (services/sources) ----
def _run(r) -> dict:
    return {"source": r.source, "started_at": r.started_at, "finished_at": r.finished_at, "trigger": r.trigger,
            "fetched": r.fetched, "created": r.created, "updated": r.updated, "closed": r.closed, "error": r.error,
            "queries": r.queries}


@router.get("/sources")
def sources_status(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Nguồn việc làm ngoài: số tin đang mở, lượt đồng bộ gần đây, lịch đồng bộ và từ khóa tự tìm hiện tại (tổng hợp từ CV,
    chỉ gồm kỹ năng/nhóm ngành có ở nhiều ứng viên)."""
    from ..config import settings
    from ..services import sources as src
    count = lambda *w: dict(db.execute(select(Job.source, func.count()).where(Job.source.in_(src.EXTERNAL), *w)  # noqa: E731
                                       .group_by(Job.source)).all())
    open_, total, runs = count(Job.is_open.is_(True)), count(), src.last_syncs(db)
    return {"enabled": settings.external_sync, "hours": settings.external_sync_hours, "running": src.is_running(),
            "queries": src.skill_queries(db),
            "sources": [{"source": k, "name": v["name"], "url": v["url"], "open": open_.get(k, 0), "total": total.get(k, 0),
                         "last": next((_run(r) for r in runs if r.source == k), None)} for k, v in src.SOURCES.items()],
            "runs": [_run(r) for r in runs]}


@router.post("/sources/sync", status_code=202)
def sources_sync(bg: BackgroundTasks, _: User = Depends(admin_only)):
    """Đồng bộ ngay (ngoài lịch). Nguồn có giới hạn số lần gọi (Remotive) vẫn được giữ khoảng cách tối thiểu."""
    from ..services import sources as src
    if src.is_running():
        raise HTTPException(status.HTTP_409_CONFLICT, "Đang đồng bộ — đợi lượt hiện tại xong")
    bg.add_task(src.run, "admin")
    return {"started": True}

