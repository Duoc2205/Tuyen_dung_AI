import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, Application, ChatMessage, Company, Invitation, Notification, Role, SavedJob, User
from ..schemas import DeleteAccountIn, PasswordIn, ProfileIn, RegisterIn, TokenOut, UserOut
from .. import login_guard
from ..security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if body.role == Role.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Không thể tự đăng ký tài khoản quản trị")
    if not body.consent:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Cần đồng ý điều khoản và việc xử lý dữ liệu cá nhân để đăng ký")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email đã được sử dụng")
    company = None
    if body.role == Role.recruiter:
        if not (body.company_name or "").strip():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nhà tuyển dụng cần nhập tên công ty")
        company = Company(name=body.company_name.strip())
        db.add(company)
    user = User(email=body.email.lower(), password_hash=hash_password(body.password),
                full_name=body.full_name.strip(), role=body.role, company=company, consent_at=datetime.now(timezone.utc))
    db.add(user)
    db.commit()
    return user


@router.post("/login", response_model=TokenOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form.username.lower().strip()
    wait = login_guard.locked_for(email)
    if wait:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Đăng nhập sai quá nhiều lần. Thử lại sau {-(-wait // 60)} phút.",
                            headers={"Retry-After": str(wait)})
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(form.password, user.password_hash):
        login_guard.record_failure(email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sai email hoặc mật khẩu")
    login_guard.reset(email)
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tài khoản đã bị khóa")
    return TokenOut(access_token=create_token(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


class CompanyOut(BaseModel):
    id: int
    name: str
    description: str | None


@router.patch("/me", response_model=UserOut)
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Cập nhật họ tên; nhà tuyển dụng sửa thêm thông tin công ty."""
    user.full_name = body.full_name.strip()
    if user.role == Role.candidate and body.job_alerts is not None:
        user.job_alerts = body.job_alerts
    if user.role == Role.candidate and body.discoverable is not None:
        user.discoverable = body.discoverable
    if user.role == Role.candidate and body.phone is not None:
        user.phone = body.phone.strip() or None
    if user.role == Role.recruiter and user.company:
        if body.company_name and body.company_name.strip():
            user.company.name = body.company_name.strip()
        if body.company_description is not None:
            user.company.description = body.company_description.strip() or None
    db.commit()
    return user


@router.get("/company", response_model=CompanyOut | None)
def my_company(user: User = Depends(current_user)):
    c = user.company
    return CompanyOut(id=c.id, name=c.name, description=c.description) if c else None


@router.post("/password", response_model=TokenOut)
def change_password(body: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Đổi mật khẩu: mọi phiên đăng nhập cũ (trên thiết bị khác) hết hiệu lực; trả token mới cho phiên hiện tại."""
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mật khẩu hiện tại không đúng")
    user.password_hash = hash_password(body.new_password)
    user.password_changed_at = datetime.now(timezone.utc)
    db.commit()
    return TokenOut(access_token=create_token(user))


def _iso(d):
    return d.isoformat() if d else None


@router.get("/me/data")
def export_my_data(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Quyền truy cập dữ liệu (NĐ 13/2023): tải về toàn bộ dữ liệu hệ thống đang lưu về tài khoản, dạng JSON."""
    data = {"exported_at": _iso(datetime.now(timezone.utc)),
            "account": {"email": user.email, "full_name": user.full_name, "phone": user.phone, "role": user.role.value,
                        "created_at": _iso(user.created_at), "consent_at": _iso(user.consent_at)}}
    if user.company:
        data["company"] = {"name": user.company.name, "description": user.company.description}
    if user.role == Role.candidate:
        cvs = db.scalars(select(CV).where(CV.owner_id == user.id)).all()
        data["cvs"] = [{"id": c.id, "filename": c.filename, "uploaded_at": _iso(c.created_at),
                        "parse_status": c.parse_status.value, "parse_method": c.parse_method,
                        "text_anonymized": c.text_anonymized, "parsed": c.parsed,
                        "category_suggestions": c.category_suggestions} for c in cvs]
        apps = db.scalars(select(Application).where(Application.candidate_id == user.id)).all()
        data["applications"] = [{"job_title": a.job_title, "company": a.company_name, "status": a.status.value,
                                 "score": a.score, "applied_at": _iso(a.created_at),
                                 "interview_at": _iso(a.interview_at), "interview_location": a.interview_location} for a in apps]
        invs = db.scalars(select(Invitation).where(Invitation.candidate_id == user.id).order_by(Invitation.id)).unique().all()
        data["invitations"] = [{"job_title": i.job.title, "company": i.job.company_name, "status": i.status, "score": i.score,
                                "message": i.message, "at": _iso(i.created_at), "responded_at": _iso(i.responded_at)} for i in invs]
        msgs = db.scalars(select(ChatMessage).where(ChatMessage.user_id == user.id).order_by(ChatMessage.id)).all()
        data["chat_messages"] = [{"cv_id": m.cv_id, "role": m.role, "content": m.content, "at": _iso(m.created_at)} for m in msgs]
    notes = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.id)).all()
    data["notifications"] = [{"type": n.type, "data": n.data, "at": _iso(n.created_at)} for n in notes]
    saved = db.scalars(select(SavedJob).where(SavedJob.user_id == user.id).order_by(SavedJob.id)).unique().all()
    data["saved_jobs"] = [{"job_id": r.job_id, "job_title": r.job.title, "at": _iso(r.created_at)} for r in saved]
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="du-lieu-cua-toi.json"'})


@router.delete("/me", status_code=204)
def delete_account(body: DeleteAccountIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Quyền xóa dữ liệu (NĐ 13/2023): ứng viên tự xóa tài khoản cùng CV (cả file gốc), hồ sơ ứng tuyển,
    hội thoại trợ lý, thông báo. Tài khoản NTD/quản trị gắn với tin tuyển dụng của công ty -> liên hệ quản trị."""
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mật khẩu không đúng")
    if user.role != Role.candidate:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Tài khoản nhà tuyển dụng/quản trị cần liên hệ quản trị viên để xóa")
    purge_candidate(db, user)
    db.commit()


def purge_candidate(db: Session, user: User) -> None:
    """Xóa hẳn ứng viên cùng CV (cả file gốc), hồ sơ ứng tuyển, lời mời, hội thoại, thông báo, tin đã lưu (chưa commit).
    Dùng cho ứng viên tự xóa và quản trị xóa theo yêu cầu."""
    from .cvs import remove_cv
    db.execute(delete(Application).where(Application.candidate_id == user.id))
    db.execute(delete(ChatMessage).where(ChatMessage.user_id == user.id))
    db.execute(delete(Invitation).where(Invitation.candidate_id == user.id))
    for cv in db.scalars(select(CV).where(CV.owner_id == user.id)).all():
        remove_cv(db, cv)
    db.execute(delete(Notification).where(Notification.user_id == user.id))
    db.execute(delete(SavedJob).where(SavedJob.user_id == user.id))
    db.delete(user)


def anonymize_member(db: Session, user: User) -> None:
    """Xóa tài khoản NTD theo yêu cầu: tin và lịch sử tuyển dụng thuộc công ty nên được giữ, còn thông tin cá nhân của
    người dùng bị xóa và tài khoản không đăng nhập được nữa (chưa commit)."""
    user.email = f"da-xoa-{user.id}@deleted.example.com"
    user.full_name, user.phone, user.is_active = "Tài khoản đã xóa", None, False
    user.password_hash = hash_password(secrets.token_urlsafe(24))
    user.password_changed_at = datetime.now(timezone.utc)  # mọi phiên cũ mất hiệu lực
    db.execute(delete(Notification).where(Notification.user_id == user.id))
