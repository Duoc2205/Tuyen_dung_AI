"""Băm mật khẩu (bcrypt) và JWT; phụ thuộc FastAPI để lấy người dùng hiện tại và kiểm tra vai trò."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import Role, User

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
ALGO = "HS256"


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode(), h.encode())


def create_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode({"sub": str(user.id), "role": user.role.value, "iat": now.timestamp(), "exp": exp},
                      settings.jwt_secret, ALGO)


def user_from_token(token: str, db: Session) -> User | None:
    """Người dùng của token nếu token hợp lệ: chữ ký + hạn dùng, tài khoản còn hoạt động, token không cấp trước lần
    đổi mật khẩu gần nhất (đổi mật khẩu = đăng xuất mọi phiên cũ). Dùng chung cho API và Socket.IO."""
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=[ALGO])
        uid, iat = int(claims["sub"]), float(claims.get("iat", 0))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None
    user = db.get(User, uid)
    if not user or not user.is_active:
        return None
    if user.password_changed_at and iat < user.password_changed_at.timestamp():
        return None
    return user


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> User:
    user = user_from_token(token, db)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Phiên đăng nhập không hợp lệ", {"WWW-Authenticate": "Bearer"})
    return user


def require(*roles: Role):
    """Dependency: chỉ cho phép các vai trò liệt kê."""
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Không có quyền thực hiện thao tác này")
        # quyền của NTD đi theo công ty: tài khoản NTD không gắn công ty không được thao tác gì (tránh khớp nhầm
        # với các tin không có công ty — tin VietJobs nhập về — khi so sánh company_id)
        if user.role == Role.recruiter and user.company_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tài khoản nhà tuyển dụng chưa gắn với công ty")
        return user
    return dep
