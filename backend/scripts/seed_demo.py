"""Tạo dữ liệu demo cho buổi bảo vệ / chạy thử: đủ 3 phân hệ có sẵn dữ liệu để trình bày (kịch bản: docs/demo.md).

  .venv/Scripts/python.exe -X utf8 backend/scripts/seed_demo.py --base http://localhost              # Docker trên máy
  docker compose exec -T backend python -X utf8 backend/scripts/seed_demo.py --base http://localhost:8000   # trên VPS
  Tạo lại từ đầu: cleanup_test_data.py --demo --apply  rồi chạy lại script này.

Đi qua API thật (đăng ký, tải CV, đợi phân tích, đăng tin, ứng tuyển, đổi trạng thái) nên dữ liệu giống hệt khi người
dùng thao tác: CV được ẩn danh + trích xuất + mã hóa, điểm do thuật toán chấm, thông báo được gửi. Không gọi chatbot/LLM.
- 1 nhà tuyển dụng + công ty, 4 tin (CNTT, dữ liệu, kế toán, marketing) — câu chữ tin không phân biệt đối xử.
- 7 ứng viên với CV DOCX tự sinh (người HƯ CẤU; có tên, email, SĐT, ngày sinh, địa chỉ, giới tính... để thấy phần ẩn danh).
- Hồ sơ ở đủ các bước: mới nộp, đang xem xét, phỏng vấn (ứng viên xin đổi lịch / đã diễn ra chờ chấm phiếu / vòng 2
  trực tuyến), mời nhận việc kèm thư mời, đã tuyển (ứng viên nhận lời), từ chối kèm lý do + thư; "Việc cần làm" có dữ liệu.
  Phỏng vấn "đã diễn ra" được tạo bằng cách lùi mốc thời gian trong CSDL (shift) vì API không cho hẹn giờ quá khứ.
- Tìm ứng viên tiềm năng: 5 ứng viên cho phép NTD tìm thấy hồ sơ; NTD mời 3 người (1 chờ, 1 không quan tâm, 1 đã nộp).
- Ứng viên chính (ungvien@...) chưa nộp vào tin Backend (đã được NTD mời) để người trình bày tự ứng tuyển trực tiếp; file CV mẫu để tải lên
  trực tiếp được ghi ra --out (mặc định data/demo/).
Tài khoản quản trị không tạo ở đây (lấy từ ADMIN_EMAIL / ADMIN_PASSWORD trong .env).
"""
import argparse
import io
import json
import secrets
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib import error, parse, request

from docx import Document

DOMAIN = "demo.tuyendungai.vn"  # cleanup_test_data.py --demo xóa đúng tên miền này
VN = timezone(timedelta(hours=7))
ROOT = Path(__file__).resolve().parents[2]

COMPANY = ("Công ty TNHH Công nghệ Sao Mai (demo)",
           "Doanh nghiệp hư cấu dùng cho demo: phát triển phần mềm quản lý bán lẻ và phân tích dữ liệu cho khách hàng "
           "trong nước. Khoảng 80 nhân sự, văn phòng tại Cầu Giấy, Hà Nội.")
RECRUITER = ("ntd", "Trần Quốc Việt")

JOBS = {  # khóa -> JobIn
    "backend": dict(
        title="Lập trình viên Backend Python", category="công_nghệ_thông_tin_kỹ_thuật_số",
        description="Phát triển và bảo trì các dịch vụ API cho hệ thống quản lý bán lẻ; tối ưu truy vấn CSDL; viết kiểm "
                    "thử tự động; phối hợp với nhóm frontend và kiểm thử.",
        requirements="Tối thiểu 2 năm kinh nghiệm lập trình Python cho backend. Thành thạo FastAPI hoặc Django, "
                     "PostgreSQL, Docker, Git; hiểu REST API. Biết Redis, CI/CD là lợi thế. Đọc hiểu tài liệu tiếng Anh.",
        skills=["Python", "FastAPI", "Django", "PostgreSQL", "Docker", "Git", "REST API", "Redis"],
        edu_min="dai_hoc", exp_months=24, location="hà nội", salary_min=18, salary_max=30, auto_review_min=0.75),
    "data": dict(
        title="Chuyên viên Phân tích dữ liệu", category="công_nghệ_thông_tin_kỹ_thuật_số",
        description="Xây dựng báo cáo, dashboard doanh thu và tồn kho; phân tích hành vi khách hàng; đề xuất cải tiến "
                    "dựa trên số liệu cho phòng kinh doanh.",
        requirements="Từ 1 năm kinh nghiệm phân tích dữ liệu. Thành thạo SQL, Excel; dùng Python (Pandas) hoặc "
                     "Power BI để trực quan hóa; nắm vững thống kê cơ bản. Kỹ năng trình bày tốt.",
        skills=["SQL", "Python", "Pandas", "Power BI", "Excel", "Thống kê"],
        edu_min="dai_hoc", exp_months=12, location="hà nội", salary_min=15, salary_max=25),
    "ketoan": dict(
        title="Kế toán tổng hợp", category="tài_chính_kế_toán_ngân_hàng_bảo_hiểm",
        description="Hạch toán, tổng hợp số liệu, lập báo cáo tài chính và báo cáo thuế tháng/quý/năm; làm việc với cơ "
                    "quan thuế và kiểm toán độc lập.",
        requirements="Tốt nghiệp chuyên ngành Kế toán, Kiểm toán. Từ 3 năm kinh nghiệm kế toán tổng hợp. Sử dụng thành "
                     "thạo MISA, Excel; nắm vững luật thuế. Có chứng chỉ kế toán trưởng là lợi thế.",
        skills=["Kế toán tổng hợp", "MISA", "Excel", "Báo cáo thuế", "Báo cáo tài chính"],
        edu_min="cao_dang", exp_months=36, location="hà nội", salary_min=14, salary_max=20),
    "marketing": dict(
        title="Nhân viên Digital Marketing", category="marketing_truyền_thông_quảng_cáo_nội_dung",
        description="Lập kế hoạch và triển khai quảng cáo Google, Facebook; tối ưu SEO website; viết nội dung; đo lường "
                    "hiệu quả chiến dịch và báo cáo hằng tuần.",
        requirements="Từ 1 năm kinh nghiệm digital marketing. Biết chạy Google Ads, Facebook Ads, SEO; viết content "
                     "tốt; dùng Google Analytics, Canva.",
        skills=["Digital marketing", "SEO", "Google Ads", "Facebook Ads", "Content", "Google Analytics"],
        edu_min="cao_dang", exp_months=12, location="hà nội", salary_min=10, salary_max=18),
}

# Ứng viên HƯ CẤU. Thông tin cá nhân chỉ để minh họa ẩn danh (bị che trước khi xử lý); SĐT dạng 0900 000 xxx.
CANDIDATES = {
    "ungvien": dict(name="Hoàng Gia Bảo", dob="05/09/2001", gender="Nam", marital="Độc thân",
                    address="18 ngõ 42 Trần Duy Hưng, Cầu Giấy, Hà Nội", phone="0900 000 101",
                    title="Lập trình viên Python / Phân tích dữ liệu",
                    summary="Lập trình viên Python gần 3 năm kinh nghiệm xây dựng API và xử lý dữ liệu, muốn phát triển "
                            "theo hướng backend kết hợp phân tích dữ liệu.",
                    skills=["Python", "FastAPI", "SQL", "PostgreSQL", "Pandas", "Git", "Docker"],
                    exp=[("03/2024", "nay", "Lập trình viên Python", "Công ty Phần mềm An Phát",
                          "Xây dựng API bằng FastAPI và PostgreSQL cho hệ thống đặt hàng; viết script Pandas tổng hợp "
                          "báo cáo doanh thu; đóng gói dịch vụ bằng Docker."),
                         ("07/2023", "02/2024", "Thực tập sinh phát triển phần mềm", "Công ty Giải pháp Số Minh Long",
                          "Viết công cụ nhập liệu bằng Python, truy vấn SQL, quản lý mã nguồn bằng Git.")],
                    edu=("2019 - 2023", "Đại học Đại Nam", "Công nghệ thông tin", "Kỹ sư"),
                    lang="Tiếng Anh TOEIC 750", certs=[]),
    "uv1": dict(name="Nguyễn Minh Khoa", dob="21/04/1996", gender="Nam", marital="Đã kết hôn",
                address="25 Nguyễn Trãi, Thanh Xuân, Hà Nội", phone="0900 000 111",
                title="Backend Developer (Python)",
                summary="Hơn 6 năm phát triển backend Python cho thương mại điện tử, quen làm việc với hệ thống tải cao.",
                skills=["Python", "FastAPI", "Django", "PostgreSQL", "Redis", "Docker", "Git", "REST API", "CI/CD"],
                exp=[("01/2022", "nay", "Backend Developer", "Công ty Thương mại điện tử Sen Việt",
                      "Thiết kế REST API bằng FastAPI, Django; tối ưu truy vấn PostgreSQL; dùng Redis làm bộ đệm; "
                      "dựng CI/CD và triển khai bằng Docker."),
                     ("08/2020", "12/2021", "Lập trình viên Python", "Công ty Phần mềm Hòa Bình",
                      "Phát triển module quản lý kho bằng Django, viết kiểm thử tự động.")],
                edu=("2015 - 2020", "Đại học Bách khoa Hà Nội", "Kỹ thuật máy tính", "Kỹ sư"),
                lang="Tiếng Anh IELTS 6.5", certs=["AWS Certified Cloud Practitioner"]),
    "uv2": dict(name="Trần Thu Hà", dob="14/11/2001", gender="Nữ", marital="Độc thân",
                address="7 Lê Văn Lương, Thanh Xuân, Hà Nội", phone="0900 000 112",
                title="Lập trình viên Java",
                summary="Lập trình viên Java gần 3 năm kinh nghiệm, đang tìm hiểu thêm Python cho backend.",
                skills=["Java", "Spring Boot", "MySQL", "REST API", "Git", "Python"],
                exp=[("06/2024", "nay", "Lập trình viên Java", "Công ty Công nghệ Hải Đăng",
                      "Phát triển API bằng Spring Boot và MySQL cho ứng dụng ngân hàng số; viết unit test."),
                     ("01/2024", "05/2024", "Thực tập sinh", "Công ty Phần mềm Thăng Long",
                      "Viết công cụ nội bộ bằng Python, quản lý mã nguồn bằng Git.")],
                edu=("2019 - 2024", "Học viện Công nghệ Bưu chính Viễn thông", "Công nghệ thông tin", "Kỹ sư"),
                lang="Tiếng Anh TOEIC 680", certs=[]),
    "uv3": dict(name="Lê Hoàng Nam", dob="02/02/2000", gender="Nam", marital="Độc thân",
                address="102 Kim Mã, Ba Đình, Hà Nội", phone="0900 000 113",
                title="Chuyên viên phân tích dữ liệu",
                summary="Gần 4 năm phân tích dữ liệu bán lẻ, xây dựng dashboard Power BI và mô hình dự báo doanh số.",
                skills=["SQL", "Python", "Pandas", "Power BI", "Excel", "Thống kê", "Machine Learning"],
                exp=[("04/2023", "nay", "Chuyên viên phân tích dữ liệu", "Chuỗi bán lẻ Gia Phúc",
                      "Viết truy vấn SQL, xử lý dữ liệu bằng Python Pandas, xây dựng dashboard Power BI cho ban giám "
                      "đốc; phân tích thống kê hành vi mua hàng."),
                     ("09/2022", "03/2023", "Thực tập sinh phân tích dữ liệu", "Công ty Nghiên cứu Thị trường Tầm Nhìn",
                      "Làm sạch dữ liệu khảo sát bằng Excel và Python.")],
                edu=("2018 - 2022", "Đại học Kinh tế Quốc dân", "Thống kê kinh tế", "Cử nhân"),
                lang="Tiếng Anh IELTS 7.0", certs=["Google Data Analytics Certificate"]),
    "uv4": dict(name="Phạm Thị Lan", dob="30/06/1997", gender="Nữ", marital="Đã kết hôn",
                address="15 Ngọc Lâm, Long Biên, Hà Nội", phone="0900 000 114",
                title="Kế toán tổng hợp",
                summary="Hơn 7 năm làm kế toán, trong đó 6 năm kế toán tổng hợp tại doanh nghiệp thương mại, lập báo cáo tài chính và quyết toán thuế.",
                skills=["Kế toán tổng hợp", "MISA", "Excel", "Báo cáo thuế", "Báo cáo tài chính", "Kiểm toán"],
                exp=[("03/2021", "nay", "Kế toán tổng hợp", "Công ty Thương mại Đông Á",
                      "Hạch toán trên MISA, lập báo cáo tài chính và báo cáo thuế, làm việc với kiểm toán độc lập."),
                     ("07/2019", "02/2021", "Kế toán viên", "Công ty Xây dựng Trường Sơn",
                      "Kế toán công nợ, kho; lập tờ khai thuế GTGT bằng Excel và MISA.")],
                edu=("2015 - 2019", "Học viện Tài chính", "Kế toán", "Cử nhân"),
                lang="Tiếng Anh giao tiếp", certs=["Chứng chỉ kế toán trưởng"]),
    "uv5": dict(name="Vũ Đức Anh", dob="19/08/2000", gender="Nam", marital="Độc thân",
                address="60 Hoàng Quốc Việt, Cầu Giấy, Hà Nội", phone="0900 000 115",
                title="Digital Marketing Executive",
                summary="Gần 4 năm chạy quảng cáo và SEO cho thương hiệu tiêu dùng, quản lý ngân sách 200 triệu/tháng.",
                skills=["Digital marketing", "SEO", "Google Ads", "Facebook Ads", "Content", "Google Analytics", "Canva", "Excel"],
                exp=[("05/2023", "nay", "Digital Marketing Executive", "Công ty Mỹ phẩm Lan Chi",
                      "Lập kế hoạch và chạy Google Ads, Facebook Ads; tối ưu SEO website; viết content; báo cáo "
                      "hiệu quả bằng Google Analytics và Excel."),
                     ("09/2022", "04/2023", "Cộng tác viên nội dung", "Agency Sáng Tạo Mới",
                      "Viết bài chuẩn SEO, thiết kế ảnh bằng Canva.")],
                edu=("2018 - 2022", "Đại học Thương mại", "Marketing", "Cử nhân"),
                lang="Tiếng Anh TOEIC 720", certs=["Google Ads Search Certification"]),
    "uv6": dict(name="Đỗ Quỳnh Như", dob="11/12/2004", gender="Nữ", marital="Độc thân",
                address="9 Phố Vọng, Hai Bà Trưng, Hà Nội", phone="0900 000 116",
                title="Thực tập sinh / Fresher lập trình",
                summary="Sinh viên mới tốt nghiệp ngành CNTT, đã thực tập 6 tháng, muốn theo hướng backend.",
                skills=["Python", "HTML", "CSS", "JavaScript", "Git", "MySQL"],
                exp=[("01/2026", "06/2026", "Thực tập sinh lập trình web", "Công ty Phần mềm Nhật Minh",
                      "Làm giao diện bằng HTML, CSS, JavaScript; viết API nhỏ bằng Python Flask với MySQL.")],
                edu=("2022 - 2026", "Đại học Đại Nam", "Công nghệ thông tin", "Kỹ sư"),
                lang="Tiếng Anh TOEIC 600", certs=[]),
}

for _k, _c in CANDIDATES.items():  # email hư cấu trong CV (tên miền example.com dành riêng cho ví dụ)
    _c["email"] = f"{_k}.cv@example.com"

# (ứng viên, tin, kịch bản) — NTD thao tác qua API như người dùng thật, theo đúng các bước được phép của quy trình:
#   submitted / reviewing        : chỉ nộp / đã mở xem
#   stale                        : nộp từ 5 ngày trước, chưa xem (hiện ở "Việc cần làm")
#   interview_reschedule         : hẹn vòng 1, ứng viên xin đổi lịch (hiện ở "Việc cần làm")
#   interview_need_score         : vòng 1 đã qua giờ, chưa điểm danh / chấm phiếu (hiện ở "Việc cần làm", "Phòng phỏng vấn")
#   round2                       : vòng 1 đã chấm phiếu, đã hẹn vòng 2 trực tuyến, chưa xác nhận (ứng viên chính bấm khi trình bày)
#   offered / hired              : đã phỏng vấn + chấm phiếu -> thư mời nhận việc (hired: ứng viên tự nhận lời)
#   rejected                     : từ chối kèm lý do nội bộ + thư gửi ứng viên
PLAN = [("uv1", "backend", "interview_reschedule"), ("uv2", "backend", "interview_need_score"), ("uv6", "backend", "stale"),
        ("uv3", "backend", "submitted"), ("uv3", "data", "offered"), ("ungvien", "data", "round2"),
        ("uv5", "data", "rejected"), ("uv4", "ketoan", "hired"), ("uv5", "marketing", "reviewing")]
OFFICE = "Phòng họp tầng 5, 1 Duy Tân, Cầu Giấy, Hà Nội"
INTERVIEWER = {"backend": "Chị Lan — Trưởng nhóm Backend", "data": "Anh Quân — Trưởng phòng Dữ liệu", "ketoan": "Chị Hà — Kế toán trưởng"}
SCORES = {("uv3", "data"): ({"expertise": 5, "problem_solving": 4, "communication": 4, "attitude": 5}, "strong_yes",
                            "Làm bài tập Power BI nhanh, giải thích rõ cách mô hình hóa dữ liệu bán hàng."),
          ("ungvien", "data"): ({"expertise": 4, "problem_solving": 4, "communication": 3, "attitude": 5}, "yes",
                                "SQL tốt, cần hỏi sâu thêm về Python/pandas ở vòng 2 với trưởng nhóm."),
          ("uv4", "ketoan"): ({"expertise": 5, "problem_solving": 4, "communication": 5, "attitude": 5}, "strong_yes",
                              "Nắm chắc nghiệp vụ thuế, báo cáo tài chính; đi làm được ngay.")}
OFFERS = {("uv3", "data"): 22, ("uv4", "ketoan"): 16}
DISCOVERABLE = ("ungvien", "uv2", "uv4", "uv5", "uv6")
INVITES = [  # (ứng viên, tin, lời nhắn): ungvien chưa trả lời (người trình bày tự nộp), uv2 không quan tâm, uv6 nộp hồ sơ
    ("ungvien", "backend", "Chào bạn, hồ sơ của bạn khớp phần lớn kỹ năng Python/FastAPI nhóm đang cần. "
                           "Mời bạn xem tin và nộp hồ sơ nếu quan tâm."),
    ("uv2", "data", "Nhóm dữ liệu đang tuyển, mời bạn tham khảo vị trí Phân tích dữ liệu."),
    ("uv6", "data", "Mời bạn tham khảo vị trí Phân tích dữ liệu — phù hợp với bạn mới ra trường, có người hướng dẫn."),
]
NOTES = {("uv1", "backend"): "Kinh nghiệm FastAPI + Redis đúng nhu cầu; hỏi thêm về hệ thống tải cao.",
         ("uv5", "data"): "Thiên về marketing, chưa có kinh nghiệm SQL/Power BI.",
         ("uv3", "data"): "Dashboard Power BI tốt; đã thống nhất mức lương."}


def make_cv(c: dict) -> bytes:
    """CV DOCX tiếng Việt theo bố cục thường gặp (thông tin cá nhân, mục tiêu, kinh nghiệm, học vấn, kỹ năng...)."""
    d = Document()
    d.add_heading(c["name"], 0)
    d.add_paragraph(c["title"])
    d.add_paragraph(f"Ngày sinh: {c['dob']}  |  Giới tính: {c['gender']}  |  Tình trạng hôn nhân: {c['marital']}")
    d.add_paragraph(f"Điện thoại: {c['phone']}  |  Email: {c['email']}")
    d.add_paragraph(f"Địa chỉ: {c['address']}")
    d.add_heading("Mục tiêu nghề nghiệp", 1)
    d.add_paragraph(c["summary"])
    d.add_heading("Kinh nghiệm làm việc", 1)
    for start, end, role, comp, desc in c["exp"]:
        d.add_paragraph(f"{start} - {end}: {role} tại {comp}")
        d.add_paragraph(desc)
    d.add_heading("Học vấn", 1)
    years, school, major, degree = c["edu"]
    d.add_paragraph(f"{years}: {school} — Chuyên ngành {major} ({degree})")
    d.add_heading("Kỹ năng", 1)
    d.add_paragraph(", ".join(c["skills"]))
    d.add_heading("Ngoại ngữ", 1)
    d.add_paragraph(c["lang"])
    if c["certs"]:
        d.add_heading("Chứng chỉ", 1)
        for x in c["certs"]:
            d.add_paragraph(x)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


class Api:
    """Gọi API bằng thư viện chuẩn (chạy được cả trên máy lẫn trong container backend)."""

    def __init__(self, base: str, token: str | None = None):
        self.base, self.token = base.rstrip("/"), token

    def call(self, method: str, path: str, body=None, form=None, file=None):
        headers, data = {}, None
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if file:  # (tên file, nội dung) -> multipart/form-data
            b = uuid.uuid4().hex
            data = (f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{file[0]}\"\r\n"
                    f"Content-Type: application/octet-stream\r\n\r\n").encode() + file[1] + f"\r\n--{b}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={b}"
        elif form is not None:
            data, headers["Content-Type"] = parse.urlencode(form).encode(), "application/x-www-form-urlencoded"
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        req = request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with request.urlopen(req, timeout=120) as r:
                raw = r.read()
                return r.status, json.loads(raw) if raw else None
        except error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, raw.decode(errors="replace")

    def ok(self, method: str, path: str, what: str, **kw):
        code, data = self.call(method, path, **kw)
        if code >= 400:
            raise SystemExit(f"Lỗi khi {what}: HTTP {code} {data}")
        return data


def account(api: Api, key: str, name: str, role: str, password: str, company: str | None = None) -> Api:
    email = f"{key}@{DOMAIN}"
    code, data = api.call("POST", "/api/auth/register", body={"email": email, "password": password, "full_name": name,
                                                             "role": role, "company_name": company, "consent": True})
    if code == 409:
        raise SystemExit(f"{email} đã tồn tại — xóa dữ liệu demo cũ trước: cleanup_test_data.py --demo --apply")
    if code >= 400:
        raise SystemExit(f"Lỗi đăng ký {email}: HTTP {code} {data}")
    tok = api.ok("POST", "/api/auth/login", f"đăng nhập {email}", form={"username": email, "password": password})
    return Api(api.base, tok["access_token"])


def upload_cv(u: Api, key: str, c: dict) -> int:
    cv = u.ok("POST", "/api/cvs", f"tải CV {key}", file=(f"CV_{key}.docx", make_cv(c)))
    for _ in range(120):  # phân tích chạy nền: đọc -> ẩn danh -> trích xuất -> mã hóa -> nhóm ngành
        cur = u.ok("GET", f"/api/cvs/{cv['id']}", "xem CV")
        if cur["parse_status"] == "done":
            return cv["id"]
        if cur["parse_status"] == "failed":
            raise SystemExit(f"CV {key} phân tích lỗi: {cur.get('parse_error')}")
        time.sleep(1)
    raise SystemExit(f"CV {key} phân tích quá 120 giây")


def write_live_cv(out: Path) -> Path:
    """CV thứ hai của ứng viên chính (thêm Redis, REST API) để tải lên trực tiếp khi trình bày."""
    out.mkdir(parents=True, exist_ok=True)
    f = out / "CV_Hoang_Gia_Bao.docx"
    f.write_bytes(make_cv(dict(CANDIDATES["ungvien"], skills=CANDIDATES["ungvien"]["skills"] + ["Redis", "REST API"])))
    return f


def next_weekday(days: int, hour: int, minute: int = 0) -> str:
    d = date.today() + timedelta(days=days)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=VN).isoformat()


def shift(app_id: int, days: int):
    """Lùi toàn bộ mốc thời gian của một hồ sơ về quá khứ (ngày nộp, nhật ký, các vòng phỏng vấn) để có dữ liệu
    "đã diễn ra" — API không cho hẹn giờ trong quá khứ. Cần truy cập CSDL như cleanup_test_data.py
    (chạy trên máy có .env hoặc trong container backend)."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import Application, ApplicationEvent
    d = timedelta(days=days)
    with SessionLocal() as db:
        a = db.get(Application, app_id)
        a.created_at -= d
        for iv in a.interviews:
            iv.at -= d
            iv.created_at -= d
        for ev in db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == app_id)):
            ev.created_at -= d
            if isinstance(ev.data, dict) and ev.data.get("at"):
                ev.data = {**ev.data, "at": (datetime.fromisoformat(ev.data["at"]) - d).isoformat()}
        if a.interview_at:
            a.interview_at -= d
        db.commit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost", help="địa chỉ hệ thống (nginx :80 hoặc backend :8000)")
    ap.add_argument("--password", default=None, help="mật khẩu chung cho tài khoản demo (mặc định: sinh ngẫu nhiên)")
    ap.add_argument("--out", default=str(ROOT / "data" / "demo"), help="thư mục ghi CV mẫu để tải lên khi trình bày")
    ap.add_argument("--cv-only", action="store_true", help="chỉ ghi file CV mẫu ra --out (không gọi API)")
    a = ap.parse_args()
    if a.cv_only:
        print("CV mẫu:", write_live_cv(Path(a.out)))
        return
    pw = a.password or "Demo-" + secrets.token_urlsafe(6)
    api, t0 = Api(a.base), time.time()

    ntd = account(api, RECRUITER[0], RECRUITER[1], "recruiter", pw, COMPANY[0])
    ntd.ok("PATCH", "/api/auth/me", "cập nhật công ty",
           body={"full_name": RECRUITER[1], "company_name": COMPANY[0], "company_description": COMPANY[1]})
    deadline = (date.today() + timedelta(days=45)).isoformat()
    jobs = {k: ntd.ok("POST", "/api/jobs", f"đăng tin {k}", body={**j, "deadline": deadline})["id"] for k, j in JOBS.items()}
    print(f"NTD + {len(jobs)} tin")

    users, cvs = {}, {}
    for key, c in CANDIDATES.items():
        users[key] = account(api, key, c["name"], "candidate", pw)
        cvs[key] = upload_cv(users[key], key, c)
        print(f"  ứng viên {key}: CV #{cvs[key]} đã phân tích")
    users["ungvien"].ok("PATCH", "/api/auth/me", "thêm SĐT", body={"full_name": CANDIDATES["ungvien"]["name"],
                                                                     "phone": CANDIDATES["ungvien"]["phone"]})

    for cand, job, step in PLAN:
        app = users[cand].ok("POST", "/api/applications", f"{cand} ứng tuyển {job}",
                             body={"job_id": jobs[job], "cv_id": cvs[cand]})
        aid, path = app["id"], f"/api/applications/{app['id']}"
        if step not in ("submitted", "stale") and app["status"] == "submitted":
            ntd.ok("PATCH", path, "chuyển Đang xem xét", body={"status": "reviewing"})

        def round_(days: int, hour: int, minute: int = 0, online: bool = False, msg: str | None = None) -> int:
            body = {"at": next_weekday(days, hour, minute), "duration_min": 45 if online else 60, "force": True,
                    "mode": "online" if online else "onsite", "interviewer": INTERVIEWER.get(job),
                    "location": "https://meet.google.com/abc-defg-hij" if online else OFFICE, "message": msg}
            return ntd.ok("POST", path + "/interviews", "hẹn phỏng vấn", body=body)["id"]

        if step == "stale":
            shift(aid, 5)
        elif step == "interview_reschedule":
            iid = round_(3, 9, 30, msg="Mang theo laptop để làm bài tập nhỏ về FastAPI (30 phút).")
            ntd.ok("PUT", f"/api/interviews/{iid}/notes", "ghi chú chuẩn bị",
                   body={"notes": "Chuẩn bị: hỏi kỹ phần Redis cache và cách xử lý tải cao; bài tập FastAPI 30 phút."})
            users[cand].ok("POST", f"/api/interviews/{iid}/respond", "xin đổi lịch",
                           body={"response": "reschedule", "note": "Sáng hôm đó em có lịch bảo vệ khóa luận, em xin dời sang chiều cùng ngày hoặc sáng hôm sau ạ."})
        elif step == "interview_need_score":
            round_(1, 15)
            shift(aid, 7)
        elif step in ("round2", "offered", "hired"):
            iid = round_(1, 14 if step == "round2" else 10)
            shift(aid, 14 if step == "hired" else 7)
            ratings, rec, comment = SCORES[(cand, job)]
            ntd.ok("POST", f"/api/interviews/{iid}/attendance", "điểm danh", body={"attended": True})
            ntd.ok("PUT", f"/api/interviews/{iid}/notes", "ghi chú phỏng vấn", body={"notes": comment})
            ntd.ok("PUT", f"/api/interviews/{iid}/scorecard", "chấm phiếu phỏng vấn",
                   body={"ratings": ratings, "recommendation": rec, "comment": comment})
            ntd.ok("PUT", f"/api/interviews/{iid}/result", "kết luận vòng", body={"result": "pass"})
            if step == "round2":
                round_(2, 14, online=True, msg="Vòng 2 trao đổi chuyên môn với trưởng nhóm (Python, pandas) qua Google Meet.")
            else:
                ntd.ok("PUT", path + "/offer-letter", "gửi thư mời nhận việc", body={
                    "salary": OFFERS[(cand, job)], "start_date": (date.today() + timedelta(days=21)).isoformat(),
                    "deadline": (date.today() + timedelta(days=5)).isoformat(),
                    "message": f"Chúc mừng bạn! {COMPANY[0]} trân trọng mời bạn đảm nhận vị trí {JOBS[job]['title']}. "
                               "Bạn vui lòng phản hồi trên hệ thống trước hạn."})
                if step == "hired":
                    users[cand].ok("POST", path + "/offer", "nhận lời mời", body={"accept": True})
        elif step == "rejected":
            ntd.ok("PATCH", path, "từ chối", body={"status": "rejected", "reason": "skills", "message":
                   f"Cảm ơn bạn đã quan tâm đến vị trí {JOBS[job]['title']}. Sau khi xem xét, chúng tôi nhận thấy hồ sơ "
                   "chưa phù hợp với yêu cầu hiện tại (SQL, Power BI). Chúc bạn sớm tìm được công việc phù hợp."})
        if (cand, job) in NOTES:
            ntd.ok("PATCH", path, "ghi chú", body={"note": NOTES[(cand, job)]})
        print(f"  {cand} -> {job}: {step} (điểm {app['score']:.0%})" if app.get("score") is not None else f"  {cand} -> {job}: {step}")

    # tìm ứng viên tiềm năng: vài ứng viên tự cho phép NTD tìm thấy hồ sơ (ẩn danh); NTD gửi lời mời — ứng viên tự quyết định
    for key in DISCOVERABLE:
        users[key].ok("PATCH", "/api/auth/me", "cho phép tìm thấy hồ sơ", body={"full_name": CANDIDATES[key]["name"], "discoverable": True})
    for cand, job, msg in INVITES:
        inv = ntd.ok("POST", f"/api/talent/job/{jobs[job]}/invite", f"mời {cand} ứng tuyển {job}", body={"cv_id": cvs[cand], "message": msg})
        if cand == "uv2":
            users[cand].ok("POST", f"/api/talent/invitations/{inv['id']}/decline", "không quan tâm")
        elif cand == "uv6":
            users[cand].ok("POST", "/api/applications", "nộp hồ sơ từ lời mời", body={"job_id": jobs[job], "cv_id": cvs[cand]})
    print(f"  {len(DISCOVERABLE)} ứng viên cho phép tìm thấy hồ sơ, {len(INVITES)} lời mời ứng tuyển")

    main_u = users["ungvien"]  # lưu vài việc để trang "Việc đã lưu" có dữ liệu
    recs = main_u.ok("GET", f"/api/match/jobs?cv_id={cvs['ungvien']}&k=5", "gợi ý việc")
    for j in [jobs["backend"]] + [m["job"]["id"] for m in recs if m["job"]["id"] not in jobs.values()][:2]:
        main_u.ok("PUT", f"/api/jobs/{j}/save", "lưu việc")

    live = write_live_cv(Path(a.out))
    print(f"\nXong sau {time.time() - t0:.0f} giây. Tài khoản demo (mật khẩu chung: {pw}):")
    print(f"  Nhà tuyển dụng : {RECRUITER[0]}@{DOMAIN}")
    print(f"  Ứng viên chính : ungvien@{DOMAIN}   (chưa nộp tin \"{JOBS['backend']['title']}\" — đã được NTD mời, để ứng tuyển"
          " trực tiếp; có lịch phỏng vấn vòng 2 chờ xác nhận)")
    print(f"  Ứng viên khác  : {', '.join(k + '@' + DOMAIN for k in CANDIDATES if k != 'ungvien')}")
    print("  Quản trị       : ADMIN_EMAIL / ADMIN_PASSWORD trong .env")
    print(f"  CV mẫu để tải lên khi trình bày: {live}")


if __name__ == "__main__":
    main()
