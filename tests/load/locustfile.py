"""Kiểm thử hiệu năng (Locust) — đo thời gian phản hồi API khi nhiều người dùng đồng thời (đề cương mục 8.5).

  docker compose up -d db  &&  uvicorn ... (hoặc docker compose up -d)
  .venv/Scripts/locust -f tests/load/locustfile.py --host http://localhost:8000 \
      --headless -u 50 -r 5 -t 2m --csv reports/load/locust
Kết quả (reports/load/locust_stats.csv: median, p95, RPS, lỗi) dùng cho chương 4.4.

Không gọi chatbot/LLM (tốn phí, phụ thuộc mạng) — chỉ các API nghiệp vụ và gợi ý (pgvector + thuật toán).
Ứng viên tự đăng ký tài khoản ngẫu nhiên; gợi ý việc làm cần một CV đã phân tích -> đặt CV_ID của tài khoản có sẵn
qua biến môi trường LOAD_CANDIDATE_EMAIL / LOAD_CANDIDATE_PASSWORD / LOAD_CV_ID (bỏ trống thì bỏ qua tác vụ đó).
"""
import os
import random
import uuid

from locust import HttpUser, between, task

QUERIES = ["java", "kế toán", "marketing", "python", "nhân sự", "bán hàng", "data", "thiết kế", ""]


class Visitor(HttpUser):
    """Khách/ứng viên duyệt tin tuyển dụng (luồng phổ biến nhất)."""
    weight = 3
    wait_time = between(1, 3)

    def on_start(self):
        email = f"load_{uuid.uuid4().hex[:10]}@example.com"
        self.client.post("/api/auth/register", json={"email": email, "password": "Passw0rd!",
                                                      "full_name": "Load Test", "role": "candidate", "consent": True}, name="register")
        r = self.client.post("/api/auth/login", data={"username": email, "password": "Passw0rd!"}, name="login")
        self.headers = {"Authorization": f"Bearer {r.json().get('access_token', '')}"} if r.ok else {}

    @task(5)
    def search_jobs(self):
        q = random.choice(QUERIES)
        self.client.get("/api/jobs", params={"q": q, "page": random.randint(1, 3)}, name="/api/jobs?q")

    @task(2)
    def view_job(self):
        self.client.get(f"/api/jobs/{random.randint(1, 3000)}", name="/api/jobs/{id}")

    @task(1)
    def categories(self):
        self.client.get("/api/admin/categories", name="/api/admin/categories")

    @task(1)
    def my_cvs(self):
        self.client.get("/api/cvs", headers=self.headers, name="/api/cvs")


class Recommender(HttpUser):
    """Ứng viên có CV đã phân tích xin gợi ý việc làm (pgvector + xếp hạng lại)."""
    weight = 1
    wait_time = between(2, 5)

    def on_start(self):
        self.cv_id = os.environ.get("LOAD_CV_ID")
        self.headers = {}
        if self.cv_id:
            r = self.client.post("/api/auth/login", data={"username": os.environ["LOAD_CANDIDATE_EMAIL"],
                                                          "password": os.environ["LOAD_CANDIDATE_PASSWORD"]}, name="login")
            self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    @task
    def recommend(self):
        if self.cv_id:
            self.client.get("/api/match/jobs", params={"cv_id": self.cv_id, "k": 10}, headers=self.headers,
                            name="/api/match/jobs")
