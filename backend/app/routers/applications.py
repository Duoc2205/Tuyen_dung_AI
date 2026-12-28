import csv
import io
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, Application, AppStatus, Invitation, Job, ParseStatus, Role, User
from ..realtime import notify
from ..schemas import ApplicationOut, ApplicationUpdate, ApplyIn, InterviewIn, JobOwnerOut, RecruiterApplicationOut
from ..security import require
from ..services import pipeline as pl
from ..services import report as rp
from ..services.automation import auto_review, send, today_vn
from ..services.scoring import score_application
from .interviews import CONTACT_STAGES, cancel_round, company_app, reschedule, schedule_round
from .talent import mark_applied

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.post("", response_model=ApplicationOut, status_code=201)
def apply(bg: BackgroundTasks, body: ApplyIn, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    job = db.get(Job, body.job_id)
    if not job or not job.is_open:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tin tuyển dụng không tồn tại hoặc đã đóng")
    if job.external_url:  # tin từ nguồn ngoài: hệ thống chỉ gợi ý, ứng tuyển trên trang gốc (điều kiện sử dụng của nguồn)
        raise HTTPException(status.HTTP_409_CONFLICT, "Tin này lấy từ trang việc làm khác — hãy ứng tuyển trên trang gốc")
    if job.deadline and job.deadline < today_vn():
        raise HTTPException(status.HTTP_409_CONFLICT, "Tin đã hết hạn nộp hồ sơ")
    cv = db.get(CV, body.cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    if cv.parse_status != ParseStatus.done:
        raise HTTPException(status.HTTP_409_CONFLICT, "CV chưa phân tích xong")
    if db.scalar(select(Application).where(Application.job_id == job.id, Application.candidate_id == user.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bạn đã ứng tuyển vị trí này")
    br = score_application(cv, job)
    app = Application(job_id=job.id, cv_id=cv.id, candidate_id=user.id, score=br["total"], score_breakdown=br)
    db.add(app)
    try:
        db.flush()
    except IntegrityError:  # hai lần bấm gần như cùng lúc: ràng buộc duy nhất (tin, ứng viên) chặn bản thứ hai
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Bạn đã ứng tuyển vị trí này")
    invited = mark_applied(db, job.id, user.id) is not None  # nộp từ lời mời của NTD (tìm ứng viên tiềm năng)
    pl.log(db, app.id, "candidate", "applied", {"score": app.score, **({"invited": True} if invited else {})})
    events = auto_review(db, job)  # tin có bật sàng lọc sơ bộ -> hồ sơ đạt ngưỡng chuyển "Đang xem xét"
    db.commit()
    if job.created_by:
        bg.add_task(notify, job.created_by, "new_application",
                     {"job_id": job.id, "job_title": job.title, "application_id": app.id, "score": app.score,
                      **({"invited": True} if invited else {})})
    bg.add_task(send, events)
    return app


@router.get("/mine", response_model=list[ApplicationOut])
def my_applications(user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    return db.scalars(select(Application).where(Application.candidate_id == user.id)
                      .order_by(Application.created_at.desc())).all()


# Ẩn danh khi sàng lọc (giảm thiên kiến, tối thiểu hóa dữ liệu — NĐ 13/2023): chỉ hiện họ tên/email/SĐT
# khi nhà tuyển dụng đã mời phỏng vấn trở đi (CONTACT_STAGES, routers/interviews.py).


class ApplicantDetail(BaseModel):
    application: RecruiterApplicationOut
    job: JobOwnerOut
    cv_text: str | None
    parsed: dict | None
    parse_method: str | None
    category_suggestions: list | None
    contact: dict | None
    rank: int
    total_applicants: int


@router.get("/recruiter/summary")
def recruiter_summary(user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Tổng quan cho trang chủ nhà tuyển dụng: theo từng tin + hồ sơ mới nhất (chỉ dữ liệu công ty mình)."""
    jobs = db.scalars(select(Job).where(Job.company_id == user.company_id).order_by(Job.created_at.desc())).all()
    apps = db.scalars(select(Application).join(Job).where(Job.company_id == user.company_id)
                      .order_by(Application.created_at.desc())).all() if jobs else []
    week = datetime.now(timezone.utc) - timedelta(days=7)
    per_job = []
    for j in jobs:
        a = [x for x in apps if x.job_id == j.id]
        scores = [x.score for x in a if x.score is not None]
        per_job.append({"job_id": j.id, "title": j.title, "is_open": j.is_open, "applicants": len(a),
                        "new_7d": sum(x.created_at >= week for x in a),
                        "by_status": {s.value: sum(x.status == s for x in a) for s in AppStatus},
                        "avg_score": round(sum(scores) / len(scores), 4) if scores else None,
                        "top_score": max(scores) if scores else None})
    # hồ sơ nhận theo ngày (14 ngày gần nhất, theo giờ Việt Nam) cho biểu đồ xu hướng
    vn = timezone(timedelta(hours=7))
    today = datetime.now(vn).date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    per_day = Counter(x.created_at.astimezone(vn).date() for x in apps if x.created_at.astimezone(vn).date() >= days[0])
    # kỹ năng tin yêu cầu mà ứng viên hay thiếu (từ giải thích điểm của thuật toán)
    missing = Counter(s for x in apps for s in (x.score_breakdown or {}).get("missing_skills", []))
    scores = [x.score for x in apps if x.score is not None]
    return {"todo": _todo(apps, db), "company_name": user.company.name if user.company else None,
            "jobs_open": sum(j.is_open for j in jobs), "jobs_total": len(jobs), "applicants": len(apps),
            "new_7d": sum(x.created_at >= week for x in apps),
            "avg_score": round(sum(scores) / len(scores), 4) if scores else None,
            "daily": [{"date": d.isoformat(), "count": per_day.get(d, 0)} for d in days],
            "top_missing_skills": [{"skill": k, "count": n} for k, n in missing.most_common(10)],
            "by_status": {s.value: sum(x.status == s for x in apps) for s in AppStatus},
            "per_job": per_job,
            "upcoming_interviews": [ApplicationOut.model_validate(x).model_dump(mode="json") for x in
                                    sorted((x for x in apps if x.interview_at and x.interview_at >= datetime.now(timezone.utc)
                                            and x.status == AppStatus.interview), key=lambda x: x.interview_at)[:8]],
            "recent": [ApplicationOut.model_validate(x).model_dump(mode="json") for x in apps[:8]]}


@router.get("/recruiter/report")
def recruiter_report(job_id: int | None = None, days: int | None = Query(None, ge=7, le=365),
                     user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Báo cáo tuyển dụng của công ty (lọc theo tin và theo ngày nộp hồ sơ): phễu, thời gian, phỏng vấn, thư mời,
    lý do từ chối, điểm thuật toán so với lựa chọn của NTD. Chỉ thống kê, không thay đổi hồ sơ nào."""
    q = select(Application).join(Job).where(Job.company_id == user.company_id)
    if job_id is not None:
        job = db.get(Job, job_id)
        if not job or job.company_id != user.company_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
        q = q.where(Application.job_id == job_id)
    iq = select(Invitation).join(Job).where(Job.company_id == user.company_id)
    if job_id is not None:
        iq = iq.where(Invitation.job_id == job_id)
    if days:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        q, iq = q.where(Application.created_at >= since), iq.where(Invitation.created_at >= since)
    return {"job_id": job_id, "days": days, **rp.build(db, db.scalars(q.order_by(Application.created_at)).all()),
            "sourcing": rp.sourcing(db.scalars(iq).unique().all())}


TODO_RANK = {"reschedule": 0, "offer_expired": 1, "need_scorecard": 2, "need_result": 3, "offer_due": 4, "stale": 5}


def _todo(apps: list[Application], db: Session) -> list[dict]:
    """Việc cần NTD xử lý: ứng viên xin đổi lịch, lời mời quá/sắp hết hạn, phỏng vấn xong chưa đánh giá, hồ sơ chờ quá 3 ngày."""
    now, today = datetime.now(timezone.utc), today_vn()
    ids = {a.candidate_id for a in apps if a.status in CONTACT_STAGES}
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    out = []
    for a in apps:
        base = {"application_id": a.id, "job_id": a.job_id, "job_title": a.job.title,
                "candidate": names.get(a.candidate_id) if a.status in CONTACT_STAGES else None}
        if a.status == AppStatus.submitted and a.created_at < now - timedelta(days=3):
            out.append({**base, "kind": "stale", "at": a.created_at.isoformat()})
        for iv in a.interviews:
            item = {**base, "at": iv.at.isoformat(), "round": iv.round, "interview_id": iv.id}
            if iv.status == "scheduled" and iv.candidate_response == "reschedule" and iv.at > now:
                out.append({**item, "kind": "reschedule", "note": iv.response_note})
            elif a.status != AppStatus.interview:  # hồ sơ đã sang bước khác thì không nhắc chấm phiếu / kết luận nữa
                continue
            elif iv.status in ("scheduled", "done") and not iv.scorecard and iv.at + timedelta(minutes=iv.duration_min) < now:
                out.append({**item, "kind": "need_scorecard"})
            elif iv.status == "done" and iv.scorecard and not iv.result:
                out.append({**item, "kind": "need_result"})
        if a.status == AppStatus.offered and a.offer_deadline and a.offer_response is None:
            if a.offer_deadline < today:
                out.append({**base, "kind": "offer_expired", "at": a.offer_deadline.isoformat()})
            elif a.offer_deadline <= today + timedelta(days=2):
                out.append({**base, "kind": "offer_due", "at": a.offer_deadline.isoformat()})
    out.sort(key=lambda x: (TODO_RANK[x["kind"]], x["at"]))
    return out[:20]


@router.get("/{app_id}/detail", response_model=ApplicantDetail)
def applicant_detail(app_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Hồ sơ chi tiết một ứng viên cho nhà tuyển dụng: CV đã ẩn danh + kết quả trích xuất + điểm có giải thích."""
    app = db.get(Application, app_id)
    if not app or app.job.company_id != user.company_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy hồ sơ ứng tuyển")
    cv, cand = db.get(CV, app.cv_id), db.get(User, app.candidate_id)
    ranked = db.scalars(select(Application.id).where(Application.job_id == app.job_id)
                        .order_by(Application.score.desc().nulls_last())).all()
    return ApplicantDetail(
        application=app, job=app.job, cv_text=cv.text_anonymized if cv else None,
        parsed=cv.parsed if cv else None, parse_method=cv.parse_method if cv else None,
        category_suggestions=cv.category_suggestions if cv else None,
        contact={"full_name": cand.full_name, "email": cand.email, "phone": cand.phone} if app.status in CONTACT_STAGES and cand else None,
        rank=ranked.index(app.id) + 1, total_applicants=len(ranked))


@router.get("/job/{job_id}", response_model=list[RecruiterApplicationOut])
def ranked_for_job(job_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Ứng viên của một tin, xếp theo điểm giảm dần (kèm giải thích trong score_breakdown)."""
    job = db.get(Job, job_id)
    if not job or job.company_id != user.company_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    return db.scalars(select(Application).where(Application.job_id == job_id)
                      .order_by(Application.score.desc().nulls_last(), Application.created_at)).all()


STATUS_VI = pl.STATUS_VI


def _pct(v) -> str:
    return "" if v is None else f"{round(float(v) * 100)}"


@router.get("/job/{job_id}/export")
def export_job_applicants(job_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Xuất danh sách ứng viên đã xếp hạng ra CSV (UTF-8 BOM để Excel đọc đúng tiếng Việt).
    Giữ nguyên quy tắc ẩn danh: họ tên/email/SĐT chỉ có khi hồ sơ đã ở vòng phỏng vấn trở đi."""
    apps = ranked_for_job(job_id, user, db)
    job = db.get(Job, job_id)
    cands = {u.id: u for u in db.scalars(select(User).where(User.id.in_([a.candidate_id for a in apps])))} if apps else {}
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Hạng", "Mã hồ sơ", "Ứng viên", "Email", "Số điện thoại", "Trạng thái", "Điểm phù hợp (%)", "Kỹ năng (%)",
                "Tương đồng ngữ nghĩa (%)", "Học vấn (%)", "Kinh nghiệm (%)", "Kỹ năng khớp", "Kỹ năng thiếu",
                "Kinh nghiệm (tháng)", "Ngày nộp", "Ghi chú"])
    for i, a in enumerate(apps, 1):
        b = a.score_breakdown or {}
        parts = b.get("parts") or {}
        cand = cands.get(a.candidate_id)
        show = a.status in CONTACT_STAGES and cand is not None
        w.writerow([i, a.id, cand.full_name if show else f"Ứng viên ẩn danh #{a.id}", cand.email if show else "", (cand.phone or "") if show else "",
                    STATUS_VI.get(a.status, a.status.value), _pct(a.score), _pct(parts.get("skills")),
                    _pct(parts.get("semantic")), _pct(parts.get("education")), _pct(parts.get("experience")),
                    ", ".join(b.get("matched_skills") or []), ", ".join(b.get("missing_skills") or []),
                    b.get("cv_experience_months") if b.get("cv_experience_months") is not None else "",
                    a.created_at.strftime("%d/%m/%Y"), a.note or ""])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="ung-vien-tin-{job.id}.csv"'})


@router.delete("/{app_id}", status_code=204)
def withdraw(bg: BackgroundTasks, app_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Ứng viên rút hồ sơ ứng tuyển (xóa hẳn khỏi hệ thống); không rút được khi đã được tuyển."""
    app = db.get(Application, app_id)
    if not app or app.candidate_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy hồ sơ ứng tuyển")
    if app.status == AppStatus.hired:
        raise HTTPException(status.HTTP_409_CONFLICT, "Hồ sơ đã được tuyển, không thể rút")
    recruiter_id, job_id, title = app.job.created_by, app.job_id, app.job_title
    db.delete(app)
    db.commit()
    if recruiter_id:
        bg.add_task(notify, recruiter_id, "application_withdrawn", {"job_id": job_id, "job_title": title})


@router.put("/{app_id}/interview", response_model=ApplicationOut)
def schedule_interview(bg: BackgroundTasks, app_id: int, body: InterviewIn, user: User = Depends(require(Role.recruiter)),
                             db: Session = Depends(get_db)):
    """Hẹn lịch phỏng vấn (chưa có vòng đang chờ -> vòng mới) hoặc dời lịch vòng đang chờ; báo ngay cho ứng viên.
    Giữ cho tương thích — giao diện dùng POST /{id}/interviews và PATCH /api/interviews/{iid}."""
    app = company_app(app_id, user, db)
    cur = app.current_interview
    rescheduled = cur is not None and cur.at > datetime.now(timezone.utc)
    iv = reschedule(db, cur, body) if rescheduled else schedule_round(db, app, body)
    db.commit()
    bg.add_task(notify, app.candidate_id, "interview_scheduled",
                 {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title, "at": iv.at.isoformat(),
                  "location": iv.location, "round": iv.round, "mode": iv.mode, "rescheduled": rescheduled})
    return app


@router.delete("/{app_id}/interview", response_model=ApplicationOut)
def cancel_interview(bg: BackgroundTasks, app_id: int, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Hủy vòng phỏng vấn đang chờ (trạng thái hồ sơ giữ nguyên), báo cho ứng viên."""
    app = company_app(app_id, user, db)
    if app.current_interview is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hồ sơ chưa có lịch phỏng vấn")
    iv = cancel_round(db, app.current_interview)
    db.commit()
    bg.add_task(notify, app.candidate_id, "interview_cancelled",
                 {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title, "round": iv.round})
    return app


def _apply_move(db: Session, app: Application, body: ApplicationUpdate, actor: str = "recruiter") -> bool:
    """Chuyển trạng thái đã kiểm tra hợp lệ + ghi nhật ký. Trả True nếu trạng thái đổi."""
    to = body.status
    if to is None or to == app.status:
        return False
    if err := pl.move_error(app, to):
        raise HTTPException(status.HTTP_409_CONFLICT, err)
    frm = app.status
    msg = (body.message or "").strip() or None
    if to == AppStatus.rejected:
        for iv in app.interviews:  # hủy các vòng còn chờ
            if iv.status == "scheduled":
                iv.status = "cancelled" if iv.at > datetime.now(timezone.utc) else "done"
        app.reject_reason = body.reason or "other"
        app.status = to
        pl.sync_interview(app)
        pl.log(db, app.id, actor, "rejected", {"from": frm.value, "reason": app.reject_reason, "message": msg,
                                               "offer_withdrawn": frm == AppStatus.offered})
    elif frm == AppStatus.rejected:  # mở lại hồ sơ
        app.status, app.reject_reason = to, None
        pl.log(db, app.id, actor, "reopened", {"to": to.value, "message": msg})
    elif to == AppStatus.hired:  # NTD xác nhận ứng viên đã nhận lời (qua điện thoại/email)
        app.status, app.offer_response = to, "accepted"
        pl.log(db, app.id, actor, "hired", {"confirmed_by": "recruiter", "message": msg})
    else:
        app.status = to
        pl.log(db, app.id, actor, "status", {"from": frm.value, "to": to.value, "message": msg})
    return True


@router.patch("/{app_id}", response_model=RecruiterApplicationOut)
def update_application(bg: BackgroundTasks, app_id: int, body: ApplicationUpdate, user: User = Depends(require(Role.recruiter)),
                             db: Session = Depends(get_db)):
    """Đổi trạng thái theo đúng thứ tự quy trình (Phỏng vấn -> hẹn lịch; Mời nhận việc -> gửi lời mời) và/hoặc ghi chú.
    Từ chối kèm lý do nội bộ + thư gửi ứng viên; hồ sơ bị từ chối có thể mở lại."""
    app = company_app(app_id, user, db)
    changed = _apply_move(db, app, body)
    if body.note is not None:
        app.note = body.note
    db.commit()
    if changed:
        bg.add_task(notify, app.candidate_id, "application_status",
                     {"application_id": app.id, "job_id": app.job_id, "job_title": app.job.title, "status": app.status.value,
                      "message": (body.message or "").strip() or None})
    return app


class OfferAnswer(BaseModel):
    accept: bool


@router.post("/{app_id}/offer", response_model=ApplicationOut)
def answer_offer(bg: BackgroundTasks, app_id: int, body: OfferAnswer, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Ứng viên trả lời lời mời nhận việc: nhận lời -> "Đã tuyển"; từ chối -> hồ sơ kết thúc (ghi rõ do ứng viên từ chối).
    Báo ngay cho nhà tuyển dụng. Đây là quyết định của ứng viên, hệ thống không tự làm thay."""
    app = db.get(Application, app_id)
    if not app or app.candidate_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy hồ sơ ứng tuyển")
    if app.status != AppStatus.offered:
        raise HTTPException(status.HTTP_409_CONFLICT, "Hồ sơ chưa có lời mời nhận việc")
    if app.offer_deadline and app.offer_deadline < today_vn():
        raise HTTPException(status.HTTP_409_CONFLICT, "Lời mời đã quá hạn trả lời — hãy liên hệ nhà tuyển dụng để được gia hạn")
    app.status = AppStatus.hired if body.accept else AppStatus.rejected
    app.offer_response = "accepted" if body.accept else "declined"
    pl.log(db, app.id, "candidate", "offer_answered", {"accepted": body.accept})
    db.commit()
    if app.job.created_by:
        bg.add_task(notify, app.job.created_by, "offer_response", {"application_id": app.id, "job_id": app.job_id,
                                                            "job_title": app.job.title, "accepted": body.accept})
    return app


class BulkStatus(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)
    status: AppStatus
    reason: Literal["skills", "experience", "interview", "filled", "no_show", "other"] | None = None
    message: str | None = Field(None, max_length=3000)


@router.post("/bulk-status")
def bulk_status(bg: BackgroundTasks, body: BulkStatus, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Xử lý nhiều hồ sơ cùng lúc (NTD chọn — vẫn là quyết định của người): chuyển "Đang xem xét" hoặc từ chối kèm thư.
    Chỉ hồ sơ thuộc công ty mình; hồ sơ không thể chuyển theo quy trình được bỏ qua và đếm lại."""
    if body.status not in (AppStatus.reviewing, AppStatus.rejected):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Hàng loạt chỉ hỗ trợ “Đang xem xét” hoặc “Từ chối”")
    apps = db.scalars(select(Application).join(Job, Job.id == Application.job_id)
                      .where(Application.id.in_(body.ids), Job.company_id == user.company_id)).all()
    upd = ApplicationUpdate(status=body.status, reason=body.reason, message=body.message)
    changed, skipped = [], 0
    for a in apps:
        if a.status == body.status:
            continue
        if pl.move_error(a, body.status):
            skipped += 1
            continue
        _apply_move(db, a, upd)
        changed.append(a)
    db.commit()
    for a in changed:
        bg.add_task(notify, a.candidate_id, "application_status",
                     {"application_id": a.id, "job_id": a.job_id, "job_title": a.job.title, "status": a.status.value,
                      "message": (body.message or "").strip() or None})
    return {"updated": len(changed), "found": len(apps), "skipped": skipped}
