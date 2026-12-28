"""Tự động hóa việc lặp lại trong quy trình tuyển dụng — chạy định kỳ (main.lifespan) và ngay khi có sự kiện.

Nguyên tắc đề cương: hệ thống chỉ hỗ trợ, KHÔNG tự quyết định tuyển hay loại. Vì vậy chỉ tự động:
  - sàng lọc sơ bộ (tùy chọn theo tin): hồ sơ "Đã nộp" đạt điểm >= auto_review_min -> "Đang xem xét" (không bao giờ tự từ chối);
  - nhắc lịch phỏng vấn trước 24 giờ cho ứng viên và nhà tuyển dụng;
  - đóng tin khi quá hạn nộp hồ sơ và báo cho nhà tuyển dụng;
  - lời mời nhận việc quá hạn trả lời: báo cho cả hai bên (trạng thái giữ nguyên — NTD quyết định gia hạn hay kết thúc);
  - đến giờ theo lịch: lấy tin mới từ các nguồn việc làm ngoài (services/sources).
Mỗi hàm nghiệp vụ trả danh sách sự kiện (user_id, loại, dữ liệu) để gửi thông báo sau khi commit.
"""
import asyncio
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Application, ApplicationEvent, AppStatus, Job

log = logging.getLogger(__name__)
VN = timezone(timedelta(hours=7))  # hạn nộp tính theo ngày giờ Việt Nam
REMIND_BEFORE = timedelta(hours=24)


def today_vn() -> date:
    return datetime.now(VN).date()


def auto_review(db: Session, job: Job) -> list[tuple]:
    """Sàng lọc sơ bộ một tin: chỉ chuyển "Đã nộp" -> "Đang xem xét" cho hồ sơ đạt ngưỡng do NTD đặt."""
    if job.auto_review_min is None or not job.is_open:
        return []
    apps = db.scalars(select(Application).where(Application.job_id == job.id, Application.status == AppStatus.submitted,
                                                Application.score >= job.auto_review_min)).all()
    out = []
    for a in apps:
        a.status = AppStatus.reviewing
        db.add(ApplicationEvent(application_id=a.id, actor="system", type="status",
                                data={"from": "submitted", "to": "reviewing", "auto": True, "threshold": job.auto_review_min}))
        out.append((a.candidate_id, "application_status",
                    {"application_id": a.id, "job_id": job.id, "job_title": job.title, "status": "reviewing", "auto": True}))
    return out


def close_expired(db: Session, today: date) -> list[tuple]:
    out = []
    for job in db.scalars(select(Job).where(Job.is_open.is_(True), Job.deadline.is_not(None), Job.deadline < today)).all():
        job.is_open = False
        if job.created_by:
            out.append((job.created_by, "job_closed", {"job_id": job.id, "job_title": job.title, "reason": "deadline",
                                                      "deadline": job.deadline.isoformat()}))
    return out


def due_reminders(db: Session, now: datetime) -> list[tuple]:
    out = []
    apps = db.scalars(select(Application).where(Application.status == AppStatus.interview,
                                                Application.interview_at.is_not(None), Application.interview_reminded_at.is_(None),
                                                Application.interview_at > now, Application.interview_at <= now + REMIND_BEFORE)).all()
    for a in apps:
        a.interview_reminded_at = now
        data = {"application_id": a.id, "job_id": a.job_id, "job_title": a.job.title, "at": a.interview_at.isoformat(),
                "location": a.interview_location}
        out.append((a.candidate_id, "interview_reminder", data))
        if a.job.created_by:
            out.append((a.job.created_by, "interview_reminder", {**data, "for": "recruiter"}))
    return out


def expired_offers(db: Session, now: datetime) -> list[tuple]:
    today = now.astimezone(VN).date()
    out = []
    for a in db.scalars(select(Application).where(Application.status == AppStatus.offered, Application.offer_deadline.is_not(None),
                                                  Application.offer_deadline < today, Application.offer_expired_at.is_(None))).all():
        a.offer_expired_at = now
        db.add(ApplicationEvent(application_id=a.id, actor="system", type="offer_expired",
                                data={"deadline": a.offer_deadline.isoformat()}))
        data = {"application_id": a.id, "job_id": a.job_id, "job_title": a.job.title, "deadline": a.offer_deadline.isoformat()}
        out.append((a.candidate_id, "offer_expired", data))
        if a.job.created_by:
            out.append((a.job.created_by, "offer_expired", {**data, "for": "recruiter"}))
    return out


def run_once(db: Session, now: datetime | None = None) -> list[tuple]:
    """Một lượt tự động hóa (đã commit). Đóng tin quá hạn trước để không sàng lọc cho tin đã đóng."""
    now = now or datetime.now(timezone.utc)
    events = close_expired(db, now.astimezone(VN).date())
    events += due_reminders(db, now)
    events += expired_offers(db, now)
    for job in db.scalars(select(Job).where(Job.is_open.is_(True), Job.auto_review_min.is_not(None))).all():
        events += auto_review(db, job)
    db.commit()
    if any(e[1] == "job_closed" for e in events):
        from ..routers.jobs import clear_caches
        clear_caches()
    return events


async def send(events: list[tuple]):
    from ..realtime import notify
    for uid, kind, data in events:
        await notify(uid, kind, data)


async def tick(now: datetime | None = None) -> list[tuple]:
    from starlette.concurrency import run_in_threadpool

    from ..db import SessionLocal

    def work():
        with SessionLocal() as db:
            return run_once(db, now)
    events = await run_in_threadpool(work)
    await send(events)
    return events


_sync_task = None  # giữ tham chiếu lượt đồng bộ nguồn ngoài đang chạy (asyncio chỉ giữ tham chiếu yếu)


async def maybe_sync_sources(now: datetime | None = None):
    """Đến giờ đồng bộ theo lịch (EXTERNAL_SYNC_HOURS) -> chạy một lượt lấy tin nguồn ngoài ở tác vụ riêng (lượt dài: gọi mạng
    + mã hóa vector), không chặn các việc tự động khác."""
    global _sync_task
    from starlette.concurrency import run_in_threadpool

    from ..config import settings
    from ..db import SessionLocal
    from . import sources
    if not settings.external_sync or sources.is_running() or (_sync_task and not _sync_task.done()):
        return

    def check():
        with SessionLocal() as db:
            return sources.due(db, now or datetime.now(timezone.utc))
    if await run_in_threadpool(check):
        _sync_task = asyncio.create_task(sources.run("schedule"))


async def loop(interval: int):
    """Chạy nền suốt vòng đời ứng dụng; lỗi một lượt không dừng vòng lặp."""
    await asyncio.sleep(10)
    while True:
        try:
            ev = await tick()
            if ev:
                log.info("Tự động hóa: %d sự kiện", len(ev))
            await maybe_sync_sources()
        except Exception:
            log.exception("Lượt tự động hóa lỗi")
        await asyncio.sleep(interval)
