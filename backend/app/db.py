"""Kết nối CSDL (SQLAlchemy 2.x)."""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db():
    """Tạo extension pgvector và bảng (dev). Khi CSDL ổn định sẽ chuyển sang Alembic."""
    from . import models  # noqa: F401  đăng ký model
    with engine.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    # Nâng cấp nhỏ cho CSDL đã có sẵn (create_all không thêm cột vào bảng cũ)
    with engine.begin() as c:
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS consent_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS source VARCHAR(10)"))
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS job_alerts BOOLEAN NOT NULL DEFAULT TRUE"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_location VARCHAR(500)"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
