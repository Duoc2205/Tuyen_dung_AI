"""Vòng phỏng vấn, phiếu đánh giá, lời mời nhận việc và nhật ký hồ sơ (quy trình tuyển dụng có kiểm soát).

Nhà tuyển dụng quyết định mọi bước; hệ thống kiểm tra thứ tự bước, trùng lịch, ghi nhật ký và báo cho ứng viên.
Phiếu đánh giá là nhận xét của người phỏng vấn (1–5), tách biệt với điểm phù hợp do thuật toán tính; ứng viên không thấy.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Application, ApplicationEvent, AppStatus, Interview, Job, Role, User
from ..realtime import notify
from ..schemas import (INTERNAL_INTERVIEW, ApplicationOut, AttendanceIn, EventOut, InterviewIn, InterviewNotesIn, InterviewOut,
                       InterviewReply, OfferLetterIn, RoundResultIn, ScorecardIn)
from ..security import current_user, require
from ..services import pipeline as pl
from ..services.automation import today_vn

router = APIRouter(prefix="/api", tags=["interviews"])
CONTACT_STAGES = {AppStatus.interview, AppStatus.offered, AppStatus.hired}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def company_app(app_id: int, user: User, db: Session) -> Application:
    app = db.get(Application, app_id)
    if not app or app.job.company_id != user.company_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy hồ sơ ứng tuyển")
    return app


def _company_interview(iid: int, user: User, db: Session) -> Interview:
    iv = db.get(Interview, iid)
    if not iv or iv.application.job.company_id != user.company_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy buổi phỏng vấn")
    return iv


def _check_time(db: Session, app: Application, body: InterviewIn, exclude: int | None = None) -> datetime:
    at = body.at if body.at.tzinfo else body.at.replace(tzinfo=timezone.utc)
    if at <= _now():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Thời gian phỏng vấn phải ở tương lai")
    if not body.force and (hit := pl.conflicts(db, app.job.company_id, at, body.duration_min, exclude)):
        raise HTTPException(status.HTTP_409_CONFLICT, pl.conflict_text(hit) + ". Chọn giờ khác hoặc vẫn hẹn.")
    return at


def _notice(app: Application, iv: Interview, rescheduled: bool) -> dict:
    return {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title, "at": iv.at.isoformat(),
            "location": iv.location, "round": iv.round, "mode": iv.mode, "duration_min": iv.duration_min,
            "message": iv.message, "rescheduled": rescheduled}


def schedule_round(db: Session, app: Application, body: InterviewIn) -> Interview:
    """Hẹn vòng phỏng vấn mới (hồ sơ sang "Phỏng vấn"). Vòng trước đã qua giờ tự tính là đã diễn ra."""
    if app.status not in (AppStatus.submitted, AppStatus.reviewing, AppStatus.interview):
        raise HTTPException(status.HTTP_409_CONFLICT, "Hồ sơ đã qua vòng phỏng vấn hoặc đã bị từ chối")
    cur = app.current_interview
    if cur and cur.at > _now():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Vòng {cur.round} chưa diễn ra — hãy đổi lịch vòng này thay vì hẹn vòng mới")
    at = _check_time(db, app, body)
    pl.close_past_rounds(app, _now())
    iv = Interview(round=len(app.interviews) + 1, at=at, duration_min=body.duration_min, mode=body.mode, status="scheduled",
                   location=body.location.strip(), interviewer=(body.interviewer or "").strip() or None,
                   message=(body.message or "").strip() or None)
    app.interviews.append(iv)
    if app.status != AppStatus.interview:
        pl.log(db, app.id, "recruiter", "status", {"from": app.status.value, "to": "interview"})
    app.status, app.interview_reminded_at = AppStatus.interview, None
    pl.sync_interview(app)
    db.flush()
    pl.log(db, app.id, "recruiter", "interview_scheduled",
           {"round": iv.round, "at": at.isoformat(), "mode": iv.mode, "location": iv.location, "duration_min": iv.duration_min})
    return iv


def reschedule(db: Session, iv: Interview, body: InterviewIn) -> Interview:
    if iv.status != "scheduled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi phỏng vấn đã diễn ra hoặc đã hủy")
    app = iv.application
    at = _check_time(db, app, body, exclude=iv.id)
    moved = at != iv.at
    iv.at, iv.duration_min, iv.mode, iv.location = at, body.duration_min, body.mode, body.location.strip()
    iv.interviewer = (body.interviewer or "").strip() or None
    iv.message = (body.message or "").strip() or None
    if moved:  # giờ mới -> ứng viên xác nhận lại, nhắc lại theo giờ mới
        iv.candidate_response = iv.response_note = None
        app.interview_reminded_at = None
    pl.sync_interview(app)
    pl.log(db, app.id, "recruiter", "interview_rescheduled",
           {"round": iv.round, "at": at.isoformat(), "mode": iv.mode, "location": iv.location, "duration_min": iv.duration_min})
    return iv


def cancel_round(db: Session, iv: Interview) -> Interview:
    if iv.status != "scheduled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi phỏng vấn đã diễn ra hoặc đã hủy")
    iv.status = "cancelled"
    pl.sync_interview(iv.application)
    pl.log(db, iv.application_id, "recruiter", "interview_cancelled", {"round": iv.round})
    return iv


@router.post("/applications/{app_id}/interviews", response_model=InterviewOut, status_code=201)
def add_interview(bg: BackgroundTasks, app_id: int, body: InterviewIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Hẹn vòng phỏng vấn (vòng 1 hoặc vòng tiếp theo); báo ngay cho ứng viên."""
    app = company_app(app_id, user, db)
    iv = schedule_round(db, app, body)
    db.commit()
    bg.add_task(notify, app.candidate_id, "interview_scheduled", _notice(app, iv, False))
    return iv


@router.get("/interviews/calendar")
def calendar(days_back: int = Query(30, ge=0, le=365), days_ahead: int = Query(90, ge=1, le=365),
             user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Lịch phỏng vấn của cả công ty (mọi tin): sắp tới, đã qua chưa đánh giá, đã đánh giá."""
    now = _now()
    rows = db.scalars(select(Interview).join(Application, Application.id == Interview.application_id)
                      .join(Job, Job.id == Application.job_id)
                      .where(Job.company_id == user.company_id, Interview.status != "cancelled",
                             Interview.at >= now - timedelta(days=days_back), Interview.at <= now + timedelta(days=days_ahead))
                      .order_by(Interview.at)).all()
    ids = {iv.application.candidate_id for iv in rows if iv.application.status in CONTACT_STAGES}
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    return [{"interview": InterviewOut.model_validate(iv).model_dump(mode="json"), "application_id": iv.application_id,
             "job_id": iv.application.job_id, "job_title": iv.application.job.title, "app_status": iv.application.status.value,
             "score": iv.application.score, "candidate": names.get(iv.application.candidate_id)} for iv in rows]


@router.patch("/interviews/{iid}", response_model=InterviewOut)
def update_interview(bg: BackgroundTasks, iid: int, body: InterviewIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Đổi lịch / sửa thông tin buổi phỏng vấn; đổi giờ thì ứng viên cần xác nhận lại."""
    iv = reschedule(db, _company_interview(iid, user, db), body)
    db.commit()
    bg.add_task(notify, iv.application.candidate_id, "interview_scheduled", _notice(iv.application, iv, True))
    return iv


@router.delete("/interviews/{iid}", response_model=InterviewOut)
def delete_interview(bg: BackgroundTasks, iid: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    iv = cancel_round(db, _company_interview(iid, user, db))
    db.commit()
    app = iv.application
    bg.add_task(notify, app.candidate_id, "interview_cancelled",
                 {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title, "round": iv.round})
    return iv


@router.put("/interviews/{iid}/scorecard", response_model=InterviewOut)
def save_scorecard(iid: int, body: ScorecardIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Phiếu đánh giá sau phỏng vấn (người phỏng vấn chấm 1–5 theo tiêu chí + đề xuất). Lưu là buổi đó đã diễn ra."""
    iv = _company_interview(iid, user, db)
    if iv.status in ("cancelled", "no_show"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi phỏng vấn đã hủy" if iv.status == "cancelled" else "Ứng viên vắng mặt buổi này")
    if iv.at > _now():
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi phỏng vấn chưa diễn ra")
    avg = round(sum(body.ratings.values()) / len(body.ratings), 2)
    iv.scorecard = {"ratings": body.ratings, "recommendation": body.recommendation, "comment": (body.comment or "").strip(),
                    "avg": avg, "by": user.full_name, "at": _now().isoformat()}
    iv.status = "done"
    pl.sync_interview(iv.application)
    pl.log(db, iv.application_id, "recruiter", "scorecard",
           {"round": iv.round, "recommendation": body.recommendation, "avg": avg}, public=False)
    db.commit()
    return iv


# ---------- các bước của người phỏng vấn: chuẩn bị (ghi chú, nhắc) -> phỏng vấn (có mặt / vắng) -> phiếu -> kết luận vòng ----------
@router.put("/interviews/{iid}/notes", response_model=InterviewOut)
def save_notes(iid: int, body: InterviewNotesIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Ghi chú của người phỏng vấn (chuẩn bị câu hỏi, ghi lại trong buổi). Nội bộ, không ghi nhật ký để tránh nhiễu."""
    iv = _company_interview(iid, user, db)
    if iv.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi phỏng vấn đã hủy")
    iv.notes = body.notes.strip() or None
    db.commit()
    return iv


@router.post("/interviews/{iid}/remind", response_model=InterviewOut)
def remind_candidate(bg: BackgroundTasks, iid: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """NTD nhắc ứng viên về buổi sắp tới (ngoài lần nhắc tự động trước 24 giờ); tối đa 1 lần mỗi giờ."""
    iv = _company_interview(iid, user, db)
    if iv.status != "scheduled" or iv.at <= _now():
        raise HTTPException(status.HTTP_409_CONFLICT, "Chỉ nhắc được buổi phỏng vấn sắp diễn ra")
    if iv.reminded_at and iv.reminded_at > _now() - timedelta(hours=1):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Vừa nhắc ứng viên — thử lại sau 1 giờ")
    iv.reminded_at = _now()
    app = iv.application
    pl.log(db, app.id, "recruiter", "interview_reminded", {"round": iv.round, "at": iv.at.isoformat()})
    db.commit()
    bg.add_task(notify, app.candidate_id, "interview_reminder", {**_notice(app, iv, False), "manual": True})
    return iv


@router.post("/interviews/{iid}/attendance", response_model=InterviewOut)
def mark_attendance(bg: BackgroundTasks, iid: int, body: AttendanceIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Sau giờ hẹn: đánh dấu đã phỏng vấn, hoặc ứng viên vắng mặt (ứng viên được báo; NTD tự quyết hẹn lại hay từ chối)."""
    iv = _company_interview(iid, user, db)
    if iv.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi phỏng vấn đã hủy")
    if iv.at > _now():
        raise HTTPException(status.HTTP_409_CONFLICT, "Chưa đến giờ phỏng vấn")
    if not body.attended and iv.scorecard:
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi này đã có phiếu đánh giá")
    iv.status = "done" if body.attended else "no_show"
    if not body.attended:
        iv.result = None
    app = iv.application
    pl.sync_interview(app)
    pl.log(db, app.id, "recruiter", "interview_done" if body.attended else "interview_no_show", {"round": iv.round})
    db.commit()
    if not body.attended:
        bg.add_task(notify, app.candidate_id, "interview_no_show",
                     {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title, "round": iv.round})
    return iv


@router.put("/interviews/{iid}/result", response_model=InterviewOut)
def round_result(iid: int, body: RoundResultIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Kết luận vòng (Đạt / Không đạt) — quyết định của NTD, nội bộ. Không tự chuyển trạng thái hồ sơ:
    NTD làm bước tiếp theo (hẹn vòng sau, gửi thư mời, từ chối) bằng thao tác riêng."""
    iv = _company_interview(iid, user, db)
    if iv.status in ("cancelled", "no_show") or iv.at > _now():
        raise HTTPException(status.HTTP_409_CONFLICT, "Chỉ kết luận được buổi phỏng vấn đã diễn ra")
    iv.status, iv.result = "done", body.result
    pl.sync_interview(iv.application)
    pl.log(db, iv.application_id, "recruiter", "interview_result", {"round": iv.round, "result": body.result}, public=False)
    db.commit()
    return iv


@router.post("/interviews/{iid}/respond", response_model=InterviewOut, response_model_exclude=INTERNAL_INTERVIEW)
def respond_interview(bg: BackgroundTasks, iid: int, body: InterviewReply, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Ứng viên xác nhận tham gia hoặc xin đổi lịch (kèm lý do/khung giờ mong muốn); NTD được báo ngay."""
    iv = db.get(Interview, iid)
    if not iv or iv.application.candidate_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy buổi phỏng vấn")
    if iv.status != "scheduled" or iv.at <= _now():
        raise HTTPException(status.HTTP_409_CONFLICT, "Buổi phỏng vấn đã diễn ra hoặc đã hủy")
    if body.response == "reschedule" and not (body.note or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Hãy cho nhà tuyển dụng biết lý do hoặc thời gian bạn có thể tham gia")
    iv.candidate_response, iv.response_note = body.response, (body.note or "").strip() or None
    app = iv.application
    pl.log(db, app.id, "candidate", "interview_response", {"round": iv.round, "response": body.response, "note": iv.response_note})
    db.commit()
    if app.job.created_by:
        bg.add_task(notify, app.job.created_by, "interview_response",
                     {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title, "round": iv.round,
                      "at": iv.at.isoformat(), "response": body.response, "note": iv.response_note})
    return iv


@router.get("/interviews/{iid}/ics")
def interview_ics(iid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Tải tệp lịch .ics (NTD của công ty hoặc chính ứng viên)."""
    iv = db.get(Interview, iid)
    app = iv.application if iv else None
    if not app or not ((user.role == Role.recruiter and app.job.company_id == user.company_id) or app.candidate_id == user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy buổi phỏng vấn")
    return Response(pl.ics(iv, app.job.title, app.job.company_name), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="phong-van-{iv.id}.ics"'})


@router.put("/applications/{app_id}/offer-letter", response_model=ApplicationOut)
def send_offer(bg: BackgroundTasks, app_id: int, body: OfferLetterIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Gửi (hoặc sửa) lời mời nhận việc: lương, ngày bắt đầu, hạn trả lời. Ứng viên tự nhận lời hay từ chối."""
    app = company_app(app_id, user, db)
    if app.status not in (AppStatus.reviewing, AppStatus.interview, AppStatus.offered):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Không gửi lời mời cho hồ sơ “{pl.STATUS_VI[app.status]}”")
    if body.deadline < today_vn():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Hạn trả lời phải từ hôm nay trở đi")
    if body.start_date and body.start_date < today_vn():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Ngày bắt đầu phải ở tương lai")
    cur = app.current_interview
    if cur and cur.at > _now():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Vòng {cur.round} chưa diễn ra — hủy hoặc chờ phỏng vấn xong")
    updated = app.status == AppStatus.offered
    pl.close_past_rounds(app, _now())
    if not updated:
        pl.log(db, app.id, "recruiter", "status", {"from": app.status.value, "to": "offered"})
    app.status, app.offer_response, app.offer_expired_at = AppStatus.offered, None, None
    app.offer_salary, app.offer_start, app.offer_deadline = body.salary, body.start_date, body.deadline
    app.offer_message, app.offered_at = (body.message or "").strip() or None, _now()
    pl.sync_interview(app)
    pl.log(db, app.id, "recruiter", "offer_sent",
           {"salary": body.salary, "start_date": body.start_date and body.start_date.isoformat(),
            "deadline": body.deadline.isoformat(), "updated": updated})
    db.commit()
    bg.add_task(notify, app.candidate_id, "offer_sent", {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title,
                                                  "deadline": body.deadline.isoformat(), "updated": updated})
    return app


@router.get("/applications/{app_id}/timeline")
def timeline(app_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Nhật ký hồ sơ + các vòng phỏng vấn. Ứng viên chỉ thấy phần công khai (không phiếu đánh giá, không lý do nội bộ)."""
    app = db.get(Application, app_id)
    if not app:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy hồ sơ ứng tuyển")
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app_id)
                        .order_by(ApplicationEvent.created_at, ApplicationEvent.id)).all()
    if user.role == Role.recruiter and app.job.company_id == user.company_id:
        return {"events": [EventOut.model_validate(e).model_dump(mode="json") for e in events],
                "interviews": [InterviewOut.model_validate(iv).model_dump(mode="json") for iv in app.interviews]}
    if app.candidate_id == user.id:
        return {"events": [pl.public_view(e) for e in events if e.public],
                "interviews": [InterviewOut.model_validate(iv).model_dump(mode="json", exclude=INTERNAL_INTERVIEW)
                               for iv in app.interviews if iv.status != "cancelled"]}
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy hồ sơ ứng tuyển")
