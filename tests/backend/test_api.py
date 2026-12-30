"""Test tích hợp API trên PostgreSQL thật (CSDL riêng tdai_test).

Cần: docker compose up -d db + data/processed (hoặc dữ liệu hư cấu: tests/fixtures/make_fixtures.py).
Trên máy thiếu một trong hai thì bỏ qua; trên CI (biến CI) thì không bỏ qua — thiếu là lỗi, tránh "xanh" mà chưa kiểm gì.
"""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TEST_DB = "postgresql+psycopg://tdai:tdai_dev@localhost:5432/tdai_test"
os.environ["DATABASE_URL"] = TEST_DB
os.environ["UPLOAD_DIR"] = str(ROOT / "data" / "cache" / "test_uploads")
os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"] = "admin@example.com", "Admin@12345"
os.environ["ANTHROPIC_API_KEY"] = ""  # không bao giờ gọi API thật trong test
os.environ["AUTOMATION_INTERVAL"] = "0"  # test gọi trực tiếp automation.tick() để kiểm soát thời điểm
sys.path.insert(0, str(ROOT / "backend"))

sqlalchemy = pytest.importorskip("sqlalchemy")
from sqlalchemy import create_engine, text  # noqa: E402


def interview_body(days: int = 2, **kw) -> dict:
    """Lịch phỏng vấn hợp lệ trong tương lai (force: bỏ qua cảnh báo trùng lịch giữa các test)."""
    from datetime import datetime, timedelta, timezone
    at = (datetime.now(timezone.utc) + timedelta(days=days)).replace(microsecond=0)
    return {"at": at.isoformat(), "location": "Phòng họp tầng 3", "force": True, **kw}


def _ensure_db():
    try:
        eng = create_engine(TEST_DB.rsplit("/", 1)[0] + "/tdai", isolation_level="AUTOCOMMIT")
        with eng.connect() as c:
            c.execute(text("DROP DATABASE IF EXISTS tdai_test WITH (FORCE)"))
            c.execute(text("CREATE DATABASE tdai_test"))
        return True
    except Exception:
        return False


_DATA = (ROOT / "data" / "processed" / "vietjobs" / "jobs_clean.parquet").exists()
_CI = bool(os.environ.get("CI"))
_DB = (_DATA or _CI) and _ensure_db()
pytestmark = [] if _CI else [
    pytest.mark.skipif(not _DATA, reason="thiếu data/processed (tests/fixtures/make_fixtures.py)"),
    pytest.mark.skipif(not _DB, reason="PostgreSQL chưa chạy (docker compose up -d db)")]

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

CV_FILE = ROOT / "tests" / "fixtures" / "cv_java.pdf"  # Java Developer, người hư cấu


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _login(c, email, pw):
    r = c.post("/api/auth/login", data={"username": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _register(c, email, role, **kw):
    r = c.post("/api/auth/register", json={"email": email, "password": "Passw0rd!", "full_name": "Test " + role, "role": role, "consent": True, **kw})
    assert r.status_code == 201, r.text
    return _login(c, email, "Passw0rd!")


def test_full_flow(client):
    """Luồng chính qua API: NTD đăng tin -> ứng viên tải CV, phân tích, gợi ý việc làm + nhóm ngành, hỏi chatbot (ẩn danh), ứng tuyển -> NTD xem xếp hạng có giải thích, đổi trạng thái -> admin thống kê."""
    c = client
    cand = _register(c, "cand@example.com", "candidate")
    rec = _register(c, "rec@example.com", "recruiter", company_name="Công ty A")
    other = _register(c, "rec2@example.com", "recruiter", company_name="Công ty B")
    admin = _login(c, "admin@example.com", "Admin@12345")

    # không tự đăng ký admin; email trùng
    assert c.post("/api/auth/register", json={"email": "x@example.com", "password": "Passw0rd!", "full_name": "x", "role": "admin"}).status_code == 403
    assert c.post("/api/auth/register", json={"email": "cand@example.com", "password": "Passw0rd!", "full_name": "x", "consent": True}).status_code == 409

    # đăng tin: chỉ nhà tuyển dụng
    job = {"title": "Java Developer", "category": "công_nghệ_thông_tin_kỹ_thuật_số", "requirements": "Java, Spring Boot",
           "skills": ["java", "java spring boot", "docker"], "edu_min": "cao_dang", "exp_months": 12}
    assert c.post("/api/jobs", json=job, headers=cand).status_code == 403
    r = c.post("/api/jobs", json=job, headers=rec)
    assert r.status_code == 201
    job_id = r.json()["id"]
    assert c.get("/api/jobs", params={"q": "java"}).json()["total"] == 1

    # tải CV -> phân tích nền (TestClient chạy background task ngay sau response)
    assert c.post("/api/cvs", files={"file": ("a.exe", b"x")}, headers=cand).status_code == 415
    with open(CV_FILE, "rb") as f:
        r = c.post("/api/cvs", files={"file": ("cv.pdf", f, "application/pdf")}, headers=cand)
    assert r.status_code == 201
    cv = c.get(f"/api/cvs/{r.json()['id']}", headers=cand).json()
    assert cv["parse_status"] == "done", cv
    assert "java" in cv["parsed"]["technical_skills"]
    assert "ungvien00016@example.com" not in str(cv)  # không trả email gốc

    # gợi ý việc làm (pgvector + xếp hạng lại) và nhóm ngành (kNN trên tin đã biết)
    other_job = {**job, "title": "Kế toán tổng hợp", "category": "tài_chính_kế_toán_ngân_hàng_bảo_hiểm",
                 "requirements": "Kế toán, thuế, MISA", "skills": ["misa", "kế toán thuế"]}
    assert c.post("/api/jobs", json=other_job, headers=rec).status_code == 201
    c.post(f"/api/cvs/{cv['id']}/reparse", headers=cand)  # tính lại khi đã có tin có vector
    cv = c.get(f"/api/cvs/{cv['id']}", headers=cand).json()
    assert cv["category_suggestions"][0]["category"] == "công_nghệ_thông_tin_kỹ_thuật_số"
    rec_jobs = c.get("/api/match/jobs", params={"cv_id": cv["id"]}, headers=cand).json()
    assert rec_jobs[0]["job"]["id"] == job_id and rec_jobs[0]["breakdown"]["parts"]["semantic"] is not None
    assert c.get("/api/match/jobs", params={"cv_id": cv["id"]}, headers=rec).status_code == 403

    # chatbot: LLM được thay bằng hàm giả -> kiểm tra dữ liệu gửi đi (ẩn danh, điểm do thuật toán tính)
    from app.services import llm
    sent = {}

    def fake_complete(system, messages, max_tokens=4000):
        sent["system"], sent["messages"] = system, messages
        return "Bạn còn thiếu một số kỹ năng."
    from app.config import settings
    orig, llm.complete = llm.complete, fake_complete
    orig_key, settings.anthropic_api_key = settings.anthropic_api_key, "test"  # có khóa -> chế độ LLM
    try:
        r = c.post(f"/api/chat/{cv['id']}", json={"message": "Liên hệ tôi qua x@example.com, tôi nên học gì thêm?"}, headers=cand)
        assert r.status_code == 200 and r.json()["role"] == "assistant" and r.json()["source"] == "llm"
        ctx = sent["system"][1]["text"]
        assert "ungvien00016@example.com" not in ctx and "score_percent" in ctx and "Java Developer" in ctx
        assert "x@example.com" not in sent["messages"][-1]["content"]
        c.post(f"/api/chat/{cv['id']}", json={"message": "Còn gì nữa?"}, headers=cand)
        assert len(sent["messages"]) == 3  # có lịch sử lượt trước
    finally:
        llm.complete, settings.anthropic_api_key = orig, orig_key
    assert len(c.get(f"/api/chat/{cv['id']}", headers=cand).json()) == 4
    assert c.post(f"/api/chat/{cv['id']}", json={"message": "hi"}, headers=rec).status_code == 403
    assert c.delete(f"/api/chat/{cv['id']}", headers=cand).status_code == 204
    assert c.get(f"/api/chat/{cv['id']}", headers=cand).json() == []

    # ứng tuyển + xếp hạng có giải thích
    r = c.post("/api/applications", json={"job_id": job_id, "cv_id": cv["id"]}, headers=cand)
    assert r.status_code == 201, r.text
    assert c.post("/api/applications", json={"job_id": job_id, "cv_id": cv["id"]}, headers=cand).status_code == 409
    ranked = c.get(f"/api/applications/job/{job_id}", headers=rec).json()
    br = ranked[0]["score_breakdown"]
    assert "java" in br["matched_skills"] and "docker" in br["missing_skills"] and 0 < ranked[0]["score"] <= 1

    # công ty khác không xem được ứng viên; ứng viên nhận cập nhật trạng thái
    assert c.get(f"/api/applications/job/{job_id}", headers=other).status_code == 404
    app_id = ranked[0]["id"]
    assert c.patch(f"/api/applications/{app_id}", json={"status": "interview"}, headers=rec).status_code == 409  # phải hẹn lịch
    assert c.post(f"/api/applications/{app_id}/interviews", json=interview_body(), headers=rec).status_code == 201
    assert c.get("/api/applications/mine", headers=cand).json()[0]["status"] == "interview"

    # quản trị
    assert c.get("/api/admin/stats", headers=rec).status_code == 403
    s = c.get("/api/admin/stats", headers=admin).json()
    assert s["users_by_role"]["candidate"] == 1 and s["applications_by_status"]["interview"] == 1
    assert len(c.get("/api/admin/categories").json()) == 16


def test_pipeline_uses_llm_extraction_with_fallback(client):
    """Có khóa -> trích xuất LLM kèm trích dẫn; LLM lỗi -> quay về quy tắc."""
    from app.config import settings
    from app.services import cv_pipeline, llm
    text = "[NAME]\nDATA ANALYST\nKỹ năng: SQL, Power BI"

    def fake_json(system, user, schema):
        return {"title": {"value": "Data Analyst", "evidence": "DATA ANALYST"},
                "technical_skills": [{"value": "sql", "evidence": "Kỹ năng: SQL"}, {"value": "python", "evidence": "Python"}],
                "soft_skills": [], "languages": [], "education_level": {"value": None, "evidence": ""}, "experience": []}

    def broken(system, user, schema):
        raise llm.LLMUnavailable("hết hạn mức")
    orig = (settings.anthropic_api_key, llm.complete_json)
    settings.anthropic_api_key = "test"
    try:
        llm.complete_json = fake_json
        parsed, method = cv_pipeline.extract(text)
        assert method == "llm" and parsed["technical_skills"] == ["sql"] and parsed["dropped"][0]["value"] == "python"
        llm.complete_json = broken
        parsed, method = cv_pipeline.extract(text)
        assert method == "rule"
    finally:
        settings.anthropic_api_key, llm.complete_json = orig
