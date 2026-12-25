"""Quy trình tuyển dụng có kiểm soát: bước chuyển hợp lệ, vòng phỏng vấn, nhật ký hồ sơ, tệp lịch .ics.

Nguyên tắc đề cương: mọi quyết định chuyển bước là của nhà tuyển dụng (hoặc của ứng viên khi trả lời lời mời);
hệ thống chỉ chặn bước sai thứ tự, ghi nhật ký và báo cho các bên — không tự tuyển, không tự loại.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Application, ApplicationEvent, AppStatus, Interview, Job

S = AppStatus
STATUS_VI = {S.submitted: "Đã nộp", S.reviewing: "Đang xem xét", S.interview: "Phỏng vấn",
             S.offered: "Đã mời nhận việc", S.rejected: "Từ chối", S.hired: "Đã tuyển"}
# bước kế tiếp hợp lệ của từng trạng thái
FLOW: dict[AppStatus, set[AppStatus]] = {
    S.submitted: {S.reviewing, S.interview, S.rejected},
    S.reviewing: {S.interview, S.offered, S.rejected},
    S.interview: {S.offered, S.rejected},
    S.offered: {S.hired, S.rejected},       # hired: ứng viên nhận lời (hoặc NTD xác nhận ứng viên đã nhận lời)
    S.rejected: {S.reviewing},              # mở lại hồ sơ
    S.hired: set(),
}
REJECT_VI = {"skills": "Kỹ năng chưa đáp ứng", "experience": "Kinh nghiệm chưa phù hợp", "interview": "Kết quả phỏng vấn",
             "filled": "Vị trí đã tuyển đủ", "no_show": "Không tham gia phỏng vấn", "other": "Lý do khác"}
MODE_VI = {"onsite": "Trực tiếp", "online": "Trực tuyến", "phone": "Điện thoại"}
INTERNAL_KEYS = {"reason", "recommendation", "avg", "comment", "result"}  # không trả cho ứng viên


def move_error(app: Application, to: AppStatus) -> str | None:
    """Lý do không cho chuyển trực tiếp (PATCH/hàng loạt); None = được phép."""
    if to == app.status:
        return None
    if to not in FLOW[app.status]:
        return f"Không thể chuyển từ “{STATUS_VI[app.status]}” sang “{STATUS_VI[to]}”"
    if to == S.interview:
        return "Hãy hẹn lịch phỏng vấn để chuyển hồ sơ sang “Phỏng vấn”"
    if to == S.offered:
        return "Hãy gửi lời mời nhận việc (lương, ngày bắt đầu, hạn trả lời)"
    return None


def log(db: Session, app_id: int, actor: str, kind: str, data: dict | None = None, public: bool = True):
    db.add(ApplicationEvent(application_id=app_id, actor=actor, type=kind, data=data or {}, public=public))


def sync_interview(app: Application):
    """Phản chiếu vòng đang chờ vào hồ sơ (nhắc lịch, tổng quan, trang ứng viên dùng hai trường này)."""
    cur = app.current_interview
    app.interview_at = cur.at if cur else None
    app.interview_location = cur.location if cur else None


def close_past_rounds(app: Application, now: datetime):
    """Vòng đã qua giờ mà chưa chấm phiếu vẫn tính là đã diễn ra khi chuyển sang bước sau."""
    for iv in app.interviews:
        if iv.status == "scheduled" and iv.at <= now:
            iv.status = "done"


def conflicts(db: Session, company_id: int | None, at: datetime, minutes: int, exclude: int | None = None) -> list[Interview]:
    """Các buổi phỏng vấn khác của cùng công ty chồng giờ với [at, at + minutes)."""
    end = at + timedelta(minutes=minutes)
    rows = db.scalars(select(Interview).join(Application, Application.id == Interview.application_id)
                      .join(Job, Job.id == Application.job_id)
                      .where(Job.company_id == company_id, Interview.status == "scheduled",
                             Interview.at < end, Interview.at > at - timedelta(hours=8))).all()
    return [iv for iv in rows if iv.id != exclude and iv.at + timedelta(minutes=iv.duration_min) > at]


def conflict_text(items: list[Interview]) -> str:
    vn = timezone(timedelta(hours=7))
    parts = [f"ứng viên #{iv.application_id} lúc {iv.at.astimezone(vn):%H:%M %d/%m} (vòng {iv.round})" for iv in items[:3]]
    return "Trùng lịch phỏng vấn khác của công ty: " + "; ".join(parts)


def public_view(ev: ApplicationEvent) -> dict:
    return {"id": ev.id, "actor": ev.actor, "type": ev.type, "public": True, "created_at": ev.created_at,
            "data": {k: v for k, v in (ev.data or {}).items() if k not in INTERNAL_KEYS}}


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ics(iv: Interview, job_title: str, company: str | None) -> str:
    """Tệp lịch iCalendar (RFC 5545) cho một buổi phỏng vấn — mở bằng Google Calendar, Outlook, điện thoại."""
    fmt = lambda t: t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    end = iv.at + timedelta(minutes=iv.duration_min)
    desc = [f"Phỏng vấn vòng {iv.round} — {MODE_VI.get(iv.mode, iv.mode)}"]
    if iv.interviewer:
        desc.append(f"Người phỏng vấn: {iv.interviewer}")
    if iv.message:
        desc.append(iv.message)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Tuyen dung AI//VI", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             "BEGIN:VEVENT", f"UID:interview-{iv.id}-{iv.round}@tuyendungai", f"DTSTAMP:{fmt(datetime.now(timezone.utc))}",
             f"DTSTART:{fmt(iv.at)}", f"DTEND:{fmt(end)}",
             f"SUMMARY:{_esc(f'Phỏng vấn: {job_title}' + (f' — {company}' if company else ''))}",
             f"LOCATION:{_esc(iv.location or '')}", f"DESCRIPTION:{_esc(chr(10).join(desc))}",
             "BEGIN:VALARM", "TRIGGER:-PT1H", "ACTION:DISPLAY", "DESCRIPTION:Nhắc lịch phỏng vấn", "END:VALARM",
             "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(lines) + "\r\n"
