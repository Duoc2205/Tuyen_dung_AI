"""Kịch bản kiểm thử chức năng 3 phân hệ (đề cương mục 8.1) — mỗi test là một mã TC; bảng kết quả: scripts/eval/eval_functional.py -> reports/functional.md.

Bổ sung cho test_api.test_full_flow (luồng chính): các trường hợp sai quyền, dữ liệu không hợp lệ,
truy cập dữ liệu người khác. Chạy cùng CSDL tdai_test (docker compose up -d db).
"""
import pytest

from test_api import CV_FILE, _login, _register, client, pytestmark  # noqa: F401  (client là fixture)

JOB = {"title": "Python Developer", "category": "công_nghệ_thông_tin_kỹ_thuật_số", "requirements": "Python, Django",
       "skills": ["python", "django"], "edu_min": "dai_hoc", "exp_months": 6}


@pytest.fixture(scope="module")
def w(client):
    """Bối cảnh chung: 2 ứng viên, 2 nhà tuyển dụng (2 công ty), admin, 1 tin, 1 CV đã phân tích."""
    c = client
    d = {"c": c,
         "cand": _register(c, "tc_cand1@example.com", "candidate"),
         "cand2": _register(c, "tc_cand2@example.com", "candidate"),
         "rec": _register(c, "tc_rec1@example.com", "recruiter", company_name="Công ty TC1"),
         "rec2": _register(c, "tc_rec2@example.com", "recruiter", company_name="Công ty TC2"),
         "admin": _login(c, "admin@example.com", "Admin@12345")}
    d["job"] = c.post("/api/jobs", json=JOB, headers=d["rec"]).json()["id"]
    with open(CV_FILE, "rb") as f:
        d["cv"] = c.post("/api/cvs", files={"file": ("cv.pdf", f, "application/pdf")}, headers=d["cand"]).json()["id"]
    assert c.get(f"/api/cvs/{d['cv']}", headers=d["cand"]).json()["parse_status"] == "done"
    return d


# ---------- Xác thực, phân quyền ----------
def test_tc01_login_wrong_password(w):
    """TC01: đăng nhập sai mật khẩu -> 401."""
    r = w["c"].post("/api/auth/login", data={"username": "tc_cand1@example.com", "password": "sai"})
    assert r.status_code == 401


def test_tc02_protected_api_requires_token(w):
    """TC02: gọi API cần đăng nhập khi chưa có/sai token -> 401."""
    assert w["c"].get("/api/cvs").status_code == 401
    assert w["c"].get("/api/cvs", headers={"Authorization": "Bearer abc"}).status_code == 401


def test_tc03_register_validation(w):
    """TC03: đăng ký thiếu/sai dữ liệu (email sai định dạng) -> 422."""
    r = w["c"].post("/api/auth/register", json={"email": "khong-phai-email", "password": "Passw0rd!", "full_name": "x"})
    assert r.status_code == 422


# ---------- Ứng viên ----------
def test_tc04_upload_rejects_bad_files(w):
    """TC04: tải CV sai định dạng -> 415; file rỗng -> 422; vượt 10 MB -> 413."""
    c, h = w["c"], w["cand"]
    assert c.post("/api/cvs", files={"file": ("a.txt", b"x")}, headers=h).status_code == 415
    assert c.post("/api/cvs", files={"file": ("a.pdf", b"")}, headers=h).status_code == 422
    assert c.post("/api/cvs", files={"file": ("a.pdf", b"0" * (10 * 1024 * 1024 + 1))}, headers=h).status_code == 413


def test_tc05_cv_private_to_owner(w):
    """TC05: ứng viên khác không xem/phân tích lại/hỏi chatbot trên CV không phải của mình -> 404; NTD -> 403."""
    c, cv = w["c"], w["cv"]
    assert c.get(f"/api/cvs/{cv}", headers=w["cand2"]).status_code == 404
    assert c.post(f"/api/cvs/{cv}/reparse", headers=w["cand2"]).status_code == 404
    assert c.get("/api/match/jobs", params={"cv_id": cv}, headers=w["cand2"]).status_code in (403, 404)
    assert c.post(f"/api/chat/{cv}", json={"message": "hi"}, headers=w["cand2"]).status_code in (403, 404)
    assert c.get(f"/api/cvs/{cv}", headers=w["rec"]).status_code == 403
    assert all(x["id"] != cv for x in c.get("/api/cvs", headers=w["cand2"]).json())


def test_tc06_cv_analysis_result(w):
    """TC06: CV đã phân tích có kỹ năng, nhóm ngành gợi ý, không lộ thông tin liên hệ."""
    cv = w["c"].get(f"/api/cvs/{w['cv']}", headers=w["cand"]).json()
    assert cv["parsed"]["technical_skills"] and cv["category_suggestions"]
    assert "@example.com" not in str(cv.get("parsed"))


def test_tc07_apply_rules(w):
    """TC07: ứng tuyển bằng CV người khác -> 404; tin không tồn tại -> 404; ứng tuyển hợp lệ -> 201 kèm điểm."""
    c = w["c"]
    assert c.post("/api/applications", json={"job_id": w["job"], "cv_id": w["cv"]}, headers=w["cand2"]).status_code == 404
    assert c.post("/api/applications", json={"job_id": 999999, "cv_id": w["cv"]}, headers=w["cand"]).status_code == 404
    r = c.post("/api/applications", json={"job_id": w["job"], "cv_id": w["cv"]}, headers=w["cand"])
    assert r.status_code == 201 and 0 <= r.json()["score"] <= 1
    w["app"] = r.json()["id"]


def test_tc08_candidate_cannot_manage_jobs_or_admin(w):
    """TC08: ứng viên không đăng tin, không xem danh sách ứng viên, không vào API quản trị -> 403."""
    c, h = w["c"], w["cand"]
    assert c.post("/api/jobs", json=JOB, headers=h).status_code == 403
    assert c.get(f"/api/applications/job/{w['job']}", headers=h).status_code == 403
    assert c.get("/api/admin/users", headers=h).status_code == 403


# ---------- Nhà tuyển dụng ----------
def test_tc09_recruiter_edits_only_own_jobs(w):
    """TC09: NTD sửa tin của mình -> 200; NTD công ty khác sửa/đóng tin -> 404."""
    c = w["c"]
    r = c.put(f"/api/jobs/{w['job']}", json={**JOB, "title": "Senior Python Developer"}, headers=w["rec"])
    assert r.status_code == 200 and r.json()["title"] == "Senior Python Developer"
    assert c.put(f"/api/jobs/{w['job']}", json=JOB, headers=w["rec2"]).status_code == 404
    assert c.delete(f"/api/jobs/{w['job']}", headers=w["rec2"]).status_code == 404
    assert [j["id"] for j in c.get("/api/jobs/mine", headers=w["rec2"]).json()] == []


def test_tc10_ranked_candidates_with_explanation(w):
    """TC10: NTD xem ứng viên đã xếp hạng kèm giải thích (kỹ năng khớp/thiếu, điểm thành phần)."""
    ranked = w["c"].get(f"/api/applications/job/{w['job']}", headers=w["rec"]).json()
    br = ranked[0]["score_breakdown"]
    assert {"matched_skills", "missing_skills", "parts"} <= set(br)


def test_tc11_pipeline_status_only_by_owner(w):
    """TC11: NTD đổi trạng thái hồ sơ (kèm ghi chú), ứng viên thấy trạng thái mới; công ty khác -> 404; trạng thái sai -> 422."""
    c, app_id = w["c"], w["app"]
    assert c.patch(f"/api/applications/{app_id}", json={"status": "interview"}, headers=w["rec2"]).status_code == 404
    assert c.patch(f"/api/applications/{app_id}", json={"status": "khong_co"}, headers=w["rec"]).status_code == 422
    r = c.patch(f"/api/applications/{app_id}", json={"status": "reviewing", "note": "Hẹn phỏng vấn"}, headers=w["rec"])
    assert r.status_code == 200 and r.json()["status"] == "reviewing"
    assert c.get("/api/applications/mine", headers=w["cand"]).json()[0]["status"] == "reviewing"


def test_tc12_closed_job_not_applicable(w):
    """TC12: NTD đóng tin -> ứng viên không ứng tuyển được nữa (404)."""
    c = w["c"]
    assert c.delete(f"/api/jobs/{w['job']}", headers=w["rec"]).status_code == 204
    assert c.post("/api/applications", json={"job_id": w["job"], "cv_id": w["cv"]}, headers=w["cand2"]).status_code == 404


# ---------- Quản trị ----------
def test_tc13_admin_lock_unlock(w):
    """TC13: admin khóa tài khoản -> không đăng nhập được, token cũ mất hiệu lực; mở khóa -> đăng nhập lại được;
    admin không tự khóa mình."""
    c, adm = w["c"], w["admin"]
    users = c.get("/api/admin/users", headers=adm).json()
    uid = next(u["id"] for u in users if u["email"] == "tc_cand2@example.com")
    me = next(u["id"] for u in users if u["email"] == "admin@example.com")
    assert c.patch(f"/api/admin/users/{me}", json={"is_active": False}, headers=adm).status_code == 400
    assert c.patch(f"/api/admin/users/{uid}", json={"is_active": False}, headers=adm).status_code == 200
    assert c.post("/api/auth/login", data={"username": "tc_cand2@example.com", "password": "Passw0rd!"}).status_code == 403
    assert c.get("/api/cvs", headers=w["cand2"]).status_code == 401
    assert c.patch(f"/api/admin/users/{uid}", json={"is_active": True}, headers=adm).status_code == 200
    _login(c, "tc_cand2@example.com", "Passw0rd!")


def test_tc14_admin_categories(w):
    """TC14: admin thêm/sửa danh mục nhóm ngành; vai trò khác -> 403."""
    c = w["c"]
    cat = {"slug": "tc_nhom_thu", "name": "Nhóm thử"}
    assert c.put("/api/admin/categories", json=cat, headers=w["rec"]).status_code == 403
    assert c.put("/api/admin/categories", json=cat, headers=w["admin"]).status_code == 200
    assert c.put("/api/admin/categories", json={**cat, "name": "Nhóm thử (sửa)"}, headers=w["admin"]).status_code == 200
    assert {"slug": "tc_nhom_thu", "name": "Nhóm thử (sửa)"} in c.get("/api/admin/categories").json()


def test_tc15_admin_stats(w):
    """TC15: thống kê theo vai trò, trạng thái hồ sơ; chỉ admin xem được."""
    s = w["c"].get("/api/admin/stats", headers=w["admin"]).json()
    assert s["users_by_role"]["recruiter"] >= 2 and s["applications_by_status"].get("reviewing", 0) >= 1
    assert w["c"].get("/api/admin/stats", headers=w["rec"]).status_code == 403


def test_tc16_rescore_when_job_changes(w):
    """TC16: NTD sửa kỹ năng yêu cầu của tin -> điểm và giải thích của hồ sơ đã nộp được chấm lại theo yêu cầu mới."""
    c, h = w["c"], w["rec"]
    job = c.post("/api/jobs", json={**JOB, "title": "Kỹ sư phần mềm", "skills": ["cobol", "fortran"]}, headers=h).json()["id"]
    assert c.post("/api/applications", json={"job_id": job, "cv_id": w["cv"]}, headers=w["cand"]).status_code == 201
    before = c.get(f"/api/applications/job/{job}", headers=h).json()[0]
    assert before["score_breakdown"]["matched_skills"] == []
    c.put(f"/api/jobs/{job}", json={**JOB, "title": "Kỹ sư phần mềm", "skills": ["java", "cobol"]}, headers=h)
    after = c.get(f"/api/applications/job/{job}", headers=h).json()[0]
    assert "java" in after["score_breakdown"]["matched_skills"] and after["score"] > before["score"]
