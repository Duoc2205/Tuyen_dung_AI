from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Company, Role, User
from ..schemas import PasswordIn, ProfileIn, RegisterIn, TokenOut, UserOut
from ..security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if body.role == Role.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Không thể tự đăng ký tài khoản quản trị")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email đã được sử dụng")
    company = None
    if body.role == Role.recruiter:
        if not (body.company_name or "").strip():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Nhà tuyển dụng cần nhập tên công ty")
        company = Company(name=body.company_name.strip())
        db.add(company)
    user = User(email=body.email.lower(), password_hash=hash_password(body.password),
                full_name=body.full_name.strip(), role=body.role, company=company)
    db.add(user)
    db.commit()
    return user


@router.post("/login", response_model=TokenOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sai email hoặc mật khẩu")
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


@router.post("/password", status_code=204)
def change_password(body: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mật khẩu hiện tại không đúng")
    user.password_hash = hash_password(body.new_password)
    db.commit()
