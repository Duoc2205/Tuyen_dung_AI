"""Kết nối CSDL (SQLAlchemy 2.x)."""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True,
                       pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow)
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
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS discoverable BOOLEAN NOT NULL DEFAULT FALSE"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS source VARCHAR(10)"))
        c.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS job_alerts BOOLEAN NOT NULL DEFAULT TRUE"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_location VARCHAR(500)"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS interview_reminded_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offer_salary DOUBLE PRECISION"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offer_start DATE"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offer_deadline DATE"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offer_message TEXT"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offered_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offer_expired_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS reject_reason VARCHAR(40)"))
        c.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS offer_response VARCHAR(10)"))
        c.execute(text("ALTER TABLE interviews ADD COLUMN IF NOT EXISTS notes TEXT"))
        c.execute(text("ALTER TABLE interviews ADD COLUMN IF NOT EXISTS result VARCHAR(10)"))
        c.execute(text("ALTER TABLE interviews ADD COLUMN IF NOT EXISTS reminded_at TIMESTAMPTZ"))
        c.execute(text("ALTER TABLE jobs ADD COLUMN IF NOT EXISTS deadline DATE"))
        c.execute(text("ALTER TABLE jobs ADD COLUMN IF NOT EXISTS auto_review_min DOUBLE PRECISION"))
        for col, typ in [("work_type", "VARCHAR(20)"), ("subcategory", "VARCHAR(40)"), ("external_url", "VARCHAR(500)"),
                         ("org_name", "VARCHAR(255)"), ("pay_text", "VARCHAR(120)"), ("source_category", "VARCHAR(120)"),
                         ("seen_at", "TIMESTAMPTZ")]:
            c.execute(text(f"ALTER TABLE jobs ADD COLUMN IF NOT EXISTS {col} {typ}"))
        for col in ("work_type", "subcategory", "source"):
            c.execute(text(f"CREATE INDEX IF NOT EXISTS ix_jobs_{col} ON jobs ({col})"))
        # hồ sơ có từ trước khi có bảng vòng phỏng vấn / nhật ký: tạo vòng 1 từ lịch cũ và sự kiện "nộp hồ sơ"
        c.execute(text("""INSERT INTO interviews (application_id, round, at, duration_min, mode, location, status, created_at)
            SELECT a.id, 1, a.interview_at, 60, CASE WHEN a.interview_location ~ '^https?://' THEN 'online' ELSE 'onsite' END,
                   COALESCE(a.interview_location, ''), CASE WHEN a.status = 'interview' THEN 'scheduled' ELSE 'done' END, a.created_at
            FROM applications a WHERE a.interview_at IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM interviews i WHERE i.application_id = a.id)"""))
        c.execute(text("""INSERT INTO application_events (application_id, actor, type, data, public, created_at)
            SELECT a.id, 'candidate', 'applied', '{}', true, a.created_at FROM applications a
            WHERE NOT EXISTS (SELECT 1 FROM application_events e WHERE e.application_id = a.id)"""))
        # tìm việc theo từ khóa/địa điểm trên ~35 nghìn tin: không có chỉ mục trigram phải quét cả bảng (~0,45 s/lượt)
        for col in ("title", "requirements", "location"):
            c.execute(text(f"CREATE INDEX IF NOT EXISTS ix_jobs_{col}_trgm ON jobs USING gin ({col} gin_trgm_ops)"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
