"""Kiểm thử hiệu năng (Locust) — đo thời gian phản hồi API khi nhiều người dùng đồng thời (đề cương mục 8.5).

  docker compose up -d --build     # rồi chạy nóng 30 giây (-t 30s, bỏ kết quả): ngay sau khi dựng lại container số đo chậm hơn hẳn
  .venv/Scripts/locust -f tests/load/locustfile.py --host http://localhost --headless -u 50 -r 5 -t 2m \
      --csv reports/load/locust
  docker compose exec -T backend python -X utf8 backend/scripts/cleanup_test_data.py --apply   # xóa tài khoản load_*

Kết quả (reports/load/locust_stats.csv: median, p95, RPS, lỗi) dùng cho chương 4.4. Ba nhóm người dùng tự tạo dữ liệu:
- Khách (không đăng nhập): trang chủ, tìm việc, xem tin + việc tương tự, thị trường việc làm.
- Ứng viên: đăng ký, tải CV DOCX, chờ phân tích xong (thời gian tải lên -> xong ghi thành dòng riêng
  "CV phân tích (tải lên -> xong)"), rồi xin gợi ý việc làm, kỹ năng nên bổ sung, ứng tuyển, xem đơn và thông báo.
- Nhà tuyển dụng: đăng ký kèm công ty, đăng một tin, kiểm tra tin nháp, xem tổng quan; đi quy trình tuyển dụng trên hồ sơ
  ứng viên (do nhóm ứng viên nộp vào tin của NTD tải): danh sách xếp hạng, hồ sơ chi tiết + lịch sử, chuyển "Đang xem xét",
  hẹn phỏng vấn; lịch phỏng vấn và báo cáo tuyển dụng.

Không gọi LLM và không bấm "Tìm thêm trên trang khác" (POST /api/match/external gọi API công khai của trang ngoài — không được
dùng để thử tải; chỉ đo phần xem trước từ khóa). Chatbot chỉ được hỏi khi đặt LOAD_CHAT=1, dùng lúc máy chủ chưa có khóa Claude API
(chế độ cơ bản, không tốn phí).
"""
import io
import os
import random
import time
import uuid

from docx import Document
from locust import HttpUser, between, events, task

QUERIES = ["java", "kế toán", "marketing", "python", "nhân sự", "bán hàng", "data", "thiết kế", ""]
CATEGORIES = [None, "công_nghệ_thông_tin_kỹ_thuật_số", "tài_chính_kế_toán_ngân_hàng_bảo_hiểm",
              "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng", "marketing_truyền_thông_quảng_cáo_nội_dung"]
SKILL_SETS = [
    ["Python", "SQL", "Docker", "Git", "FastAPI"],
    ["Java", "Spring Boot", "MySQL", "REST API", "Git"],
    ["Kế toán tổng hợp", "Excel", "MISA", "Báo cáo thuế", "Kiểm toán"],
    ["Digital marketing", "SEO", "Google Ads", "Facebook Ads", "Content"],
]


def make_cv(skills: list[str]) -> bytes:
    """CV DOCX giả (không có dữ liệu cá nhân thật) để đo cả luồng đọc + ẩn danh + trích xuất + embedding."""
    d = Document()
    d.add_heading("Load Test", 0)
    d.add_paragraph("Vị trí mong muốn: Nhân viên " + skills[0])
    d.add_heading("Kỹ năng", 1)
    d.add_paragraph(", ".join(skills))
    d.add_heading("Kinh nghiệm làm việc", 1)
    d.add_paragraph(f"01/2022 - nay: Nhân viên {skills[0]} tại Công ty ABC. Sử dụng {skills[1]} và {skills[2]}.")
    d.add_paragraph(f"06/2020 - 12/2021: Thực tập sinh tại Công ty XYZ, làm việc với {skills[3]}.")
    d.add_heading("Học vấn", 1)
    d.add_paragraph("2016 - 2020: Đại học, chuyên ngành liên quan")
    d.add_heading("Ngoại ngữ", 1)
    d.add_paragraph("Tiếng Anh TOEIC 700")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


FILTERS = [{"work_type": "freelance"}, {"origin": "external"}, {"work_type": "part_time"}]
CHAT = ["Việc làm nào phù hợp với tôi nhất?", "Có việc freelance nào hợp với tôi không?", "Vì sao việc 1 phù hợp?", "Tôi còn thiếu kỹ năng gì?"]
CV_FILES = [make_cv(s) for s in SKILL_SETS]
JOB_IDS: list[int] = []  # id tin có thật, lấy từ kết quả tìm kiếm (không đoán id)
POSTED: list[int] = []   # tin do nhóm NTD (tải) đăng — ứng viên (tải) nộp vào để NTD có hồ sơ mà xử lý


def _register(client, role: str, **extra) -> dict:
    email = f"load_{uuid.uuid4().hex[:10]}@example.com"
    client.post("/api/auth/register", json={"email": email, "password": "Passw0rd!", "full_name": "Load Test",
                                            "role": role, "consent": True, **extra}, name="register")
    r = client.post("/api/auth/login", data={"username": email, "password": "Passw0rd!"}, name="login")
    return {"Authorization": f"Bearer {r.json().get('access_token', '')}"} if r.ok else {}


class Visitor(HttpUser):
    """Khách duyệt tin tuyển dụng (luồng phổ biến nhất, không cần đăng nhập)."""
    weight = 4
    wait_time = between(1, 3)

    @task(5)
    def search_jobs(self):
        r = self.client.get("/api/jobs", params={"q": random.choice(QUERIES), "page": random.randint(1, 3)},
                            name="/api/jobs?q")
        if r.ok and len(JOB_IDS) < 2000:
            JOB_IDS.extend(j["id"] for j in r.json().get("items", []))

    @task(3)
    def view_job(self):
        if JOB_IDS:
            jid = random.choice(JOB_IDS)
            self.client.get(f"/api/jobs/{jid}", name="/api/jobs/{id}")
            self.client.get(f"/api/jobs/{jid}/similar", name="/api/jobs/{id}/similar")

    @task(1)
    def home(self):
        self.client.get("/api/jobs/overview", name="/api/jobs/overview")
        self.client.get("/api/admin/categories", name="/api/admin/categories")

    @task(1)
    def market(self):
        cat = random.choice(CATEGORIES)
        self.client.get("/api/jobs/market", params={"category": cat} if cat else {}, name="/api/jobs/market")


class Candidate(HttpUser):
    """Ứng viên: tải CV, chờ phân tích, rồi dùng gợi ý việc làm (pgvector + chấm điểm lại)."""
    weight = 2
    wait_time = between(2, 5)

    def on_start(self):
        self.headers = _register(self.client, "candidate")
        self.cv_id = None
        self.jobs: list[int] = []
        t0 = time.perf_counter()
        r = self.client.post("/api/cvs", headers=self.headers, name="/api/cvs (tải lên)",
                             files={"file": ("cv.docx", random.choice(CV_FILES),
                                             "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        if not r.ok:
            return
        cv_id = r.json()["id"]
        for _ in range(120):  # chờ tối đa ~2 phút
            s = self.client.get(f"/api/cvs/{cv_id}", headers=self.headers, name="/api/cvs/{id} (chờ phân tích)").json()
            if s.get("parse_status") in ("done", "failed"):
                break
            time.sleep(1)
        ok = s.get("parse_status") == "done"
        events.request.fire(request_type="CV", name="phân tích (tải lên -> xong)",
                            response_time=(time.perf_counter() - t0) * 1000, response_length=0, context={},
                            exception=None if ok else RuntimeError(s.get("parse_status")))
        if ok:
            self.cv_id = cv_id

    @task(4)
    def recommend(self):
        if self.cv_id:
            r = self.client.get("/api/match/jobs", params={"cv_id": self.cv_id, "k": 10}, headers=self.headers,
                                name="/api/match/jobs")
            if r.ok:
                self.jobs = [x["job"]["id"] for x in r.json()]

    @task(2)
    def recommend_filtered(self):
        """Gợi ý có lọc: freelance, bán thời gian, việc từ trang ngoài."""
        if self.cv_id:
            self.client.get("/api/match/jobs", params={"cv_id": self.cv_id, "k": 10, **random.choice(FILTERS)}, headers=self.headers,
                            name="/api/match/jobs (lọc hình thức, nguồn)")

    @task(1)
    def external_preview(self):
        if self.cv_id:
            self.client.get(f"/api/match/external/{self.cv_id}", headers=self.headers, name="/api/match/external/{cv_id} (xem trước từ khóa)")

    @task(2)
    def chat(self):
        if self.cv_id and os.environ.get("LOAD_CHAT") == "1":
            self.client.post(f"/api/chat/{self.cv_id}", json={"message": random.choice(CHAT)}, headers=self.headers,
                             name="/api/chat/{cv_id} (chế độ cơ bản)")

    @task(1)
    def skill_gains(self):
        if self.cv_id:
            self.client.get("/api/match/skill-gains", params={"cv_id": self.cv_id}, headers=self.headers,
                            name="/api/match/skill-gains")

    @task(1)
    def apply(self):
        pool = POSTED if POSTED and random.random() < 0.6 else self.jobs  # phần lớn nộp vào tin của NTD (tải)
        if self.cv_id and pool:
            with self.client.post("/api/applications", json={"job_id": random.choice(pool), "cv_id": self.cv_id},
                                  headers=self.headers, name="/api/applications (ứng tuyển)",
                                  catch_response=True) as r:
                if r.status_code == 409:  # đã ứng tuyển tin này: đúng nghiệp vụ, không tính lỗi
                    r.success()

    @task(2)
    def my_stuff(self):
        self.client.get("/api/applications/mine", headers=self.headers, name="/api/applications/mine")
        self.client.get("/api/notifications", headers=self.headers, name="/api/notifications")


DRAFT = {"title": "Nhân viên kinh doanh", "category": "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng", "location": "Hà Nội",
         "description": "Tìm kiếm khách hàng, tư vấn sản phẩm, chăm sóc khách hàng.",
         "requirements": "Tốt nghiệp cao đẳng trở lên, kỹ năng giao tiếp, đàm phán, ưu tiên có kinh nghiệm bán hàng.",
         "skills": ["giao tiếp", "đàm phán", "chăm sóc khách hàng"], "edu_min": "cao_dang", "exp_months": 12,
         "salary_min": 10, "salary_max": 15}


POST = {**DRAFT, "title": "Lập trình viên Python (load test)", "category": "công_nghệ_thông_tin_kỹ_thuật_số",
        "description": "Phát triển API bằng Python/FastAPI, làm việc với SQL và Docker.",
        "requirements": "Tốt nghiệp đại học CNTT, có kinh nghiệm Python, SQL, Docker, Git.",
        "skills": ["Python", "SQL", "Docker", "Git", "FastAPI"], "edu_min": "dai_hoc", "salary_min": 15, "salary_max": 25}


class Recruiter(HttpUser):
    """Nhà tuyển dụng: kiểm tra tin nháp (tương tự 50 tin, lương, câu chữ phân biệt), xem tổng quan, xử lý hồ sơ
    theo quy trình (xếp hạng, chi tiết, xem xét, hẹn phỏng vấn), lịch phỏng vấn, báo cáo."""
    weight = 1
    wait_time = between(3, 6)

    def on_start(self):
        self.headers = _register(self.client, "recruiter", company_name="Load Test Co")
        self.job = None
        r = self.client.post("/api/jobs", json=POST, headers=self.headers, name="/api/jobs (đăng tin)")
        if r.ok:
            self.job = r.json()["id"]
            POSTED.append(self.job)

    @task(4)
    def pipeline(self):
        """Xem danh sách xếp hạng của tin, mở một hồ sơ, làm bước tiếp theo hợp lệ (xem xét -> hẹn phỏng vấn)."""
        if not self.job:
            return
        r = self.client.get(f"/api/applications/job/{self.job}", headers=self.headers, name="/api/applications/job/{id}")
        apps = r.json() if r.ok else []
        if not apps:
            return
        a = random.choice(apps)
        self.client.get(f"/api/applications/{a['id']}/detail", headers=self.headers, name="/api/applications/{id}/detail")
        self.client.get(f"/api/applications/{a['id']}/timeline", headers=self.headers, name="/api/applications/{id}/timeline")
        if a["status"] == "submitted":
            self.client.patch(f"/api/applications/{a['id']}", json={"status": "reviewing"}, headers=self.headers,
                              name="/api/applications/{id} (xem xét)")
        elif a["status"] == "reviewing":
            at = time.strftime("%Y-%m-%dT%H:00:00+07:00", time.localtime(time.time() + random.randint(2, 20) * 86400))
            self.client.post(f"/api/applications/{a['id']}/interviews", headers=self.headers,
                             json={"at": at, "location": "Phòng họp tầng 3", "mode": "onsite", "duration_min": 60, "force": True},
                             name="/api/applications/{id}/interviews (hẹn phỏng vấn)")

    @task(1)
    def calendar_report(self):
        self.client.get("/api/interviews/calendar", headers=self.headers, name="/api/interviews/calendar")
        self.client.get("/api/applications/recruiter/report", headers=self.headers, name="/api/applications/recruiter/report")

    @task(2)
    def check_draft(self):
        self.client.post("/api/jobs/check", json=DRAFT, headers=self.headers, name="/api/jobs/check")

    @task(3)
    def overview(self):
        self.client.get("/api/jobs/mine", headers=self.headers, name="/api/jobs/mine")
        self.client.get("/api/applications/recruiter/summary", headers=self.headers,
                        name="/api/applications/recruiter/summary")
