from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CV, Application, Category, Job, Role, User
from ..schemas import UserOut
from ..security import require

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


@router.get("/stats")
def stats(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    def by(col):
        return {str(k.value if hasattr(k, "value") else k): v for k, v in db.execute(select(col, func.count()).group_by(col)).all()}
    return {
        "users_by_role": by(User.role),
        "jobs_open": db.scalar(select(func.count()).where(Job.is_open.is_(True))),
        "jobs_by_category": by(Job.category),
        "cvs_by_status": by(CV.parse_status),
        "applications_by_status": by(Application.status),
    }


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
