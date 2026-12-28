"""Schema vào/ra của API (Pydantic v2)."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import AppStatus, ParseStatus, Role


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- tài khoản ----
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: Role = Role.candidate          # tự đăng ký: candidate hoặc recruiter (admin bị chặn ở router)
    company_name: str | None = None      # bắt buộc khi role = recruiter
    consent: bool = False                # đồng ý điều khoản + xử lý dữ liệu cá nhân (bắt buộc)


class DeleteAccountIn(BaseModel):
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    company_id: int | None
    created_at: datetime
    consent_at: datetime | None = None
    job_alerts: bool = True
    phone: str | None = None
    discoverable: bool = False


# ---- tin tuyển dụng ----
class JobIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    category: str | None = None
    description: str = ""
    requirements: str = ""
    skills: list[str] = []
    edu_min: str = "khong_yeu_cau"
    exp_months: int = Field(0, ge=0, le=600)
    location: str | None = None
    salary_min: float | None = Field(None, ge=0)
    salary_max: float | None = Field(None, ge=0)
    is_open: bool = True
    deadline: date | None = None                           # hạn nộp hồ sơ (quá hạn tự đóng tin)
    auto_review_min: float | None = Field(None, ge=0.3, le=1)  # tự chuyển "Đang xem xét" khi điểm >= mức này
    work_type: str = Field("full_time", pattern="^(full_time|part_time|freelance|internship)$")  # hình thức làm việc


class JobOut(ORM):
    id: int
    company_id: int | None
    title: str
    category: str | None
    description: str
    requirements: str
    skills: list[str]
    edu_min: str
    exp_months: int
    location: str | None
    salary_min: float | None
    salary_max: float | None
    is_open: bool
    deadline: date | None = None
    source: str
    company_name: str | None = None
    created_at: datetime
    work_type: str | None = None
    subcategory: str | None = None
    subcategory_name: str | None = None
    external_url: str | None = None   # tin nguồn ngoài: ứng tuyển trên trang gốc
    pay_text: str | None = None       # thù lao theo đơn vị gốc của nguồn ngoài


class JobOwnerOut(JobOut):
    """Thêm cấu hình nội bộ của tin (chỉ NTD sở hữu tin và quản trị thấy): ngưỡng sàng lọc sơ bộ."""
    auto_review_min: float | None = None


class Page(BaseModel):
    total: int
    items: list


# ---- CV ----
class CVOut(ORM):
    id: int
    filename: str
    parse_status: ParseStatus
    parse_method: str | None
    parse_error: str | None
    parsed: dict | None
    category_suggestions: list | None
    created_at: datetime


# ---- ứng tuyển ----
class ApplyIn(BaseModel):
    job_id: int
    cv_id: int


class ApplicationOut(ORM):
    id: int
    job_id: int
    cv_id: int
    candidate_id: int
    status: AppStatus
    score: float | None
    score_breakdown: dict | None
    interview_at: datetime | None = None
    interview_location: str | None = None
    offer_response: str | None = None
    offer_salary: float | None = None
    offer_start: date | None = None
    offer_deadline: date | None = None
    offer_message: str | None = None
    offered_at: datetime | None = None
    job_title: str | None = None
    company_name: str | None = None
    rounds: int = 0                          # số vòng phỏng vấn (không tính vòng đã hủy)
    interview_response: str | None = None    # phản hồi của ứng viên cho vòng đang chờ: confirmed | reschedule
    created_at: datetime


class RecruiterApplicationOut(ApplicationOut):
    """Thêm thông tin nội bộ cho NTD (ứng viên không thấy): ghi chú, đánh giá phỏng vấn, lý do từ chối, phản hồi lịch."""
    note: str | None = None
    rating: float | None = None
    reject_reason: str | None = None


class InterviewIn(BaseModel):
    at: datetime
    location: str = Field(min_length=1, max_length=500)
    duration_min: int = Field(60, ge=15, le=480)
    mode: Literal["onsite", "online", "phone"] = "onsite"
    interviewer: str | None = Field(None, max_length=255)
    message: str | None = Field(None, max_length=2000)
    force: bool = False  # vẫn hẹn dù trùng lịch phỏng vấn khác của công ty


class InterviewOut(ORM):
    id: int
    application_id: int
    round: int
    at: datetime
    duration_min: int
    mode: str
    location: str
    interviewer: str | None
    message: str | None
    status: str
    candidate_response: str | None
    response_note: str | None
    scorecard: dict | None = None
    notes: str | None = None
    result: str | None = None
    reminded_at: datetime | None = None
    created_at: datetime


INTERNAL_INTERVIEW = {"scorecard", "notes", "result"}  # ứng viên không thấy


class InterviewNotesIn(BaseModel):
    notes: str = Field("", max_length=10000)


class AttendanceIn(BaseModel):
    attended: bool


class RoundResultIn(BaseModel):
    result: Literal["pass", "fail"]


RATING_KEYS = ("expertise", "problem_solving", "communication", "attitude")


class ScorecardIn(BaseModel):
    ratings: dict[Literal["expertise", "problem_solving", "communication", "attitude"], int]
    recommendation: Literal["strong_yes", "yes", "maybe", "no"]
    comment: str | None = Field(None, max_length=3000)

    @field_validator("ratings")
    @classmethod
    def _range(cls, v):
        if not v or any(not 1 <= x <= 5 for x in v.values()):
            raise ValueError("Mỗi tiêu chí chấm từ 1 đến 5")
        return v


class InterviewReply(BaseModel):
    response: Literal["confirmed", "reschedule"]
    note: str | None = Field(None, max_length=1000)


class OfferLetterIn(BaseModel):
    salary: float | None = Field(None, gt=0, le=1000)  # triệu VND/tháng
    start_date: date | None = None
    deadline: date
    message: str | None = Field(None, max_length=3000)


REJECT_REASONS = ("skills", "experience", "interview", "filled", "no_show", "other")


class ApplicationUpdate(BaseModel):
    status: AppStatus | None = None
    note: str | None = None
    reason: Literal["skills", "experience", "interview", "filled", "no_show", "other"] | None = None  # khi từ chối (nội bộ)
    message: str | None = Field(None, max_length=3000)  # thư gửi ứng viên khi đổi trạng thái


class EventOut(ORM):
    id: int
    actor: str
    type: str
    data: dict
    public: bool
    created_at: datetime


class ProfileIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    company_name: str | None = Field(None, max_length=255)   # chỉ nhà tuyển dụng
    company_description: str | None = Field(None, max_length=5000)
    job_alerts: bool | None = None                              # chỉ ứng viên: bật/tắt báo việc mới phù hợp
    discoverable: bool | None = None                            # chỉ ứng viên: cho phép NTD tìm thấy hồ sơ ẩn danh
    phone: str | None = Field(None, max_length=20, pattern=r"^(\+?[0-9][0-9 .-]{7,18})?$")  # chỉ ứng viên; rỗng = xóa


class PasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)


class NotificationOut(ORM):
    id: int
    type: str
    data: dict
    read: bool
    created_at: datetime
