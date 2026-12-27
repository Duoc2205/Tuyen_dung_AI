"""Thông báo lỗi dữ liệu (422) bằng tiếng Việt: FastAPI/Pydantic mặc định trả câu tiếng Anh
("String should have at least 8 characters") mà giao diện hiện thẳng cho người dùng."""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

FIELD = {
    "email": "Email", "password": "Mật khẩu", "new_password": "Mật khẩu mới", "old_password": "Mật khẩu hiện tại",
    "full_name": "Họ tên", "phone": "Số điện thoại", "company_name": "Tên công ty", "company_description": "Giới thiệu công ty",
    "title": "Chức danh", "description": "Mô tả", "requirements": "Yêu cầu", "location": "Địa điểm", "skills": "Kỹ năng",
    "salary_min": "Lương tối thiểu", "salary_max": "Lương tối đa", "salary": "Mức lương", "exp_months": "Kinh nghiệm (tháng)",
    "deadline": "Hạn", "start_date": "Ngày bắt đầu", "auto_review_min": "Ngưỡng sàng lọc sơ bộ", "at": "Thời gian",
    "duration_min": "Thời lượng (phút)", "message": "Lời nhắn", "note": "Ghi chú", "notes": "Ghi chú", "comment": "Nhận xét",
    "interviewer": "Người phỏng vấn", "ids": "Danh sách hồ sơ", "add_skills": "Kỹ năng thêm", "k": "Số lượng",
    "name": "Tên", "slug": "Mã", "file": "Tệp", "cv_id": "CV", "job_id": "Tin tuyển dụng", "status": "Trạng thái",
}
RULE = {
    "missing": "chưa nhập", "string_too_short": "cần ít nhất {min_length} ký tự", "string_too_long": "tối đa {max_length} ký tự",
    "too_short": "cần ít nhất {min_length} mục", "too_long": "tối đa {max_length} mục",
    "greater_than_equal": "phải từ {ge} trở lên", "greater_than": "phải lớn hơn {gt}",
    "less_than_equal": "phải không quá {le}", "less_than": "phải nhỏ hơn {lt}",
    "int_parsing": "phải là số nguyên", "int_type": "phải là số nguyên", "int_from_float": "phải là số nguyên",
    "float_parsing": "phải là số", "float_type": "phải là số", "bool_parsing": "phải là có/không",
    "date_parsing": "ngày không hợp lệ", "date_from_datetime_parsing": "ngày không hợp lệ",
    "datetime_parsing": "thời gian không hợp lệ", "datetime_from_date_parsing": "thời gian không hợp lệ",
    "enum": "giá trị không hợp lệ", "literal_error": "giá trị không hợp lệ", "string_pattern_mismatch": "giá trị không hợp lệ",
    "string_type": "phải là chuỗi ký tự", "list_type": "phải là danh sách", "json_invalid": "dữ liệu gửi lên không đúng định dạng",
}


def message(err: dict) -> str:
    field = next((str(x) for x in reversed(err.get("loc", ())) if isinstance(x, str) and x not in ("body", "query", "path")), "")
    rule = RULE.get(err.get("type", ""))
    if rule:
        text = rule.format(**(err.get("ctx") or {}))
    elif "email" in err.get("msg", "").lower():
        text = "không đúng định dạng email"
    else:  # lỗi do validator tự viết (đã là tiếng Việt) hoặc loại hiếm gặp
        text = str(err.get("msg", "không hợp lệ")).removeprefix("Value error, ")
    return f"{FIELD.get(field, field)}: {text}" if field else text


async def handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": e.get("loc"), "type": e.get("type"), "msg": message(e)} for e in exc.errors()]})
