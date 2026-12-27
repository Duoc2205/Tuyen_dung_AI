"""Tìm ứng viên tiềm năng (NTD) và lời mời ứng tuyển.

- Chỉ ứng viên tự bật "cho phép nhà tuyển dụng tìm thấy hồ sơ" (mặc định tắt — xử lý theo đồng ý, NĐ 13/2023) mới hiện.
- NTD chỉ thấy bản ẩn danh: kết quả trích xuất + điểm có giải thích; không có họ tên, email, SĐT hay văn bản CV.
- Xếp hạng bằng cùng thuật toán so khớp (pgvector lấy CV gần tin nhất rồi chấm lại bằng score_cv_job) — không LLM.
- Lời mời chỉ là lời mời: ứng viên tự quyết định nộp hồ sơ hay không; nộp rồi thì đi theo quy trình thường
  (vẫn ẩn danh cho đến khi được mời phỏng vấn).
"""
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, Application, Invitation, Job, ParseStatus, Role, User
from ..realtime import notify
from ..security import require
from ..services.automation import today_vn
from ..services.scoring import score_application, score_cv_job

router = APIRouter(prefix="/api/talent", tags=["talent"])

INVITE_LIMIT = 50   # lời mời tối đa cho mỗi tin (chống gửi hàng loạt)
POOL = 300          # số CV gần nhất lấy từ pgvector trước khi chấm lại


def _own_job(db: Session, user: User, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if not job or job.company_id != user.company_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    return job


def _seekers():
    """Điều kiện: ứng viên còn hoạt động, đã cho phép tìm thấy hồ sơ, CV đã phân tích xong."""
    return (User.role == Role.candidate, User.is_active.is_(True), User.discoverable.is_(True),
            CV.parse_status == ParseStatus.done)


def _invite_out(i: Invitation) -> dict:
    return {"id": i.id, "cv_id": i.cv_id, "score": i.score, "status": i.status, "message": i.message,
            "created_at": i.created_at.isoformat() if i.created_at else None,
            "responded_at": i.responded_at.isoformat() if i.responded_at else None}


def _profile(parsed: dict) -> dict:
    """Bản tóm tắt ẩn danh hiện cho NTD — chỉ đặc trưng đã trích xuất dùng để so khớp."""
    return {"title": parsed.get("title"), "technical_skills": (parsed.get("technical_skills") or [])[:20],
            "soft_skills": (parsed.get("soft_skills") or [])[:8], "languages": parsed.get("languages") or [],
            "education_level": parsed.get("education_level"),
            "total_experience_months": parsed.get("total_experience_months") or 0}


@router.get("/job/{job_id}")
def talent_for_job(job_id: int, limit: int = Query(20, ge=1, le=50),
                   user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Ứng viên tiềm năng cho một tin: chưa nộp hồ sơ vào tin, xếp theo mức phù hợp (mỗi người lấy CV điểm cao nhất)."""
    job = _own_job(db, user, job_id)
    invites = db.scalars(select(Invitation).where(Invitation.job_id == job.id).order_by(Invitation.created_at.desc())).unique().all()
    by_owner = {i.candidate_id: i for i in invites}
    pool = db.scalar(select(func.count(func.distinct(CV.owner_id))).select_from(CV).join(User, User.id == CV.owner_id).where(*_seekers()))
    out = {"job_id": job.id, "pool": pool or 0, "invited": [_invite_out(i) for i in invites],
           "invite_left": max(0, INVITE_LIMIT - len(invites)), "ready": job.embedding is not None, "candidates": []}
    if job.embedding is None:  # tin vừa đăng, chưa mã hóa xong
        return out
    applied = set(db.scalars(select(Application.candidate_id).where(Application.job_id == job.id)))
    dist = CV.embedding.cosine_distance(job.embedding)
    rows = db.execute(select(CV.id, CV.owner_id, CV.parsed, CV.category_suggestions, (1 - dist).label("sim"))
                      .join(User, User.id == CV.owner_id).where(*_seekers(), CV.embedding.is_not(None))
                      .order_by(dist).limit(POOL)).all()
    best: dict[int, dict] = {}
    for r in rows:
        if r.owner_id in applied:
            continue
        br = score_cv_job(r.parsed or {}, job, semantic=float(r.sim))
        if r.owner_id not in best or br["total"] > best[r.owner_id]["score"]:
            inv = by_owner.get(r.owner_id)
            best[r.owner_id] = {"cv_id": r.id, "score": br["total"], "breakdown": br, "profile": _profile(r.parsed or {}),
                                "categories": r.category_suggestions or [],
                                "invite": _invite_out(inv) if inv else None}
    out["candidates"] = sorted(best.values(), key=lambda x: -x["score"])[:limit]
    return out


class InviteIn(BaseModel):
    cv_id: int
    message: str | None = Field(None, max_length=1000)


@router.post("/job/{job_id}/invite", status_code=201)
def invite(bg: BackgroundTasks, job_id: int, body: InviteIn, user: User = Depends(require(Role.recruiter)), db: Session = Depends(get_db)):
    """Gửi lời mời ứng tuyển tới một ứng viên tiềm năng (ứng viên nhận thông báo, tự quyết định nộp hay không)."""
    job = _own_job(db, user, job_id)
    if not job.is_open or (job.deadline and job.deadline < today_vn()):
        raise HTTPException(status.HTTP_409_CONFLICT, "Tin đã đóng hoặc hết hạn nộp hồ sơ")
    cv = db.get(CV, body.cv_id)
    cand = db.get(User, cv.owner_id) if cv else None
    if (not cv or cv.parse_status != ParseStatus.done or not cand or cand.role != Role.candidate
            or not cand.is_active or not cand.discoverable):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy ứng viên")
    if db.scalar(select(Application.id).where(Application.job_id == job.id, Application.candidate_id == cand.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ứng viên đã nộp hồ sơ vào tin này")
    if db.scalar(select(Invitation.id).where(Invitation.job_id == job.id, Invitation.candidate_id == cand.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bạn đã mời ứng viên này")
    if db.scalar(select(func.count(Invitation.id)).where(Invitation.job_id == job.id)) >= INVITE_LIMIT:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Mỗi tin mời tối đa {INVITE_LIMIT} ứng viên")
    inv = Invitation(job_id=job.id, candidate_id=cand.id, cv_id=cv.id, invited_by=user.id,
                     score=score_application(cv, job)["total"], message=(body.message or "").strip() or None)
    db.add(inv)
    try:
        db.commit()
    except IntegrityError:  # hai lần bấm gần như cùng lúc
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Bạn đã mời ứng viên này")
    bg.add_task(notify, cand.id, "job_invite", {"job_id": job.id, "job_title": job.title, "company": job.company_name,
                                         "invitation_id": inv.id, "score": inv.score})
    return _invite_out(inv)


@router.get("/invitations/mine")
def my_invitations(user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Lời mời ứng tuyển ứng viên đã nhận (mới nhất trước)."""
    rows = db.scalars(select(Invitation).where(Invitation.candidate_id == user.id)
                      .order_by(Invitation.created_at.desc())).unique().all()
    today = today_vn()
    return [{**_invite_out(i), "job_id": i.job_id, "job_title": i.job.title, "company_name": i.job.company_name,
             "location": i.job.location, "salary_min": i.job.salary_min, "salary_max": i.job.salary_max,
             "deadline": i.job.deadline.isoformat() if i.job.deadline else None,
             "job_open": bool(i.job.is_open and not (i.job.deadline and i.job.deadline < today))} for i in rows]


@router.post("/invitations/{inv_id}/decline")
def decline_invitation(inv_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Ứng viên báo không quan tâm (NTD chỉ thấy trạng thái, không có lý do)."""
    inv = db.get(Invitation, inv_id)
    if not inv or inv.candidate_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy lời mời")
    if inv.status != "sent":
        raise HTTPException(status.HTTP_409_CONFLICT, "Lời mời đã được trả lời")
    inv.status, inv.responded_at = "declined", datetime.now(timezone.utc)
    db.commit()
    return _invite_out(inv)


def mark_applied(db: Session, job_id: int, candidate_id: int) -> Invitation | None:
    """Ứng viên nộp hồ sơ vào tin đã được mời -> lời mời chuyển "đã ứng tuyển" (kể cả khi trước đó báo không quan tâm)."""
    inv = db.scalar(select(Invitation).where(Invitation.job_id == job_id, Invitation.candidate_id == candidate_id))
    if inv and inv.status != "applied":
        inv.status, inv.responded_at = "applied", datetime.now(timezone.utc)
    return inv
