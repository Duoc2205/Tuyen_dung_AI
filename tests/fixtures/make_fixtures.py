"""Dữ liệu HƯ CẤU tối thiểu để chạy tests/backend khi không có data/ (CI: data/ không commit).

  python tests/fixtures/make_fixtures.py         # ghi data/processed/vietjobs/jobs_clean.parquet (từ chối nếu đã có)
  python tests/fixtures/make_fixtures.py --pdf   # tạo lại cv_java.pdf (đã commit; cần phông Arial)

Backend chỉ đọc file tin này để lập từ điển kỹ năng cho bộ trích xuất theo quy tắc. Tin do nhóm tự viết, không lấy từ
VietJobs; không dùng cho thực nghiệm (số liệu trong reports/ luôn từ dữ liệu thật).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JOBS = ROOT / "data" / "processed" / "vietjobs" / "jobs_clean.parquet"
CV = Path(__file__).with_name("cv_java.pdf")

# chức danh -> (kỹ năng chuyên môn, kỹ năng mềm)
ROLES = {
    "Java Developer": ("java, java spring boot, spring, mysql, docker, git, rest api", "tư duy logic, làm việc nhóm"),
    "Python Developer": ("python, django, postgresql, docker, sql, git", "tư duy hệ thống, làm việc nhóm"),
    "Frontend Developer": ("javascript, typescript, react, html, css", "ham học hỏi, giao tiếp"),
    "Kỹ sư DevOps": ("docker, kubernetes, gcp, aws, linux", "lập kế hoạch, tư duy hệ thống"),
    "Chuyên viên phân tích dữ liệu": ("sql, python, power bi, excel, matlab", "tư duy logic, thuyết trình"),
    "Kế toán tổng hợp": ("misa, kế toán thuế, excel, báo cáo tài chính", "cẩn thận, trung thực"),
    "Nhân viên kinh doanh": ("tư vấn bán hàng, chăm sóc khách hàng, crm", "giao tiếp, đàm phán"),
    "Chuyên viên marketing": ("seo, google ads, facebook ads, content marketing", "sáng tạo, làm việc nhóm"),
    "Nhân viên thiết kế đồ họa": ("photoshop, illustrator, figma", "sáng tạo, ham học hỏi"),
    "Chuyên viên tuyển dụng": ("tuyển dụng, đào tạo, luật lao động", "giao tiếp, lập kế hoạch"),
}
REPEAT = 24  # từ vựng chức danh cần >= 20 tin (tdai.parser.lexicons)


def make_jobs():
    import pandas as pd
    if JOBS.exists():
        sys.exit(f"Đã có {JOBS} — không ghi đè dữ liệu thật.")
    rows = []
    for title, (tech, soft) in ROLES.items():
        for _ in range(REPEAT):
            rows.append({"jd_id": f"fx_{len(rows):04d}", "job_title": title, "split": "train",
                         "technical_skills": tech.split(", "), "soft_skills": soft.split(", "),
                         "description": f"Tuyển {title} làm việc tại công ty hư cấu.",
                         "requirements_text": f"Có kinh nghiệm: {tech}. Kỹ năng mềm: {soft}."})
    JOBS.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(JOBS)
    print(f"{JOBS}: {len(rows)} tin hư cấu")


def make_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas
    pdfmetrics.registerFont(TTFont("vn", "arial.ttf"))
    lines = """NGUYỄN MINH HƯ CẤU
Java Developer
THÔNG TIN CÁ NHÂN
Email: ungvien00016@example.com
Điện thoại: 0900 000 016
Năm sinh: 2002
Nơi ở: Hà Nội
MỤC TIÊU NGHỀ NGHIỆP
Phát triển ở vị trí Java Developer trong môi trường chuyên nghiệp.
KINH NGHIỆM LÀM VIỆC
Java Developer — Công ty TNHH Phần mềm Giả Định
02/2024 – 07/2025
- Phát triển dịch vụ REST API cho hệ thống quản lý bán hàng, tối ưu truy vấn cơ sở dữ liệu.
HỌC VẤN
2023 | Trường Cao đẳng Giả Định | Cao đẳng – Hệ thống thông tin
KỸ NĂNG CHUYÊN MÔN
- java
- java spring boot
- typescript
- postgresql
- gcp
KỸ NĂNG MỀM
- tư duy hệ thống
- tư duy logic
- lập kế hoạch
- ham học hỏi""".split("\n")
    c = Canvas(str(CV), pagesize=A4, invariant=1)  # invariant: không ghi giờ tạo -> tạo lại ra đúng file cũ
    c.setTitle("CV hư cấu cho kiểm thử")
    y = 800
    for i, s in enumerate(lines):
        c.setFont("vn", 18 if i == 0 else 12 if s.isupper() or i == 1 else 10)
        c.drawString(50, y, s)
        y -= 26 if i == 0 else 18
    c.save()
    print(f"{CV}: {CV.stat().st_size} byte")


if __name__ == "__main__":
    make_pdf() if "--pdf" in sys.argv else make_jobs()
