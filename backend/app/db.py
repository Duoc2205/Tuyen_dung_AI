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
        c.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))  # chỉ mục cho tìm kiếm ILIKE '%từ khóa%'
    Base.metadata.create_all(engine)
    # Nâng cấp nhỏ cho CSDL đã có sẵn (create_all không thêm cột vào bảng cũ)
    with engine.begin() as c:
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS consent_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(20)"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS source VARCHAR(10)"))
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS job_alerts BOOLEAN NOT NULL DEFAULT TRUE"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_location VARCHAR(500)"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_reminded_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offer_response VARCHAR(10)"))
        c.execute(text("ALTER TABLE jobs ADD COLUMN IF NOT EXISTS deadline DATE"))
        c.execute(text("ALTER TABLE jobs ADD COLUMN IF NOT EXISTS auto_review_min DOUBLE PRECISION"))
        # tìm việc theo từ khóa/địa điểm trên ~35 nghìn tin: không có chỉ mục trigram phải quét cả bảng (~0,45 s/lượt)
        for col in ("title", "requirements", "location"):
            c.execute(text(f"CREATE INDEX IF NOT EXISTS ix_jobs_{col}_trgm ON jobs USING gin ({col} gin_trgm_ops)"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
