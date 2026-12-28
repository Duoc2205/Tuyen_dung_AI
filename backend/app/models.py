"""Mô hình dữ liệu. Vector (pgvector) lưu embedding CV/JD để tìm kiếm ngữ nghĩa."""
import enum
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (JSON, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .config import settings
from .db import Base


class Role(str, enum.Enum):
    candidate = "candidate"
    recruiter = "recruiter"
    admin = "admin"


class ParseStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"


class AppStatus(str, enum.Enum):
    submitted = "submitted"
    reviewing = "reviewing"
    interview = "interview"
    offered = "offered"
    rejected = "rejected"
    hired = "hired"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role, name="role"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"))
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # thời điểm đồng ý xử lý dữ liệu (NĐ 13/2023)
    job_alerts: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")  # ứng viên nhận báo việc mới phù hợp
    phone: Mapped[str | None] = mapped_column(String(20))  # SĐT liên hệ (tùy chọn); NTD chỉ thấy từ vòng phỏng vấn, như email
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # token cấp trước mốc này hết hiệu lực
    # ứng viên cho phép NTD tìm thấy hồ sơ ẩn danh (mặc định tắt — chỉ xử lý khi có đồng ý, NĐ 13/2023)
    discoverable: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    company: Mapped["Company | None"] = relationship(back_populates="members")


class Company(TimestampMixin, Base):
    __tablename__ = "companies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    members: Mapped[list[User]] = relationship(back_populates="company")


class Category(Base):
    """16 nhóm ngành (theo VietJobs) — quản trị viên quản lý danh mục."""
    __tablename__ = "categories"
    slug: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))


EXTERNAL_SOURCES = ("freelancer", "jobicy", "remotive", "himalayas")  # tin lấy từ nguồn ngoài (services/sources) — không ứng tuyển trong hệ thống


class Job(TimestampMixin, Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(ForeignKey("categories.slug"), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    requirements: Mapped[str] = mapped_column(Text, default="")
    skills: Mapped[list] = mapped_column(JSON, default=list)
    edu_min: Mapped[str] = mapped_column(String(20), default="khong_yeu_cau")
    exp_months: Mapped[int] = mapped_column(Integer, default=0)
    location: Mapped[str | None] = mapped_column(String(255))
    salary_min: Mapped[float | None] = mapped_column(Float)  # triệu VND/tháng
    salary_max: Mapped[float | None] = mapped_column(Float)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    deadline: Mapped[date | None] = mapped_column(Date)            # hạn nộp; quá hạn -> tự đóng tin (services/automation)
    auto_review_min: Mapped[float | None] = mapped_column(Float)   # hồ sơ đạt điểm này tự chuyển "Đang xem xét" (không tự loại)
    source: Mapped[str] = mapped_column(String(20), default="user", index=True)  # user | vietjobs | freelancer | jobicy | remotive | himalayas
    source_id: Mapped[str | None] = mapped_column(String(40), unique=True)  # jd_id VietJobs / "freelancer:123" ở nguồn ngoài
    work_type: Mapped[str | None] = mapped_column(String(20), index=True)   # tdai.taxonomy.WORK_TYPES
    subcategory: Mapped[str | None] = mapped_column(String(40), index=True)  # lĩnh vực con trong nhóm ngành (tdai.taxonomy)
    # tin từ nguồn ngoài (services/sources): ứng tuyển trên trang gốc, ghi rõ nguồn
    external_url: Mapped[str | None] = mapped_column(String(500))
    org_name: Mapped[str | None] = mapped_column(String(255))       # tên bên đăng ở nguồn ngoài (không có tài khoản công ty)
    pay_text: Mapped[str | None] = mapped_column(String(120))       # thù lao theo đơn vị gốc (USD/giờ, theo dự án...)
    source_category: Mapped[str | None] = mapped_column(String(120))  # danh mục gốc của nguồn (để ánh xạ, đánh giá)
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # lần đồng bộ gần nhất còn thấy tin ở nguồn
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.embed_dim))
    company: Mapped["Company | None"] = relationship(lazy="joined")

    @property
    def company_name(self) -> str | None:
        return self.company.name if self.company else self.org_name

    @property
    def subcategory_name(self) -> str | None:
        from tdai.taxonomy import subcategory_name
        return subcategory_name(self.category, self.subcategory)


class SourceSync(Base):
    """Một lượt đồng bộ một nguồn việc làm ngoài (services/sources) — để quản trị theo dõi và đo trong thực nghiệm."""
    __tablename__ = "source_syncs"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(20), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trigger: Mapped[str] = mapped_column(String(10), default="schedule")  # schedule | admin | cv (ứng viên tự tìm cho một CV)
    queries: Mapped[list] = mapped_column(JSON, default=list)   # từ khóa đã tìm (tổng hợp từ CV, không gắn với người nào; lượt "cv": để trống)
    fetched: Mapped[int] = mapped_column(Integer, default=0)    # số tin nhận về (sau lọc ngôn ngữ, trùng)
    created: Mapped[int] = mapped_column(Integer, default=0)
    updated: Mapped[int] = mapped_column(Integer, default=0)
    closed: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)


class CV(TimestampMixin, Base):
    __tablename__ = "cvs"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    text_anonymized: Mapped[str | None] = mapped_column(Text)  # chỉ bản ẩn danh được lưu để xử lý
    parsed: Mapped[dict | None] = mapped_column(JSON)          # kết quả trích xuất kèm trích dẫn
    parse_method: Mapped[str | None] = mapped_column(String(20))  # rule | llm
    parse_status: Mapped[ParseStatus] = mapped_column(Enum(ParseStatus, name="parse_status"), default=ParseStatus.pending)
    parse_error: Mapped[str | None] = mapped_column(Text)
    category_suggestions: Mapped[list | None] = mapped_column(JSON)  # [{slug, score}] top-3
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.embed_dim))


class Application(TimestampMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id", name="uq_application_job_candidate"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id"))
    candidate_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[AppStatus] = mapped_column(Enum(AppStatus, name="app_status"), default=AppStatus.submitted)
    score: Mapped[float | None] = mapped_column(Float)
    score_breakdown: Mapped[dict | None] = mapped_column(JSON)  # điểm từng đặc trưng + kỹ năng khớp/thiếu
    note: Mapped[str | None] = mapped_column(Text)              # ghi chú của nhà tuyển dụng
    interview_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # lịch phỏng vấn (NTD hẹn)
    interview_location: Mapped[str | None] = mapped_column(String(500))             # địa chỉ hoặc link họp trực tuyến
    interview_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # đã nhắc lịch trước 24 giờ
    offer_response: Mapped[str | None] = mapped_column(String(10))  # ứng viên trả lời lời mời nhận việc: accepted | declined
    # nội dung lời mời nhận việc (NTD gửi) — ứng viên thấy, trả lời trước hạn
    offer_salary: Mapped[float | None] = mapped_column(Float)          # triệu VND/tháng
    offer_start: Mapped[date | None] = mapped_column(Date)             # ngày dự kiến bắt đầu
    offer_deadline: Mapped[date | None] = mapped_column(Date)          # hạn trả lời; quá hạn -> báo hai bên (không tự quyết)
    offer_message: Mapped[str | None] = mapped_column(Text)
    offered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    offer_expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # đã báo quá hạn trả lời
    reject_reason: Mapped[str | None] = mapped_column(String(40))      # lý do nội bộ khi NTD từ chối (ứng viên không thấy)
    job: Mapped[Job] = relationship(lazy="joined")
    interviews: Mapped[list["Interview"]] = relationship(back_populates="application", order_by="Interview.round",
                                                        cascade="all, delete-orphan", lazy="selectin")

    @property
    def rating(self) -> float | None:
        """Điểm đánh giá phỏng vấn trung bình (1–5) do người phỏng vấn chấm — tách biệt với điểm thuật toán."""
        vals = [v for iv in self.interviews if iv.scorecard for v in (iv.scorecard.get("ratings") or {}).values() if v]
        return round(sum(vals) / len(vals), 2) if vals else None

    @property
    def current_interview(self) -> "Interview | None":
        live = [iv for iv in self.interviews if iv.status == "scheduled"]
        return live[-1] if live else None

    @property
    def rounds(self) -> int:
        return sum(iv.status != "cancelled" for iv in self.interviews)

    @property
    def interview_response(self) -> str | None:
        cur = self.current_interview
        return cur.candidate_response if cur else None

    @property
    def job_title(self) -> str:
        return self.job.title

    @property
    def company_name(self) -> str | None:
        return self.job.company_name


class Interview(Base):
    """Một vòng phỏng vấn của hồ sơ. Vòng đang chờ được phản chiếu vào Application.interview_at/location
    (nhắc lịch, tổng quan dùng hai trường này)."""
    __tablename__ = "interviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    round: Mapped[int] = mapped_column(Integer, default=1)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    duration_min: Mapped[int] = mapped_column(Integer, default=60)
    mode: Mapped[str] = mapped_column(String(10), default="onsite")      # onsite | online | phone
    location: Mapped[str] = mapped_column(String(500), default="")        # địa chỉ, link họp hoặc số gọi
    interviewer: Mapped[str | None] = mapped_column(String(255))
    message: Mapped[str | None] = mapped_column(Text)                     # lời nhắn gửi ứng viên
    status: Mapped[str] = mapped_column(String(10), default="scheduled")  # scheduled | done | no_show | cancelled
    candidate_response: Mapped[str | None] = mapped_column(String(12))    # confirmed | reschedule
    response_note: Mapped[str | None] = mapped_column(Text)
    scorecard: Mapped[dict | None] = mapped_column(JSON)  # {ratings: {tiêu chí: 1–5}, recommendation, comment} — NTD chấm, ứng viên không thấy
    notes: Mapped[str | None] = mapped_column(Text)            # ghi chú của người phỏng vấn (chuẩn bị / trong buổi) — nội bộ
    result: Mapped[str | None] = mapped_column(String(10))     # kết luận vòng: pass | fail — nội bộ, NTD quyết định
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # lần NTD bấm nhắc ứng viên gần nhất
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    application: Mapped[Application] = relationship(back_populates="interviews")


class ApplicationEvent(Base):
    """Nhật ký một hồ sơ ứng tuyển (ai làm gì, lúc nào). public = ứng viên thấy được."""
    __tablename__ = "application_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    actor: Mapped[str] = mapped_column(String(10))       # candidate | recruiter | system
    type: Mapped[str] = mapped_column(String(30))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    public: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class ChatMessage(Base):
    """Lịch sử chatbot hỗ trợ ứng viên, gắn với một CV (ngữ cảnh hội thoại)."""
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    cv_id: Mapped[int] = mapped_column(ForeignKey("cvs.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(10))  # user | assistant
    source: Mapped[str | None] = mapped_column(String(10))  # câu trả lời: llm | rule (chế độ cơ bản, không LLM)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Notification(Base):
    """Thông báo lưu lại (Socket.IO chỉ đẩy khi đang mở trang) — chuông thông báo đọc từ đây."""
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(40))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Invitation(Base):
    """Lời mời ứng tuyển NTD gửi ứng viên tiềm năng (ứng viên đã bật cho phép tìm thấy hồ sơ).
    Chỉ là lời mời: ứng viên tự quyết định nộp hồ sơ hay không; nộp thì đi theo quy trình thường."""
    __tablename__ = "invitations"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id", name="uq_invite_job_candidate"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    cv_id: Mapped[int | None] = mapped_column(ForeignKey("cvs.id", ondelete="SET NULL"))
    invited_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    score: Mapped[float | None] = mapped_column(Float)          # mức phù hợp lúc mời (thuật toán so khớp)
    message: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="sent")  # sent | applied | declined
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    job: Mapped[Job] = relationship(lazy="joined")


class SavedJob(Base):
    """Việc làm ứng viên đánh dấu để xem lại sau (không phải ứng tuyển)."""
    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_saved_user_job"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    job: Mapped[Job] = relationship(lazy="joined")
