"""Kịch bản kiểm thử chức năng 3 phân hệ (đề cương mục 8.1) — mỗi test là một mã TC; bảng kết quả: scripts/eval/eval_functional.py -> reports/functional.md.

Bổ sung cho test_api.test_full_flow (luồng chính): các trường hợp sai quyền, dữ liệu không hợp lệ,
truy cập dữ liệu người khác. Chạy cùng CSDL tdai_test (docker compose up -d db).
"""
import pytest

from test_api import CV_FILE, _login, _register, client, interview_body, pytestmark  # noqa: F401  (client là fixture)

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
    """TC03: đăng ký thiếu/sai dữ liệu (email sai định dạng, mật khẩu ngắn) -> 422 kèm thông báo tiếng Việt."""
    r = w["c"].post("/api/auth/register", json={"email": "khong-phai-email", "password": "Passw0rd!", "full_name": "x"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == "Email: không đúng định dạng email"     # thông báo tiếng Việt
    r = w["c"].post("/api/auth/register", json={"email": "a@example.com", "password": "ngan", "full_name": "x"})
    assert r.status_code == 422 and r.json()["detail"][0]["msg"] == "Mật khẩu: cần ít nhất 8 ký tự"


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
    """TC11: NTD đổi trạng thái hồ sơ (kèm ghi chú), ứng viên thấy trạng thái mới nhưng không thấy ghi chú nội bộ của NTD;
    công ty khác -> 404; trạng thái sai -> 422."""
    c, app_id = w["c"], w["app"]
    assert c.patch(f"/api/applications/{app_id}", json={"status": "interview"}, headers=w["rec2"]).status_code == 404
    assert c.patch(f"/api/applications/{app_id}", json={"status": "khong_co"}, headers=w["rec"]).status_code == 422
    r = c.patch(f"/api/applications/{app_id}", json={"status": "reviewing", "note": "Hẹn phỏng vấn"}, headers=w["rec"])
    assert r.status_code == 200 and r.json()["status"] == "reviewing"
    mine = c.get("/api/applications/mine", headers=w["cand"]).json()[0]
    assert mine["status"] == "reviewing" and "note" not in mine                  # ghi chú NTD là nội bộ
    assert c.get(f"/api/applications/{app_id}/detail", headers=w["rec"]).json()["application"]["note"] == "Hẹn phỏng vấn"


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
    assert s["companies"] >= 1 and s["users_locked"] >= 0 and s["jobs_by_source"].get("user", 0) >= 1
    assert {"questions", "by_source"} <= set(s["chat"]) and 1 <= len(s["recent_users"]) <= 6
    assert s["top_companies"] and {"name", "jobs", "applications"} <= set(s["top_companies"][0])
    for g in s["skills_gap"]:  # cung - cầu kỹ năng: tỷ lệ CV có kỹ năng trong [0, 1]
        assert g["jobs"] >= 1 and (g["cv_share"] is None or 0 <= g["cv_share"] <= 1)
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


# ---------- Chức năng bổ sung: tìm việc nâng cao, hồ sơ ứng viên chi tiết, thông báo, hồ sơ cá nhân, quản trị ----------
def test_tc17_job_search_filters_and_detail(w):
    """TC17: lọc tin theo địa điểm/lương/kinh nghiệm, sắp xếp theo lương; chi tiết tin có tên công ty; tin tương tự;
    số liệu trang chủ; mức phù hợp CV với một tin."""
    c, h = w["c"], w["rec"]
    base = {**JOB, "title": "Data Engineer", "skills": ["python", "sql"]}
    a = c.post("/api/jobs", json={**base, "location": "Đà Nẵng", "salary_min": 20, "salary_max": 30, "exp_months": 24}, headers=h).json()
    b = c.post("/api/jobs", json={**base, "location": "Đà Nẵng", "salary_min": 10, "salary_max": 12, "exp_months": 0}, headers=h).json()
    ids = lambda **p: [j["id"] for j in c.get("/api/jobs", params={"location": "đà nẵng", **p}).json()["items"]]
    assert set(ids()) == {a["id"], b["id"]}
    assert ids(salary_min=15) == [a["id"]] and ids(exp_max=12) == [b["id"]] and ids(sort="salary")[0] == a["id"]
    assert c.get(f"/api/jobs/{a['id']}").json()["company_name"] == "Công ty TC1"
    assert all(j["id"] != a["id"] for j in c.get(f"/api/jobs/{a['id']}/similar").json())
    ov = c.get("/api/jobs/overview").json()
    assert ov["jobs_open"] >= 2 and ov["companies"] >= 2 and ov["by_category"]
    m = c.get(f"/api/match/job/{a['id']}", params={"cv_id": w["cv"]}, headers=w["cand"])
    assert m.status_code == 200 and "python" in m.json()["breakdown"]["matched_skills"] + m.json()["breakdown"]["missing_skills"]
    assert c.get(f"/api/match/job/{a['id']}", params={"cv_id": w["cv"]}, headers=w["cand2"]).status_code == 404


def test_tc18_applicant_detail_blind_until_interview(w):
    """TC18: NTD xem hồ sơ chi tiết (CV ẩn danh, thứ hạng); họ tên/email/SĐT chỉ hiện từ khi mời phỏng vấn; công ty khác -> 404;
    trang tổng quan NTD đếm đúng. SĐT do ứng viên tự thêm ở hồ sơ, sai định dạng -> 422."""
    c, h = w["c"], w["rec"]
    me = c.get("/api/auth/me", headers=w["cand"]).json()
    assert c.patch("/api/auth/me", json={"full_name": me["full_name"], "phone": "abc"}, headers=w["cand"]).status_code == 422
    assert c.patch("/api/auth/me", json={"full_name": me["full_name"], "phone": "0912 345 678"},
                   headers=w["cand"]).json()["phone"] == "0912 345 678"
    job = c.post("/api/jobs", json={**JOB, "title": "Backend Java"}, headers=h).json()["id"]
    app_id = c.post("/api/applications", json={"job_id": job, "cv_id": w["cv"]}, headers=w["cand"]).json()["id"]
    d = c.get(f"/api/applications/{app_id}/detail", headers=h).json()
    assert d["contact"] is None and d["rank"] == 1 and d["cv_text"] and "@example.com" not in d["cv_text"]
    assert d["application"]["job_title"] == "Backend Java"
    assert c.post(f"/api/applications/{app_id}/interviews", json=interview_body(), headers=h).status_code == 201
    contact = c.get(f"/api/applications/{app_id}/detail", headers=h).json()["contact"]
    assert contact["email"] == "tc_cand1@example.com" and contact["phone"] == "0912 345 678"
    assert "0912 345 678" in c.get(f"/api/applications/job/{job}/export", headers=h).text
    assert c.get(f"/api/applications/{app_id}/detail", headers=w["rec2"]).status_code == 404
    s = c.get("/api/applications/recruiter/summary", headers=h).json()
    row = next(r for r in s["per_job"] if r["job_id"] == job)
    assert row["applicants"] == 1 and row["by_status"]["interview"] == 1 and s["applicants"] >= 3
    # xu hướng 14 ngày (hồ sơ vừa nộp nằm ở ngày cuối), điểm trung bình, kỹ năng ứng viên hay thiếu
    assert len(s["daily"]) == 14 and s["daily"][-1]["count"] >= 1 and sum(x["count"] for x in s["daily"]) <= s["applicants"]
    assert 0 <= s["avg_score"] <= 1 and isinstance(s["top_missing_skills"], list) and s["company_name"]


def test_tc19_notifications_persisted(w):
    """TC19: thông báo được lưu (ứng viên nhận khi đổi trạng thái, NTD nhận khi có ứng viên mới); đánh dấu đã đọc."""
    c = w["c"]
    n = c.get("/api/notifications", headers=w["cand"]).json()
    assert n["unread"] >= 1 and any(x["type"] == "application_status" and x["data"].get("job_title") for x in n["items"])
    assert any(x["type"] == "new_application" for x in c.get("/api/notifications", headers=w["rec"]).json()["items"])
    other = c.get("/api/notifications", headers=w["rec"]).json()["items"][0]["id"]
    assert c.post(f"/api/notifications/{other}/read", headers=w["cand"]).status_code == 404
    assert c.post("/api/notifications/read-all", headers=w["cand"]).status_code == 204
    assert c.get("/api/notifications", headers=w["cand"]).json()["unread"] == 0


def test_tc20_profile_and_password(w):
    """TC20: sửa họ tên, thông tin công ty (NTD); đổi mật khẩu: sai mật khẩu cũ -> 400, đúng -> token mới cho phiên hiện tại,
    phiên cũ hết hiệu lực, đăng nhập bằng mật khẩu mới."""
    c = w["c"]
    r = c.patch("/api/auth/me", json={"full_name": "Nhà tuyển dụng TC", "company_name": "Công ty TC1",
                                       "company_description": "Công ty phần mềm"}, headers=w["rec"])
    assert r.status_code == 200 and r.json()["full_name"] == "Nhà tuyển dụng TC"
    assert c.get("/api/auth/company", headers=w["rec"]).json()["description"] == "Công ty phần mềm"
    pw = {"old_password": "sai-mat-khau", "new_password": "MatKhauMoi1!"}
    assert c.post("/api/auth/password", json=pw, headers=w["cand2"]).status_code == 400
    r = c.post("/api/auth/password", json={**pw, "old_password": "Passw0rd!"}, headers=w["cand2"])
    assert r.status_code == 200
    assert c.get("/api/auth/me", headers=w["cand2"]).status_code == 401                   # phiên cũ bị đăng xuất
    w["cand2"] = {"Authorization": f"Bearer {r.json()['access_token']}"}                   # phiên hiện tại dùng token mới
    assert c.get("/api/auth/me", headers=w["cand2"]).status_code == 200
    _login(c, "tc_cand2@example.com", "MatKhauMoi1!")


def test_tc21_admin_jobs_categories_timeline(w):
    """TC21: admin xem mọi tin (kể cả đã đóng), ẩn/mở lại tin; không xóa được nhóm ngành đang có tin; thống kê theo ngày."""
    c, adm = w["c"], w["admin"]
    closed = c.get("/api/admin/jobs", params={"state": "closed"}, headers=adm).json()
    assert any(j["id"] == w["job"] for j in closed["items"])
    assert c.patch(f"/api/admin/jobs/{w['job']}", json={"is_open": True}, headers=adm).json()["is_open"] is True
    assert c.get("/api/admin/jobs", headers=w["rec"]).status_code == 403
    assert c.delete("/api/admin/categories/công_nghệ_thông_tin_kỹ_thuật_số", headers=adm).status_code == 409
    assert c.delete("/api/admin/categories/tc_nhom_thu", headers=adm).status_code == 204
    s = c.get("/api/admin/stats", params={"days": 7}, headers=adm).json()
    assert len(s["timeline"]) == 7 and sum(d["applications"] for d in s["timeline"]) >= 3


def test_tc22_export_ranked_applicants_csv(w):
    """TC22: NTD xuất danh sách ứng viên đã xếp hạng ra CSV (UTF-8 BOM); vẫn ẩn danh trước vòng phỏng vấn; công ty khác -> 404."""
    import csv
    import io
    c, h = w["c"], w["rec"]
    job = c.post("/api/jobs", json={**JOB, "title": "Data Engineer"}, headers=h).json()["id"]
    app_id = c.post("/api/applications", json={"job_id": job, "cv_id": w["cv"]}, headers=w["cand"]).json()["id"]
    r = c.get(f"/api/applications/job/{job}/export", headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert r.content.startswith("﻿".encode()) and "attachment" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert len(rows) == 1 and rows[0]["Hạng"] == "1" and rows[0]["Ứng viên"] == f"Ứng viên ẩn danh #{app_id}"
    assert rows[0]["Email"] == "" and rows[0]["Điểm phù hợp (%)"].isdigit() and "@" not in r.content.decode("utf-8-sig")
    assert c.post(f"/api/applications/{app_id}/interviews", json=interview_body(), headers=h).status_code == 201
    rows = list(csv.DictReader(io.StringIO(c.get(f"/api/applications/job/{job}/export", headers=h).content.decode("utf-8-sig"))))
    assert rows[0]["Email"] == "tc_cand1@example.com" and rows[0]["Trạng thái"] == "Phỏng vấn"
    assert c.get(f"/api/applications/job/{job}/export", headers=w["rec2"]).status_code == 404
    assert c.get(f"/api/applications/job/{job}/export", headers=w["cand"]).status_code == 403


# ---------- Quyền của chủ thể dữ liệu (NĐ 13/2023) ----------
def test_tc23_consent_withdraw_delete_cv(w):
    """TC23: đăng ký phải đồng ý xử lý dữ liệu (thiếu -> 422); ứng viên rút hồ sơ (NTD nhận thông báo);
    không xóa được CV đang gắn hồ sơ (409), rút xong thì xóa được, file gốc bị xóa khỏi đĩa; người khác -> 404."""
    from pathlib import Path

    from app.db import SessionLocal
    from app.models import CV as CVModel
    c, h = w["c"], w["cand"]
    r = c.post("/api/auth/register", json={"email": "tc_noconsent@example.com", "password": "Passw0rd!", "full_name": "x"})
    assert r.status_code == 422
    with open(CV_FILE, "rb") as f:
        cv = c.post("/api/cvs", files={"file": ("cv2.pdf", f, "application/pdf")}, headers=h).json()["id"]
    job = c.post("/api/jobs", json={**JOB, "title": "QA Tester"}, headers=w["rec"]).json()["id"]
    app_id = c.post("/api/applications", json={"job_id": job, "cv_id": cv}, headers=h).json()["id"]
    assert c.delete(f"/api/cvs/{cv}", headers=h).status_code == 409
    assert c.delete(f"/api/applications/{app_id}", headers=w["cand2"]).status_code == 404
    assert c.delete(f"/api/applications/{app_id}", headers=h).status_code == 204
    assert c.get(f"/api/applications/job/{job}", headers=w["rec"]).json() == []
    notes = c.get("/api/notifications", headers=w["rec"]).json()["items"]
    assert any(n["type"] == "application_withdrawn" and n["data"]["job_title"] == "QA Tester" for n in notes)
    with SessionLocal() as db:
        path = Path(db.get(CVModel, cv).file_path)
    assert path.exists()
    assert c.delete(f"/api/cvs/{cv}", headers=w["cand2"]).status_code == 404
    assert c.delete(f"/api/cvs/{cv}", headers=h).status_code == 204
    assert not path.exists() and c.get(f"/api/cvs/{cv}", headers=h).status_code == 404


def test_tc24_export_and_delete_account(w):
    """TC24: tải về dữ liệu của tôi (JSON: tài khoản, thời điểm đồng ý, CV, hồ sơ, hội thoại);
    xóa tài khoản cần đúng mật khẩu, xóa sạch CV/hồ sơ; sau đó không đăng nhập được; NTD không tự xóa được."""
    from test_api import _register
    c = w["c"]
    h = _register(c, "tc_delete_me@example.com", "candidate")
    with open(CV_FILE, "rb") as f:
        cv = c.post("/api/cvs", files={"file": ("cv.pdf", f, "application/pdf")}, headers=h).json()["id"]
    c.post("/api/applications", json={"job_id": w["job"], "cv_id": cv}, headers=h)
    r = c.get("/api/auth/me/data", headers=h)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    d = r.json()
    assert d["account"]["email"] == "tc_delete_me@example.com" and d["account"]["consent_at"]
    assert len(d["cvs"]) == 1 and d["cvs"][0]["parsed"] and "tc_delete_me" not in (d["cvs"][0]["text_anonymized"] or "")
    assert c.request("DELETE", "/api/auth/me", json={"password": "sai"}, headers=h).status_code == 400
    assert c.request("DELETE", "/api/auth/me", json={"password": "Passw0rd!"}, headers=w["rec2"]).status_code == 400
    assert c.request("DELETE", "/api/auth/me", json={"password": "Passw0rd!"}, headers=h).status_code == 204
    assert c.post("/api/auth/login", data={"username": "tc_delete_me@example.com", "password": "Passw0rd!"}).status_code == 401
    assert c.get("/api/auth/me", headers=h).status_code == 401


def test_tc25_saved_jobs(w):
    """TC25: ứng viên lưu/bỏ lưu tin (lưu lặp không nhân bản), xem danh sách đã lưu; NTD/khách không dùng được;
    tin đã lưu có trong dữ liệu tải về và bị xóa theo tài khoản."""
    from test_api import _register
    c = w["c"]
    h = _register(c, "tc_saved@example.com", "candidate")
    assert c.put(f"/api/jobs/{w['job']}/save", headers=h).status_code == 204
    assert c.put(f"/api/jobs/{w['job']}/save", headers=h).status_code == 204
    saved = c.get("/api/jobs/saved", headers=h).json()
    assert [j["id"] for j in saved] == [w["job"]]
    assert c.put("/api/jobs/999999/save", headers=h).status_code == 404
    assert c.put(f"/api/jobs/{w['job']}/save", headers=w["rec2"]).status_code == 403
    assert c.get("/api/jobs/saved").status_code == 401
    assert c.get("/api/auth/me/data", headers=h).json()["saved_jobs"][0]["job_id"] == w["job"]
    assert c.delete(f"/api/jobs/{w['job']}/save", headers=h).status_code == 204
    assert c.get("/api/jobs/saved", headers=h).json() == []
    c.put(f"/api/jobs/{w['job']}/save", headers=h)
    assert c.request("DELETE", "/api/auth/me", json={"password": "Passw0rd!"}, headers=h).status_code == 204


def test_tc26_interview_schedule(w):
    """TC26: NTD hẹn lịch phỏng vấn -> hồ sơ sang "Phỏng vấn", ứng viên thấy giờ/địa điểm và nhận thông báo;
    dời lịch, hủy lịch; không hẹn giờ quá khứ, không hẹn cho hồ sơ đã từ chối, NTD công ty khác không hẹn được."""
    from datetime import datetime, timedelta, timezone
    from test_api import _register
    c = w["c"]
    h = _register(c, "tc_interview@example.com", "candidate")
    with open(CV_FILE, "rb") as f:
        cv = c.post("/api/cvs", files={"file": ("cv.pdf", f, "application/pdf")}, headers=h).json()["id"]
    app = c.post("/api/applications", json={"job_id": w["job"], "cv_id": cv}, headers=h).json()["id"]
    at = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
    body = {"at": at.isoformat(), "location": "Phòng họp tầng 3", "force": True}
    assert c.put(f"/api/applications/{app}/interview", json=body, headers=w["rec2"]).status_code == 404
    past = {"at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(), "location": "x"}
    assert c.put(f"/api/applications/{app}/interview", json=past, headers=w["rec"]).status_code == 422
    r = c.put(f"/api/applications/{app}/interview", json=body, headers=w["rec"])
    assert r.status_code == 200 and r.json()["status"] == "interview"
    mine = next(a for a in c.get("/api/applications/mine", headers=h).json() if a["id"] == app)
    assert datetime.fromisoformat(mine["interview_at"]) == at and mine["interview_location"] == "Phòng họp tầng 3"
    notes = c.get("/api/notifications", headers=h).json()["items"]
    assert any(n["type"] == "interview_scheduled" and n["data"]["location"] == "Phòng họp tầng 3" for n in notes)
    up = c.get("/api/applications/recruiter/summary", headers=w["rec"]).json()["upcoming_interviews"]
    assert app in [a["id"] for a in up]
    body["location"] = "https://meet.example.com/abc"
    c.put(f"/api/applications/{app}/interview", json=body, headers=w["rec"])
    assert any(n["type"] == "interview_scheduled" and n["data"]["rescheduled"]
               for n in c.get("/api/notifications", headers=h).json()["items"])
    r = c.delete(f"/api/applications/{app}/interview", headers=w["rec"])
    assert r.status_code == 200 and r.json()["interview_at"] is None and r.json()["status"] == "interview"
    assert c.delete(f"/api/applications/{app}/interview", headers=w["rec"]).status_code == 404
    c.patch(f"/api/applications/{app}", json={"status": "rejected"}, headers=w["rec"])
    assert c.put(f"/api/applications/{app}/interview", json=body, headers=w["rec"]).status_code == 409


def test_tc27_job_alerts(w, monkeypatch):
    """TC27: NTD đăng tin mới -> ứng viên có CV phù hợp (thuật toán chấm) nhận thông báo "job_match" kèm điểm;
    ứng viên tắt báo việc trong hồ sơ thì không nhận; NTD không nhận."""
    from app.config import settings
    from test_api import _register
    monkeypatch.setattr(settings, "job_alert_min_score", 0.0)  # kiểm tra luồng báo, không phụ thuộc mức điểm
    c = w["c"]
    h = _register(c, "tc_noalert@example.com", "candidate")
    with open(CV_FILE, "rb") as f:
        c.post("/api/cvs", files={"file": ("cv.pdf", f, "application/pdf")}, headers=h)
    r = c.patch("/api/auth/me", json={"full_name": "Không nhận báo", "job_alerts": False}, headers=h)
    assert r.status_code == 200 and r.json()["job_alerts"] is False
    job = c.post("/api/jobs", json={**JOB, "title": "Tin mới cho TC27"}, headers=w["rec"]).json()["id"]

    def alerts(hd):
        return [n for n in c.get("/api/notifications", headers=hd).json()["items"]
                if n["type"] == "job_match" and n["data"]["job_id"] == job]
    got = alerts(w["cand"])
    assert len(got) == 1 and 0 <= got[0]["data"]["score"] <= 1 and got[0]["data"]["job_title"] == "Tin mới cho TC27"
    assert alerts(h) == [] and alerts(w["rec"]) == []
    assert c.get("/api/auth/me", headers=w["cand"]).json()["job_alerts"] is True


def test_tc28_chatbot_basic_mode(w, monkeypatch):
    """TC28: chưa có khóa Claude API -> chatbot chế độ cơ bản (source = rule) trả lời theo mẫu từ kết quả thuật toán
    (việc phù hợp, việc theo hình thức hoặc trang ngoài, giải thích điểm, kỹ năng thiếu, nhóm ngành, thông tin CV); có khóa nhưng LLM lỗi -> cũng về chế độ cơ bản."""
    from app.config import settings
    from app.services import llm
    c, h, cv = w["c"], w["cand"], w["cv"]
    monkeypatch.setattr(settings, "anthropic_api_key", None)

    def ask(q):
        r = c.post(f"/api/chat/{cv}", json={"message": q}, headers=h)
        assert r.status_code == 200 and r.json()["source"] == "rule"
        return r.json()["content"]
    jobs = c.get(f"/api/match/jobs?cv_id={cv}&k=5", headers=h).json()
    assert jobs, "cần có việc gợi ý để kiểm tra"
    top = jobs[0]["job"]["title"]
    assert top in ask("Việc làm nào phù hợp với tôi nhất?")
    a = ask("Vì sao việc đầu tiên được gợi ý?")
    assert top in a and "%" in a and "Kỹ năng" in a
    assert "thiếu" in ask("Tôi còn thiếu kỹ năng gì?").lower() or "đủ" in ask("Tôi còn thiếu kỹ năng gì?")
    assert "Nhóm ngành" in ask("Nhóm ngành nào hợp với tôi?") or "chưa tính" in ask("Nhóm ngành nào hợp với tôi?")
    assert "Kỹ năng chuyên môn" in ask("Tóm tắt thông tin CV của tôi")
    assert "chế độ cơ bản" in ask("Thời tiết hôm nay thế nào?")

    # việc lấy từ trang ngoài: dữ liệu cho chatbot kèm tên nguồn (đổi tạm trong phiên rồi hoàn tác)
    from app.db import SessionLocal
    from app.models import CV, Job
    from app.services.chat import context_data
    with SessionLocal() as db:
        row, j = db.get(CV, cv), db.get(Job, jobs[0]["job"]["id"])
        j.source, j.work_type, j.category = "jobicy", "freelance", (row.category_suggestions or [{"category": j.category}])[0]["category"]
        db.flush()
        src = {x["id"]: x["external_source"] for x in context_data(db, row)["recommended_jobs"]}
        free = context_data(db, row, where={"work_type": "freelance", "origin": "external"})
        types = {db.get(Job, x["id"]).work_type for x in free["recommended_jobs"]}
        db.rollback()
    assert src[jobs[0]["job"]["id"]] == "Jobicy" and all(v is None for k, v in src.items() if k != jobs[0]["job"]["id"])
    assert types == {"freelance"} and free["recommended_jobs"][0]["external_source"] and "freelance" in free["job_filter"]
    # hỏi việc freelance qua API: danh sách (hoặc báo chưa có) theo đúng điều kiện
    assert "việc freelance" in ask("Có việc freelance nào hợp với tôi không?")

    def broken(system, messages, max_tokens=4000):
        raise llm.LLMUnavailable("hết hạn mức")
    monkeypatch.setattr(settings, "anthropic_api_key", "test")
    monkeypatch.setattr(llm, "complete", broken)
    assert top in ask("Việc làm nào phù hợp nhất?")


def test_tc29_chat_intent_detection():
    """TC29: chatbot chế độ cơ bản nhận dạng đúng ý định câu hỏi tiếng Việt có/không dấu."""
    from app.services.chat_rules import detect_intent
    cases = {"Tôi còn thiếu kỹ năng gì?": "missing", "toi nen hoc them gi": "missing",
             "Vì sao việc 2 được 70 điểm?": "explain", "CV của tôi nên cải thiện phần nào?": "improve",
             "Nhóm ngành nào hợp với tôi nhất?": "category", "Có việc nào phù hợp không?": "jobs",
             "Kinh nghiệm của tôi được tính bao nhiêu?": "profile", "Xin chào": "greet", "abc xyz": "unknown"}
    assert {q: detect_intent(q) for q in cases} == cases


def test_tc30_security_login_lock_and_file_signature(w):
    """TC30: sai mật khẩu 5 lần -> email bị khóa tạm (429, kể cả khi nhập đúng), email khác không bị ảnh hưởng,
    đăng nhập đúng trước ngưỡng thì xóa bộ đếm; file đổi đuôi (nội dung không phải PDF/PNG) bị từ chối 415."""
    from test_api import _register
    c = w["c"]
    _register(c, "tc_lock@example.com", "candidate")
    _register(c, "tc_lock_other@example.com", "candidate")
    login = lambda e, p: c.post("/api/auth/login", data={"username": e, "password": p}).status_code  # noqa: E731
    for _ in range(4):
        assert login("tc_lock@example.com", "sai") == 401
    assert login("tc_lock@example.com", "Passw0rd!") == 200          # đúng trước ngưỡng -> xóa bộ đếm
    for _ in range(5):
        assert login("TC_LOCK@example.com", "sai") == 401             # không phân biệt hoa thường
    r = c.post("/api/auth/login", data={"username": "tc_lock@example.com", "password": "Passw0rd!"})
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    assert login("tc_lock_other@example.com", "Passw0rd!") == 200    # email khác vẫn đăng nhập được
    h = w["cand2"]
    assert c.post("/api/cvs", files={"file": ("cv.pdf", b"MZ\x90\x00 day la file exe", "application/pdf")}, headers=h).status_code == 415
    assert c.post("/api/cvs", files={"file": ("anh.png", b"<html><script>alert(1)</script>", "image/png")}, headers=h).status_code == 415


def test_tc31_home_overview_insights(w):
    """TC31: trang chủ có số nhóm ngành, lương theo nhóm, địa điểm và kỹ năng tuyển nhiều; tin mới làm mới số liệu."""
    c = w["c"]
    ov = c.get("/api/jobs/overview").json()
    assert ov["categories"] >= 1 and isinstance(ov["salary_by_category"], list)
    before = ov["jobs_open"]
    c.post("/api/jobs", json={**JOB, "title": "Kỹ sư dữ liệu TC31", "location": "Cần Thơ, Hà Nội", "skills": ["tc31skill"]},
           headers=w["rec"])
    ov = c.get("/api/jobs/overview").json()
    assert ov["jobs_open"] == before + 1
    assert all({"location", "count"} <= set(x) for x in ov["top_locations"])
    assert all({"skill", "count"} <= set(x) for x in ov["top_skills"])


def test_tc32_what_if_skills(w):
    """TC32: ứng viên thử thêm kỹ năng còn thiếu -> điểm được thuật toán tính lại trên bản sao CV (không sửa CV);
    xếp hạng kỹ năng nên bổ sung theo mức tăng điểm; không thử được trên CV người khác."""
    c, h, cv = w["c"], w["cand"], w["cv"]
    before = c.get(f"/api/cvs/{cv}", headers=h).json()["parsed"]["technical_skills"]
    jobs = c.get(f"/api/match/jobs?cv_id={cv}&k=5", headers=h).json()
    missing = next(s for j in jobs for s in j["breakdown"]["missing_skills"])
    r = c.post("/api/match/what-if", json={"cv_id": cv, "add_skills": [missing], "k": 5}, headers=h).json()
    assert r["added"] == [missing] and len(r["items"]) == len(jobs)
    hit = [x for x in r["items"] if missing in x["newly_matched"]]
    assert hit and all(x["parts_after"]["skills"] > x["parts_before"]["skills"] for x in hit)
    assert c.get(f"/api/cvs/{cv}", headers=h).json()["parsed"]["technical_skills"] == before  # CV không đổi
    g = c.get(f"/api/match/skill-gains?cv_id={cv}&k=5", headers=h).json()
    assert g and g == sorted(g, key=lambda x: -x["avg_gain"]) and missing in {x["skill"] for x in g}
    assert c.post("/api/match/what-if", json={"cv_id": cv, "add_skills": [before[0]]}, headers=h).status_code == 422
    assert c.post("/api/match/what-if", json={"cv_id": cv, "add_skills": ["x"]}, headers=w["cand2"]).status_code == 404


def test_tc33_job_draft_check(w):
    """TC33: NTD kiểm tra tin trước khi đăng -> cảnh báo câu chữ phân biệt (kèm trích dẫn), gợi ý kỹ năng/lương từ tin
    tương tự, số ứng viên phù hợp (chỉ con số); ứng viên không dùng được chức năng này."""
    c = w["c"]
    draft = {**JOB, "title": "Lập trình viên Java", "requirements": "Giới tính: Nam, tuổi từ 22-30. Java, Spring Boot", "skills": ["java"]}
    r = c.post("/api/jobs/check", json=draft, headers=w["rec"])
    assert r.status_code == 200
    d = r.json()
    assert {b["key"] for b in d["bias"]} >= {"gender", "age"} and d["ok"] is False
    assert any("Giới tính: Nam" in b["quote"] for b in d["bias"])
    assert any(t["field"] == "salary" for t in d["completeness"])
    assert d["similar"]["n"] > 0 and isinstance(d["matching_candidates"], int)
    assert all(s["skill"] != "java" for s in d["suggested_skills"])
    clean = c.post("/api/jobs/check", json={**draft, "requirements": "Java, Spring Boot, 1 năm kinh nghiệm"}, headers=w["rec"]).json()
    assert clean["bias"] == [] and clean["ok"] is True
    assert c.post("/api/jobs/check", json=draft, headers=w["cand"]).status_code == 403


def test_tc34_job_market(w):
    """TC34: trang thị trường việc làm (công khai): lương theo kinh nghiệm/nhóm ngành, kỹ năng, địa điểm; lọc theo nhóm ngành;
    tin mới làm mới số liệu."""
    c = w["c"]
    m = c.get("/api/jobs/market").json()
    assert m["jobs"] >= 1 and len(m["salary_by_experience"]) == 5 and sum(x["count"] for x in m["experience"]) == m["jobs"]
    cat = JOB["category"]
    before = c.get(f"/api/jobs/market?category={cat}").json()
    c.post("/api/jobs", json={**JOB, "title": "Kỹ sư TC34", "salary_min": 15, "salary_max": 25, "skills": ["tc34skill"]}, headers=w["rec"])
    after = c.get(f"/api/jobs/market?category={cat}").json()
    assert after["jobs"] == before["jobs"] + 1 and after["with_salary"] == before["with_salary"] + 1
    assert after["salary_by_category"] == [] and all(x["count"] <= after["jobs"] for x in after["top_skills"])


def _upload_cv(c, h):
    with open(CV_FILE, "rb") as f:
        return c.post("/api/cvs", files={"file": ("cv.pdf", f, "application/pdf")}, headers=h).json()["id"]


def test_tc35_offer_answer_and_bulk_status(w):
    """TC35: ứng viên nhận lời / từ chối lời mời nhận việc (NTD được báo); NTD chuyển trạng thái nhiều hồ sơ cùng lúc
    (chỉ hồ sơ của công ty mình)."""
    c = w["c"]
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC35"}, headers=w["rec"]).json()["id"]
    cv2 = _upload_cv(c, w["cand2"])
    a1 = c.post("/api/applications", json={"job_id": jid, "cv_id": w["cv"]}, headers=w["cand"]).json()["id"]
    a2 = c.post("/api/applications", json={"job_id": jid, "cv_id": cv2}, headers=w["cand2"]).json()["id"]
    assert c.post(f"/api/applications/{a1}/offer", json={"accept": True}, headers=w["cand"]).status_code == 409  # chưa có lời mời
    assert c.post("/api/applications/bulk-status", json={"ids": [a1, a2], "status": "offered"}, headers=w["rec"]).status_code == 422
    r = c.post("/api/applications/bulk-status", json={"ids": [a1, a2], "status": "reviewing"}, headers=w["rec"]).json()
    assert r == {"updated": 2, "found": 2, "skipped": 0}
    assert c.post("/api/applications/bulk-status", json={"ids": [a1], "status": "rejected"}, headers=w["rec2"]).json()["found"] == 0
    from datetime import date, timedelta
    offer = {"salary": 20, "start_date": (date.today() + timedelta(days=20)).isoformat(),
             "deadline": (date.today() + timedelta(days=5)).isoformat(), "message": "Chào mừng"}
    for a in (a1, a2):
        assert c.put(f"/api/applications/{a}/offer-letter", json=offer, headers=w["rec"]).json()["status"] == "offered"
    assert c.post(f"/api/applications/{a1}/offer", json={"accept": True}, headers=w["cand2"]).status_code == 404
    ok = c.post(f"/api/applications/{a1}/offer", json={"accept": True}, headers=w["cand"]).json()
    no = c.post(f"/api/applications/{a2}/offer", json={"accept": False}, headers=w["cand2"]).json()
    assert (ok["status"], ok["offer_response"]) == ("hired", "accepted") and (no["status"], no["offer_response"]) == ("rejected", "declined")
    kinds = [n["type"] for n in c.get("/api/notifications", headers=w["rec"]).json()["items"]]
    assert kinds.count("offer_response") >= 2


def test_tc36_automation(w):
    """TC36: tự động hóa — sàng lọc sơ bộ theo ngưỡng (chỉ chuyển "Đang xem xét", không tự loại), nhắc phỏng vấn trước 24 giờ
    (một lần), đóng tin quá hạn nộp và chặn nộp hồ sơ."""
    import asyncio
    from datetime import date, datetime, timedelta, timezone

    from app.db import SessionLocal
    from app.models import Job
    from app.services.automation import tick
    c = w["c"]
    # sàng lọc sơ bộ: ngưỡng 0.3 -> hồ sơ vừa nộp chuyển ngay "Đang xem xét"; ngưỡng 1.0 -> giữ "Đã nộp"
    j_lo = c.post("/api/jobs", json={**JOB, "title": "Tin TC36 thấp", "auto_review_min": 0.3}, headers=w["rec"]).json()["id"]
    j_hi = c.post("/api/jobs", json={**JOB, "title": "Tin TC36 cao", "auto_review_min": 1.0}, headers=w["rec"]).json()["id"]
    assert c.post("/api/applications", json={"job_id": j_lo, "cv_id": w["cv"]}, headers=w["cand"]).json()["status"] == "reviewing"
    assert c.post("/api/applications", json={"job_id": j_hi, "cv_id": w["cv"]}, headers=w["cand"]).json()["status"] == "submitted"
    assert c.post("/api/jobs", json={**JOB, "auto_review_min": 0.1}, headers=w["rec"]).status_code == 422  # ngưỡng quá thấp
    assert "auto_review_min" not in c.get(f"/api/jobs/{j_lo}").json()                   # ngưỡng là cấu hình nội bộ
    assert next(j for j in c.get("/api/jobs/mine", headers=w["rec"]).json() if j["id"] == j_lo)["auto_review_min"] == 0.3
    # nhắc lịch: phỏng vấn sau 3 giờ -> nhắc 1 lần cho cả ứng viên và NTD
    app_id = next(a["id"] for a in c.get("/api/applications/mine", headers=w["cand"]).json() if a["job_id"] == j_hi)
    at = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    assert c.put(f"/api/applications/{app_id}/interview", json={"at": at, "location": "Phòng 1"}, headers=w["rec"]).status_code == 200
    ev = asyncio.run(tick())
    rem = [e for e in ev if e[1] == "interview_reminder" and e[2]["application_id"] == app_id]
    assert len(rem) == 2
    assert not [e for e in asyncio.run(tick()) if e[1] == "interview_reminder" and e[2]["application_id"] == app_id]
    # hết hạn nộp: tin tự đóng, NTD được báo; tin hết hạn không nhận hồ sơ
    yesterday = (date.today() - timedelta(days=2)).isoformat()
    j_old = c.post("/api/jobs", json={**JOB, "title": "Tin TC36 hết hạn"}, headers=w["rec"]).json()["id"]
    with SessionLocal() as db:  # tin đã quá hạn (API không cho đăng tin có hạn nộp đã qua)
        db.get(Job, j_old).deadline = date.fromisoformat(yesterday)
        db.commit()
    assert c.post("/api/applications", json={"job_id": j_old, "cv_id": w["cv"]}, headers=w["cand"]).status_code == 409
    ev = asyncio.run(tick())
    assert any(e[1] == "job_closed" and e[2]["job_id"] == j_old for e in ev)
    assert c.get(f"/api/jobs/{j_old}").json()["is_open"] is False


def _past(iid: int, hours: int = 2):
    """Dời một buổi phỏng vấn về quá khứ (giả lập đã diễn ra) — chỉ dùng trong test."""
    from datetime import datetime, timedelta, timezone

    from app.db import SessionLocal
    from app.models import Interview
    with SessionLocal() as db:
        iv = db.get(Interview, iid)
        iv.at = datetime.now(timezone.utc) - timedelta(hours=hours)
        db.commit()


def test_tc37_guided_pipeline(w):
    """TC37: quy trình có kiểm soát — không nhảy bước (Đã nộp -> Đã tuyển, đổi thẳng sang Phỏng vấn/Mời nhận việc bị chặn);
    từ chối kèm lý do nội bộ + thư cho ứng viên (ứng viên thấy thư, không thấy lý do), hủy vòng còn chờ; mở lại hồ sơ;
    nhật ký hồ sơ ghi đủ các bước."""
    c, h = w["c"], w["rec"]
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC37"}, headers=h).json()["id"]
    aid = c.post("/api/applications", json={"job_id": jid, "cv_id": w["cv"]}, headers=w["cand"]).json()["id"]
    for bad in ("hired", "interview", "offered"):
        r = c.patch(f"/api/applications/{aid}", json={"status": bad}, headers=h)
        assert r.status_code == 409 and r.json()["detail"]
    assert c.patch(f"/api/applications/{aid}", json={"status": "reviewing"}, headers=h).json()["status"] == "reviewing"
    iv = c.post(f"/api/applications/{aid}/interviews", json=interview_body(days=5), headers=h).json()
    msg = "Cảm ơn bạn đã quan tâm, rất tiếc lần này chưa phù hợp."
    r = c.patch(f"/api/applications/{aid}", json={"status": "rejected", "reason": "skills", "message": msg}, headers=h).json()
    assert r["status"] == "rejected" and r["reject_reason"] == "skills" and r["interview_at"] is None
    tl = c.get(f"/api/applications/{aid}/timeline", headers=h).json()
    assert [iv_["status"] for iv_ in tl["interviews"] if iv_["id"] == iv["id"]] == ["cancelled"]
    assert [e["type"] for e in tl["events"]] == ["applied", "status", "status", "interview_scheduled", "rejected"]
    mine = c.get(f"/api/applications/{aid}/timeline", headers=w["cand"]).json()
    rej = next(e for e in mine["events"] if e["type"] == "rejected")
    assert rej["data"]["message"] == msg and "reason" not in rej["data"] and mine["interviews"] == []
    assert "reject_reason" not in c.get("/api/applications/mine", headers=w["cand"]).json()[0]
    assert c.get(f"/api/applications/{aid}/timeline", headers=w["cand2"]).status_code == 404
    assert c.get(f"/api/applications/{aid}/timeline", headers=w["rec2"]).status_code == 404
    assert c.patch(f"/api/applications/{aid}", json={"status": "reviewing"}, headers=h).json()["status"] == "reviewing"  # mở lại
    assert c.get(f"/api/applications/{aid}/timeline", headers=h).json()["events"][-1]["type"] == "reopened"


def test_tc38_interview_rounds(w):
    """TC38: phỏng vấn nhiều vòng — không hẹn vòng mới khi vòng trước chưa diễn ra; cảnh báo trùng lịch trong công ty
    (vẫn hẹn được khi xác nhận); ứng viên xác nhận / xin đổi lịch (phải nêu lý do), NTD được báo và thấy trong việc cần làm;
    đổi giờ thì xác nhận lại; tải lịch .ics; phiếu đánh giá chỉ sau khi diễn ra, ứng viên không thấy; lịch phỏng vấn công ty."""
    from datetime import datetime, timedelta, timezone
    c, h = w["c"], w["rec"]
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC38"}, headers=h).json()["id"]
    cv2 = _upload_cv(c, w["cand2"])
    a1 = c.post("/api/applications", json={"job_id": jid, "cv_id": w["cv"]}, headers=w["cand"]).json()["id"]
    a2 = c.post("/api/applications", json={"job_id": jid, "cv_id": cv2}, headers=w["cand2"]).json()["id"]
    at = (datetime.now(timezone.utc) + timedelta(days=9)).replace(minute=0, second=0, microsecond=0)
    body = {"at": at.isoformat(), "location": "https://meet.example.com/x", "mode": "online", "duration_min": 60,
            "interviewer": "Trưởng nhóm kỹ thuật", "message": "Chuẩn bị giới thiệu một dự án"}
    r1 = c.post(f"/api/applications/{a1}/interviews", json=body, headers=h)
    assert r1.status_code == 201 and r1.json()["round"] == 1
    iv1 = r1.json()["id"]
    assert c.post(f"/api/applications/{a1}/interviews", json=body, headers=h).status_code == 409  # vòng 1 chưa diễn ra
    clash = {**body, "at": (at + timedelta(minutes=30)).isoformat()}
    r = c.post(f"/api/applications/{a2}/interviews", json=clash, headers=h)
    assert r.status_code == 409 and "Trùng lịch" in r.json()["detail"]
    iv2 = c.post(f"/api/applications/{a2}/interviews", json={**clash, "force": True}, headers=h).json()["id"]
    # ứng viên phản hồi
    assert c.post(f"/api/interviews/{iv1}/respond", json={"response": "reschedule"}, headers=w["cand"]).status_code == 422
    assert c.post(f"/api/interviews/{iv1}/respond", json={"response": "confirmed"}, headers=w["cand2"]).status_code == 404
    r = c.post(f"/api/interviews/{iv1}/respond", json={"response": "reschedule", "note": "Xin chuyển sang chiều"}, headers=w["cand"])
    assert r.json()["candidate_response"] == "reschedule"
    assert any(n["type"] == "interview_response" for n in c.get("/api/notifications", headers=h).json()["items"])
    todo = c.get("/api/applications/recruiter/summary", headers=h).json()["todo"]
    assert any(t["kind"] == "reschedule" and t["application_id"] == a1 for t in todo)
    moved = c.patch(f"/api/interviews/{iv1}", json={**body, "at": (at + timedelta(hours=4)).isoformat()}, headers=h).json()
    assert moved["candidate_response"] is None and moved["round"] == 1
    assert c.post(f"/api/interviews/{iv1}/respond", json={"response": "confirmed"}, headers=w["cand"]).json()["candidate_response"] == "confirmed"
    mine = next(a for a in c.get("/api/applications/mine", headers=w["cand"]).json() if a["id"] == a1)
    assert (mine["interview_response"], mine["rounds"]) == ("confirmed", 1)            # việc cần làm phía ứng viên
    # tệp lịch
    r = c.get(f"/api/interviews/{iv1}/ics", headers=w["cand"])
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar") and "BEGIN:VEVENT" in r.text
    assert c.get(f"/api/interviews/{iv1}/ics", headers=w["rec2"]).status_code == 404
    # phiếu đánh giá
    card = {"ratings": {"expertise": 4, "problem_solving": 5, "communication": 3, "attitude": 4}, "recommendation": "yes",
            "comment": "Nắm vững Python"}
    assert c.put(f"/api/interviews/{iv1}/scorecard", json=card, headers=h).status_code == 409  # chưa diễn ra
    assert c.put(f"/api/interviews/{iv1}/scorecard", json={**card, "ratings": {"expertise": 6}}, headers=h).status_code == 422
    _past(iv1)
    assert any(t["kind"] == "need_scorecard" and t["application_id"] == a1
               for t in c.get("/api/applications/recruiter/summary", headers=h).json()["todo"])
    sc = c.put(f"/api/interviews/{iv1}/scorecard", json=card, headers=h).json()
    assert sc["status"] == "done" and sc["scorecard"]["avg"] == 4.0
    row = next(a for a in c.get(f"/api/applications/job/{jid}", headers=h).json() if a["id"] == a1)
    assert row["rating"] == 4.0 and row["rounds"] == 1
    assert "scorecard" not in c.get(f"/api/applications/{a1}/timeline", headers=w["cand"]).json()["interviews"][0]
    r2 = c.post(f"/api/applications/{a1}/interviews", json={**body, "at": (at + timedelta(days=3)).isoformat(), "force": True}, headers=h)
    assert r2.json()["round"] == 2  # vòng 2 sau khi vòng 1 xong
    cal = c.get("/api/interviews/calendar", headers=h).json()
    ids = {x["interview"]["id"] for x in cal}
    assert {iv1, iv2, r2.json()["id"]} <= ids and all(x["candidate"] for x in cal if x["application_id"] in (a1, a2))
    assert c.delete(f"/api/interviews/{iv2}", headers=h).json()["status"] == "cancelled"


def test_tc40_interviewer_steps(w):
    """TC40: các bước của người phỏng vấn trên một buổi — ghi chú nội bộ (ứng viên không thấy), nhắc ứng viên (tối đa 1 lần/giờ),
    chưa đến giờ thì không điểm danh / kết luận; sau giờ: đánh dấu đã phỏng vấn -> nhắc chấm phiếu -> phiếu -> nhắc kết luận ->
    kết luận Đạt (trạng thái hồ sơ giữ nguyên, NTD tự làm bước sau); vòng khác: ứng viên vắng mặt -> ứng viên được báo,
    không chấm phiếu được; kết luận / phiếu là nội bộ."""
    from datetime import datetime, timedelta, timezone
    c, h = w["c"], w["rec"]
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC40"}, headers=h).json()["id"]
    aid = c.post("/api/applications", json={"job_id": jid, "cv_id": w["cv"]}, headers=w["cand"]).json()["id"]
    at = (datetime.now(timezone.utc) + timedelta(days=11)).replace(minute=0, second=0, microsecond=0)
    body = {"at": at.isoformat(), "location": "Phòng 401", "mode": "onsite", "duration_min": 45, "force": True}
    iv = c.post(f"/api/applications/{aid}/interviews", json=body, headers=h).json()["id"]
    # chuẩn bị
    r = c.put(f"/api/interviews/{iv}/notes", json={"notes": "Hỏi kỹ về FastAPI, kiểm tra kinh nghiệm Docker"}, headers=h)
    assert r.status_code == 200 and r.json()["notes"].startswith("Hỏi kỹ")
    assert c.put(f"/api/interviews/{iv}/notes", json={"notes": "x"}, headers=w["rec2"]).status_code == 404
    assert c.post(f"/api/interviews/{iv}/remind", headers=h).status_code == 200
    assert c.post(f"/api/interviews/{iv}/remind", headers=h).status_code == 429          # vừa nhắc
    assert any(n["type"] == "interview_reminder" for n in c.get("/api/notifications", headers=w["cand"]).json()["items"])
    assert c.post(f"/api/interviews/{iv}/attendance", json={"attended": True}, headers=h).status_code == 409  # chưa đến giờ
    assert c.put(f"/api/interviews/{iv}/result", json={"result": "pass"}, headers=h).status_code == 409
    mine = c.get(f"/api/applications/{aid}/timeline", headers=w["cand"]).json()
    assert not ({"notes", "result", "scorecard"} & set(mine["interviews"][0]))                # ứng viên không thấy phần nội bộ
    resp = c.post(f"/api/interviews/{iv}/respond", json={"response": "confirmed"}, headers=w["cand"]).json()
    assert "notes" not in resp
    # sau giờ hẹn
    _past(iv)
    assert c.post(f"/api/interviews/{iv}/remind", headers=h).status_code == 409
    assert c.post(f"/api/interviews/{iv}/attendance", json={"attended": True}, headers=h).json()["status"] == "done"
    todo = c.get("/api/applications/recruiter/summary", headers=h).json()["todo"]
    assert any(t["kind"] == "need_scorecard" and t["interview_id"] == iv for t in todo)
    card = {"ratings": {"expertise": 4, "problem_solving": 4, "communication": 4, "attitude": 5}, "recommendation": "yes"}
    c.put(f"/api/interviews/{iv}/scorecard", json=card, headers=h)
    todo = c.get("/api/applications/recruiter/summary", headers=h).json()["todo"]
    assert any(t["kind"] == "need_result" and t["interview_id"] == iv for t in todo)
    assert c.put(f"/api/interviews/{iv}/result", json={"result": "pass"}, headers=h).json()["result"] == "pass"
    assert c.get(f"/api/applications/{aid}/detail", headers=h).json()["application"]["status"] == "interview"  # không tự chuyển
    assert not any(t.get("interview_id") == iv for t in c.get("/api/applications/recruiter/summary", headers=h).json()["todo"])
    ev = c.get(f"/api/applications/{aid}/timeline", headers=w["cand"]).json()["events"]
    assert "interview_result" not in {e["type"] for e in ev} and "interview_done" in {e["type"] for e in ev}
    # vòng 2: vắng mặt
    iv2 = c.post(f"/api/applications/{aid}/interviews", json={**body, "at": (at + timedelta(days=1)).isoformat()}, headers=h).json()["id"]
    _past(iv2)
    assert c.post(f"/api/interviews/{iv2}/attendance", json={"attended": False}, headers=h).json()["status"] == "no_show"
    assert c.put(f"/api/interviews/{iv2}/scorecard", json=card, headers=h).status_code == 409
    assert any(n["type"] == "interview_no_show" for n in c.get("/api/notifications", headers=w["cand"]).json()["items"])
    rounds = c.get(f"/api/applications/{aid}/timeline", headers=h).json()["interviews"]
    assert [x["status"] for x in rounds] == ["done", "no_show"] and rounds[0]["notes"]
    # hẹn lại vòng 3 sau khi vắng mặt được
    assert c.post(f"/api/applications/{aid}/interviews", json={**body, "at": (at + timedelta(days=2)).isoformat()}, headers=h).json()["round"] == 3


def test_tc39_offer_letter_and_expiry(w):
    """TC39: lời mời nhận việc có nội dung (lương, ngày bắt đầu, hạn trả lời) — hạn quá khứ bị chặn, không gửi khi còn vòng
    phỏng vấn chưa diễn ra; ứng viên thấy nội dung; quá hạn -> tự động báo cả hai bên (trạng thái giữ nguyên), ứng viên không
    nhận lời được nữa; NTD gia hạn -> ứng viên nhận lời -> Đã tuyển; NTD có thể xác nhận đã nhận việc thay ứng viên."""
    import asyncio
    from datetime import date, timedelta

    from app.db import SessionLocal
    from app.models import Application
    from app.services.automation import tick
    c, h = w["c"], w["rec"]
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC39"}, headers=h).json()["id"]
    aid = c.post("/api/applications", json={"job_id": jid, "cv_id": w["cv"]}, headers=w["cand"]).json()["id"]
    offer = {"salary": 25, "start_date": (date.today() + timedelta(days=30)).isoformat(),
             "deadline": (date.today() + timedelta(days=3)).isoformat(), "message": "Mời bạn gia nhập đội ngũ"}
    assert c.put(f"/api/applications/{aid}/offer-letter", json=offer, headers=h).status_code == 409  # còn "Đã nộp"
    iv = c.post(f"/api/applications/{aid}/interviews", json=interview_body(days=4), headers=h).json()["id"]
    assert c.put(f"/api/applications/{aid}/offer-letter", json=offer, headers=h).status_code == 409  # vòng chưa diễn ra
    _past(iv)
    bad = {**offer, "deadline": (date.today() - timedelta(days=1)).isoformat()}
    assert c.put(f"/api/applications/{aid}/offer-letter", json=bad, headers=h).status_code == 422
    r = c.put(f"/api/applications/{aid}/offer-letter", json=offer, headers=h).json()
    assert r["status"] == "offered" and r["offer_salary"] == 25
    mine = next(a for a in c.get("/api/applications/mine", headers=w["cand"]).json() if a["id"] == aid)
    assert mine["offer_deadline"] == offer["deadline"] and mine["offer_message"] == offer["message"]
    assert any(n["type"] == "offer_sent" for n in c.get("/api/notifications", headers=w["cand"]).json()["items"])
    with SessionLocal() as db:  # giả lập quá hạn trả lời
        db.get(Application, aid).offer_deadline = date.today() - timedelta(days=1)
        db.commit()
    ev = [e for e in asyncio.run(tick()) if e[1] == "offer_expired" and e[2]["application_id"] == aid]
    assert len(ev) == 2 and not [e for e in asyncio.run(tick()) if e[1] == "offer_expired" and e[2]["application_id"] == aid]
    assert c.post(f"/api/applications/{aid}/offer", json={"accept": True}, headers=w["cand"]).status_code == 409
    assert any(t["kind"] == "offer_expired" for t in c.get("/api/applications/recruiter/summary", headers=h).json()["todo"])
    c.put(f"/api/applications/{aid}/offer-letter", json=offer, headers=h)  # gia hạn
    assert c.post(f"/api/applications/{aid}/offer", json={"accept": True}, headers=w["cand"]).json()["status"] == "hired"
    types = [e["type"] for e in c.get(f"/api/applications/{aid}/timeline", headers=w["cand"]).json()["events"]]
    assert {"offer_sent", "offer_expired", "offer_answered"} <= set(types)
    assert c.patch(f"/api/applications/{aid}", json={"status": "rejected"}, headers=h).status_code == 409  # đã tuyển: kết thúc
    # NTD xác nhận đã nhận việc (ứng viên trả lời qua điện thoại)
    a2 = c.post("/api/applications", json={"job_id": jid, "cv_id": _upload_cv(c, w["cand2"])}, headers=w["cand2"]).json()["id"]
    c.patch(f"/api/applications/{a2}", json={"status": "reviewing"}, headers=h)
    c.put(f"/api/applications/{a2}/offer-letter", json=offer, headers=h)
    r = c.patch(f"/api/applications/{a2}", json={"status": "hired"}, headers=h).json()
    assert r["status"] == "hired" and r["offer_response"] == "accepted"


def test_tc41_recruitment_report(w):
    """TC41: báo cáo tuyển dụng của NTD — phễu dựng lại từ nhật ký (hồ sơ bị từ chối vẫn tính bước đã tới), thời gian tới
    khi tuyển, phỏng vấn / thư mời / lý do từ chối, điểm thuật toán so với lựa chọn của NTD; chỉ dữ liệu công ty mình,
    chỉ đọc (không đổi hồ sơ). Quản trị thấy cùng số liệu cho toàn hệ thống."""
    from datetime import date, timedelta
    c = w["c"]
    rec = _register(c, "tc_rec41@example.com", "recruiter", company_name="Công ty TC41")
    cand3 = _register(c, "tc_cand41@example.com", "candidate")
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC41"}, headers=rec).json()["id"]
    ids = [c.post("/api/applications", json={"job_id": jid, "cv_id": cv}, headers=h).json()["id"]
           for h, cv in ((w["cand"], w["cv"]), (w["cand2"], _upload_cv(c, w["cand2"])), (cand3, _upload_cv(c, cand3)))]
    a1, a2, _ = ids
    for a in (a1, a2):
        c.patch(f"/api/applications/{a}", json={"status": "reviewing"}, headers=rec)
    iv = c.post(f"/api/applications/{a1}/interviews", json=interview_body(days=3), headers=rec).json()["id"]
    _past(iv)
    c.post(f"/api/interviews/{iv}/attendance", json={"attended": True}, headers=rec)
    c.put(f"/api/interviews/{iv}/scorecard", json={"ratings": {"expertise": 4, "problem_solving": 5, "communication": 4, "attitude": 5},
                                                   "recommendation": "strong_yes"}, headers=rec)
    c.put(f"/api/interviews/{iv}/result", json={"result": "pass"}, headers=rec)
    offer = {"salary": 25, "start_date": (date.today() + timedelta(days=20)).isoformat(),
             "deadline": (date.today() + timedelta(days=5)).isoformat()}
    assert c.put(f"/api/applications/{a1}/offer-letter", json=offer, headers=rec).status_code == 200
    assert c.post(f"/api/applications/{a1}/offer", json={"accept": True}, headers=w["cand"]).json()["status"] == "hired"
    c.patch(f"/api/applications/{a2}", json={"status": "rejected", "reason": "skills"}, headers=rec)

    r = c.get("/api/applications/recruiter/report", headers=rec)
    assert r.status_code == 200
    d = r.json()
    assert d["applications"] == 3
    assert [f["count"] for f in d["funnel"]] == [3, 2, 1, 1, 1]          # hồ sơ bị từ chối vẫn tính đã tới "Đang xem xét"
    assert d["funnel"][4]["rate"] == round(1 / 3, 4) and d["funnel"][1]["step_rate"] == round(2 / 3, 4)
    assert d["timing"]["to_hire"]["n"] == 1 and d["timing"]["first_response"]["n"] == 2
    i = d["interviews"]
    assert (i["total"], i["by_status"]["done"], i["pass"], i["pass_rate"], i["avg_rating"]) == (1, 1, 1, 1.0, 4.5)
    assert i["recommendations"]["strong_yes"] == 1
    assert (d["offers"]["sent"], d["offers"]["accepted"], d["offers"]["acceptance_rate"], d["offers"]["median_salary"]) == (1, 1, 1.0, 25.0)
    assert d["rejections"]["reasons"] == [{"reason": "skills", "count": 1}] and d["rejections"]["by_stage"]["reviewing"] == 1
    g = d["algorithm"]["groups"]
    assert (g["advanced"]["n"], g["screened_out"]["n"], g["pending"]["n"]) == (1, 1, 1)
    assert d["algorithm"]["advanced"] == 1 and d["algorithm"]["advanced_in_top_k"] == 1
    assert d["per_job"] == [{**d["per_job"][0], "job_id": jid, "applicants": 3, "interview": 1, "offered": 1, "hired": 1, "rejected": 1}]
    # lọc theo tin / thời gian; tin công ty khác -> 404; ứng viên không xem được
    assert c.get(f"/api/applications/recruiter/report?job_id={jid}&days=30", headers=rec).json()["applications"] == 3
    assert c.get(f"/api/applications/recruiter/report?job_id={jid}", headers=w["rec2"]).status_code == 404
    assert c.get("/api/applications/recruiter/report", headers=w["cand"]).status_code == 403
    # chỉ đọc: trạng thái hồ sơ không đổi
    assert c.get(f"/api/applications/{a2}/detail", headers=rec).json()["application"]["status"] == "rejected"
    p = c.get("/api/admin/stats", headers=w["admin"]).json()["pipeline"]
    assert p["applications"] >= 3 and p["funnel"][4]["count"] >= 1 and "per_job" not in p


def test_tc42_authorization_matrix(w, monkeypatch):
    """TC42: ma trận phân quyền — mọi API gắn với một tài nguyên cụ thể được gọi bằng tài khoản không sở hữu (ứng viên
    khác, NTD công ty khác, sai vai trò, khách) đều bị chặn (401/403/404) và dữ liệu không đổi; NTD không gắn công ty bị
    chặn ở mọi API NTD (không khớp nhầm tin VietJobs không có công ty); đổi mật khẩu -> token cũ bị từ chối ở cả API và
    Socket.IO; tài khoản bị khóa không kết nối Socket.IO được."""
    import asyncio
    from datetime import date, timedelta

    from app import realtime
    from app.db import SessionLocal
    from app.models import Job, User
    from app.security import hash_password
    c = w["c"]
    owner, rec = w["cand"], w["rec"]
    other = _register(c, "tc_cand42@example.com", "candidate")
    rec2 = w["rec2"]
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC42"}, headers=rec).json()["id"]
    cv = w["cv"]
    aid = c.post("/api/applications", json={"job_id": jid, "cv_id": cv}, headers=owner).json()["id"]
    iv = c.post(f"/api/applications/{aid}/interviews", json=interview_body(days=5), headers=rec).json()["id"]
    nid = c.get("/api/notifications", headers=owner).json()["items"][0]["id"]
    uid = next(u["id"] for u in c.get("/api/admin/users", headers=w["admin"]).json() if u["email"] == "tc_cand1@example.com")
    card = {"ratings": {"expertise": 4, "problem_solving": 4, "communication": 4, "attitude": 4}, "recommendation": "yes"}
    offer = {"salary": 20, "start_date": (date.today() + timedelta(days=20)).isoformat(),
             "deadline": (date.today() + timedelta(days=5)).isoformat()}
    cases = [  # (phương thức, đường dẫn, thân, danh sách người KHÔNG được phép; None = khách)
        ("GET", f"/api/cvs/{cv}", None, [other, rec, None]),
        ("POST", f"/api/cvs/{cv}/reparse", None, [other, rec]),
        ("DELETE", f"/api/cvs/{cv}", None, [other, rec, None]),
        ("GET", f"/api/chat/{cv}", None, [other, rec, None]),
        ("POST", f"/api/chat/{cv}", {"message": "Tôi hợp việc nào?"}, [other, rec]),
        ("DELETE", f"/api/chat/{cv}", None, [other, rec]),
        ("GET", f"/api/match/jobs?cv_id={cv}", None, [other, rec, None]),
        ("GET", f"/api/match/job/{jid}?cv_id={cv}", None, [other, rec]),
        ("POST", "/api/match/what-if", {"cv_id": cv, "add_skills": ["go"]}, [other, rec]),
        ("GET", f"/api/match/skill-gains?cv_id={cv}", None, [other, rec]),
        ("GET", f"/api/match/external/{cv}", None, [other, rec, None]),
        ("POST", f"/api/match/external/{cv}", None, [other, rec, None]),
        ("POST", "/api/applications", {"job_id": jid, "cv_id": cv}, [other, rec]),        # nộp bằng CV người khác
        ("DELETE", f"/api/applications/{aid}", None, [other, rec, None]),
        ("POST", f"/api/applications/{aid}/offer", {"accept": True}, [other, rec]),
        ("GET", f"/api/applications/{aid}/timeline", None, [other, rec2, None]),
        ("GET", f"/api/applications/{aid}/detail", None, [rec2, owner, None]),
        ("PATCH", f"/api/applications/{aid}", {"note": "chen ngang"}, [rec2, owner]),
        ("POST", f"/api/applications/{aid}/interviews", interview_body(days=9), [rec2, owner]),
        ("PUT", f"/api/applications/{aid}/offer-letter", offer, [rec2, owner]),
        ("GET", f"/api/applications/job/{jid}", None, [rec2, owner, None]),
        ("GET", f"/api/applications/job/{jid}/export", None, [rec2, owner]),
        ("GET", f"/api/applications/recruiter/report?job_id={jid}", None, [rec2, owner]),
        ("GET", f"/api/talent/job/{jid}", None, [rec2, owner, None]),
        ("POST", f"/api/talent/job/{jid}/invite", {"cv_id": cv}, [rec2, owner]),
        ("PUT", f"/api/jobs/{jid}", {**JOB, "title": "Sửa trộm"}, [rec2, owner]),
        ("DELETE", f"/api/jobs/{jid}", None, [rec2, owner, None]),
        ("PATCH", f"/api/interviews/{iv}", interview_body(days=6), [rec2, owner]),
        ("DELETE", f"/api/interviews/{iv}", None, [rec2, owner]),
        ("PUT", f"/api/interviews/{iv}/scorecard", card, [rec2, owner]),
        ("PUT", f"/api/interviews/{iv}/notes", {"notes": "x"}, [rec2, owner]),
        ("POST", f"/api/interviews/{iv}/remind", None, [rec2, owner]),
        ("POST", f"/api/interviews/{iv}/attendance", {"attended": True}, [rec2, owner]),
        ("PUT", f"/api/interviews/{iv}/result", {"result": "pass"}, [rec2, owner]),
        ("POST", f"/api/interviews/{iv}/respond", {"response": "confirmed"}, [other, rec]),
        ("GET", f"/api/interviews/{iv}/ics", None, [other, rec2, None]),
        ("POST", f"/api/notifications/{nid}/read", None, [other, rec]),
        ("GET", "/api/admin/stats", None, [owner, rec, None]),
        ("GET", "/api/admin/users", None, [owner, rec, None]),
        ("PATCH", f"/api/admin/users/{uid}", {"is_active": False}, [owner, rec]),
        ("POST", f"/api/admin/users/{uid}/password", None, [owner, rec, None]),
        ("DELETE", f"/api/admin/users/{uid}", None, [owner, rec, None]),
        ("PATCH", f"/api/admin/jobs/{jid}", {"is_open": False}, [owner, rec]),
        ("GET", "/api/admin/sources", None, [owner, rec, None]),
        ("POST", "/api/admin/sources/sync", None, [owner, rec, None]),
    ]
    tried = 0
    for m, path, body, denied in cases:
        for h in denied:
            r = c.request(m, path, json=body, headers=h or {})
            assert r.status_code in (401, 403, 404), (m, path, r.status_code, r.text[:200])
            tried += 1
    assert tried == sum(len(d) for *_, d in cases) >= 80
    # dữ liệu không bị thay đổi bởi các lần gọi trái phép
    d = c.get(f"/api/applications/{aid}/detail", headers=rec).json()
    assert d["application"]["status"] == "interview" and d["application"]["note"] is None and d["job"]["title"] == "Tin TC42"
    assert c.get(f"/api/applications/{aid}/timeline", headers=rec).json()["interviews"][0]["status"] == "scheduled"
    assert c.get(f"/api/cvs/{cv}", headers=owner).status_code == 200
    assert c.get("/api/auth/me", headers=owner).status_code == 200                        # tài khoản không bị khóa
    assert not next(n for n in c.get("/api/notifications", headers=owner).json()["items"] if n["id"] == nid)["read"]

    # NTD không gắn công ty + tin không có công ty (như tin VietJobs nhập về): không được thấy hồ sơ nào
    j_nc = c.post("/api/jobs", json={**JOB, "title": "Tin không công ty"}, headers=rec).json()["id"]
    a_nc = c.post("/api/applications", json={"job_id": j_nc, "cv_id": _upload_cv(c, other)}, headers=other).json()["id"]
    with SessionLocal() as db:
        db.get(Job, j_nc).company_id = None
        db.add(User(email="tc_rec_nc@example.com", password_hash=hash_password("Passw0rd!"), full_name="NTD không công ty",
                    role="recruiter", consent_at=date.today()))
        db.commit()
    nc = _login(c, "tc_rec_nc@example.com", "Passw0rd!")
    for path in (f"/api/applications/job/{j_nc}", f"/api/applications/{a_nc}/detail", "/api/applications/recruiter/summary",
                 "/api/applications/recruiter/report", "/api/interviews/calendar", "/api/jobs/mine", f"/api/talent/job/{j_nc}"):
        assert c.get(path, headers=nc).status_code == 403, path

    # đổi mật khẩu: token cũ bị từ chối ở API và Socket.IO; token mới dùng được; tài khoản khóa không kết nối được
    rooms = []

    async def fake_enter(sid, room, namespace=None):
        rooms.append(room)
    monkeypatch.setattr(realtime.sio, "enter_room", fake_enter)
    old = other["Authorization"].split()[1]
    assert asyncio.run(realtime.connect("s1", {}, {"token": old})) is None and rooms
    new = c.post("/api/auth/password", json={"old_password": "Passw0rd!", "new_password": "MatKhauMoi42!"}, headers=other).json()["access_token"]
    assert c.get("/api/auth/me", headers=other).status_code == 401
    assert asyncio.run(realtime.connect("s2", {}, {"token": old})) is False
    assert asyncio.run(realtime.connect("s3", {}, {"token": "khong-hop-le"})) is False
    assert asyncio.run(realtime.connect("s4", {}, None)) is False
    assert asyncio.run(realtime.connect("s5", {}, {"token": new})) is None
    oid = next(u["id"] for u in c.get("/api/admin/users", headers=w["admin"]).json() if u["email"] == "tc_cand42@example.com")
    c.patch(f"/api/admin/users/{oid}", json={"is_active": False}, headers=w["admin"])
    assert asyncio.run(realtime.connect("s6", {}, {"token": new})) is False


def test_tc43_talent_sourcing(w):
    """TC43: tìm ứng viên tiềm năng + lời mời ứng tuyển — chỉ ứng viên tự bật cho phép tìm thấy hồ sơ mới hiện (mặc định
    tắt), hồ sơ ẩn danh (không họ tên/email/văn bản CV), xếp theo điểm thuật toán, bỏ người đã nộp; NTD mời -> ứng viên
    nhận thông báo, thấy lời mời, tự quyết định (không quan tâm / nộp hồ sơ -> lời mời "đã ứng tuyển", NTD được báo);
    không mời trùng, không mời người chưa cho phép, NTD công ty khác không xem/mời được; báo cáo đếm lời mời."""
    c, rec = w["c"], w["rec"]
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC43"}, headers=rec).json()["id"]
    a, b, hidden = (_register(c, f"tc_seek{i}@example.com", "candidate") for i in (1, 2, 3))
    cva, cvb, cvh = (_upload_cv(c, h) for h in (a, b, hidden))
    assert c.get("/api/auth/me", headers=a).json()["discoverable"] is False          # mặc định không cho tìm thấy

    def pool():
        r = c.get(f"/api/talent/job/{jid}", headers=rec)
        assert r.status_code == 200, r.text
        return r.json()
    assert not {cva, cvb, cvh} & {x["cv_id"] for x in pool()["candidates"]}
    for h in (a, b):
        r = c.patch("/api/auth/me", json={"full_name": "Ứng viên mở hồ sơ", "discoverable": True}, headers=h)
        assert r.json()["discoverable"] is True
    p = pool()
    ids = [x["cv_id"] for x in p["candidates"]]
    assert cva in ids and cvb in ids and cvh not in ids and p["ready"] and p["pool"] >= 2 and p["invite_left"] == 50
    scores = [x["score"] for x in p["candidates"]]
    assert scores == sorted(scores, reverse=True)
    item = next(x for x in p["candidates"] if x["cv_id"] == cva)
    assert set(item) == {"cv_id", "score", "breakdown", "profile", "categories", "invite"} and item["invite"] is None
    assert {"matched_skills", "missing_skills", "parts"} <= set(item["breakdown"])
    assert "@" not in str(p["candidates"]) and "Ứng viên mở hồ sơ" not in str(p) and "text_anonymized" not in str(p)

    # mời: trùng / chưa cho phép / công ty khác / sai vai trò đều bị chặn
    inv = f"/api/talent/job/{jid}/invite"
    r = c.post(inv, json={"cv_id": cva, "message": "Mời bạn ứng tuyển"}, headers=rec)
    assert r.status_code == 201 and r.json()["status"] == "sent" and 0 <= r.json()["score"] <= 1
    assert c.post(inv, json={"cv_id": cva}, headers=rec).status_code == 409
    assert c.post(inv, json={"cv_id": cvh}, headers=rec).status_code == 404
    assert c.post(inv, json={"cv_id": cvb}, headers=w["rec2"]).status_code == 404
    assert c.get(f"/api/talent/job/{jid}", headers=w["rec2"]).status_code == 404
    assert c.get(f"/api/talent/job/{jid}", headers=a).status_code == 403
    note = [n for n in c.get("/api/notifications", headers=a).json()["items"] if n["type"] == "job_invite"]
    assert len(note) == 1 and note[0]["data"]["job_id"] == jid and note[0]["data"]["company"] == "Công ty TC1"
    mine = c.get("/api/talent/invitations/mine", headers=a).json()
    assert len(mine) == 1 and mine[0]["job_title"] == "Tin TC43" and mine[0]["message"] == "Mời bạn ứng tuyển" and mine[0]["job_open"]
    assert c.get("/api/talent/invitations/mine", headers=b).json() == []
    assert c.post(f"/api/talent/invitations/{mine[0]['id']}/decline", headers=b).status_code == 404   # lời mời người khác
    assert next(x for x in pool()["candidates"] if x["cv_id"] == cva)["invite"]["status"] == "sent"

    # ứng viên tự nộp hồ sơ -> lời mời "đã ứng tuyển", NTD được báo, hết hiện trong danh sách tiềm năng
    aid = c.post("/api/applications", json={"job_id": jid, "cv_id": cva}, headers=a).json()["id"]
    assert c.get("/api/talent/invitations/mine", headers=a).json()[0]["status"] == "applied"
    assert cva not in [x["cv_id"] for x in pool()["candidates"]]
    assert any(n["type"] == "new_application" and n["data"]["application_id"] == aid and n["data"].get("invited")
               for n in c.get("/api/notifications", headers=rec).json()["items"])
    ev = c.get(f"/api/applications/{aid}/timeline", headers=rec).json()["events"]
    assert any(e["type"] == "applied" and e["data"].get("invited") for e in ev)
    assert c.get("/api/applications/mine", headers=a).json()[0]["status"] == "submitted"   # quy trình thường, không tự chuyển bước

    # b: không quan tâm (chỉ trả lời một lần); tắt cho phép -> không còn hiện, lời mời cũ vẫn giữ
    ib = c.post(inv, json={"cv_id": cvb}, headers=rec).json()["id"]
    assert c.post(f"/api/talent/invitations/{ib}/decline", headers=b).json()["status"] == "declined"
    assert c.post(f"/api/talent/invitations/{ib}/decline", headers=b).status_code == 409
    c.patch("/api/auth/me", json={"full_name": "Ứng viên b", "discoverable": False}, headers=b)
    p = pool()
    assert cvb not in [x["cv_id"] for x in p["candidates"]] and {x["status"] for x in p["invited"]} == {"applied", "declined"}
    s = c.get(f"/api/applications/recruiter/report?job_id={jid}", headers=rec).json()["sourcing"]
    assert (s["sent"], s["applied"], s["declined"], s["pending"], s["apply_rate"]) == (2, 1, 1, 0, 0.5)
    assert c.get("/api/auth/me/data", headers=a).json()["invitations"][0]["status"] == "applied"

    # tin đã đóng -> không mời thêm được
    c.patch("/api/auth/me", json={"full_name": "Ứng viên ẩn", "discoverable": True}, headers=hidden)
    c.put(f"/api/jobs/{jid}", json={**JOB, "title": "Tin TC43", "is_open": False}, headers=rec)
    assert c.post(inv, json={"cv_id": cvh}, headers=rec).status_code == 409


def test_tc44_support_and_input_rules(w, monkeypatch):
    """TC44: quy trình hỗ trợ tài khoản và ràng buộc dữ liệu — quản trị cấp mật khẩu tạm (phiên cũ mất hiệu lực) và xóa
    tài khoản theo yêu cầu (ứng viên: xóa hẳn; NTD: ẩn danh, giữ tin của công ty); NTD mở lại tin đã đóng phải chọn hạn
    nộp mới; dữ liệu tin sai -> 422 (không phải 500); giới hạn số CV; không phân tích lại CV đang phân tích; CV kẹt
    "đang phân tích" sau khi khởi động lại được trả về trạng thái lỗi."""
    from datetime import date, timedelta

    from app import main
    from app.config import settings
    from app.db import SessionLocal
    from app.models import CV, Job, ParseStatus
    c, rec, admin = w["c"], w["rec"], w["admin"]
    users = lambda: {u["email"]: u for u in c.get("/api/admin/users", headers=admin).json()}  # noqa: E731

    # dữ liệu tin sai -> 422; thị trường với nhóm ngành lạ -> 404 (không thêm vào bộ nhớ đệm)
    past = (date.today() - timedelta(days=1)).isoformat()
    assert c.post("/api/jobs", json={**JOB, "category": "khong-co"}, headers=rec).status_code == 422
    assert c.post("/api/jobs", json={**JOB, "salary_min": 30, "salary_max": 10}, headers=rec).status_code == 422
    assert c.post("/api/jobs", json={**JOB, "deadline": past}, headers=rec).status_code == 422
    assert c.get("/api/jobs/market", params={"category": "chuoi-la-bat-ky"}).status_code == 404

    # NTD mở lại tin đã đóng (tự đóng do quá hạn): phải chọn hạn mới; quản trị cũng không mở lại được tin quá hạn
    jid = c.post("/api/jobs", json={**JOB, "title": "Tin TC44"}, headers=rec).json()["id"]
    with SessionLocal() as db:
        j = db.get(Job, jid)
        j.is_open, j.deadline = False, date.today() - timedelta(days=1)
        db.commit()
    assert c.put(f"/api/jobs/{jid}", json={**JOB, "title": "Tin TC44", "is_open": True, "deadline": past}, headers=rec).status_code == 422
    assert c.patch(f"/api/admin/jobs/{jid}", json={"is_open": True}, headers=admin).status_code == 422
    new = (date.today() + timedelta(days=10)).isoformat()
    r = c.put(f"/api/jobs/{jid}", json={**JOB, "title": "Tin TC44", "is_open": True, "deadline": new}, headers=rec)
    assert r.status_code == 200 and r.json()["is_open"] is True and c.get(f"/api/jobs/{jid}").json()["is_open"] is True

    # giới hạn số CV mỗi tài khoản; không phân tích lại khi đang phân tích; CV kẹt sau khởi động lại -> lỗi, phân tích lại được
    h = _register(c, "tc_cand44@example.com", "candidate")
    monkeypatch.setattr(settings, "max_cvs_per_user", 1)
    cv = _upload_cv(c, h)
    with open(CV_FILE, "rb") as f:
        r = c.post("/api/cvs", files={"file": ("cv.pdf", f, "application/pdf")}, headers=h)
    assert r.status_code == 409 and "tối đa 1 CV" in r.json()["detail"]
    with SessionLocal() as db:
        db.get(CV, cv).parse_status = ParseStatus.processing
        db.commit()
    assert c.post(f"/api/cvs/{cv}/reparse", headers=h).status_code == 409
    main.seed()                                                    # như lúc backend khởi động lại
    got = c.get(f"/api/cvs/{cv}", headers=h).json()
    assert got["parse_status"] == "failed" and "khởi động lại" in got["parse_error"]
    assert c.post(f"/api/cvs/{cv}/reparse", headers=h).status_code == 200
    assert c.get(f"/api/cvs/{cv}", headers=h).json()["parse_status"] == "done"

    # quên mật khẩu: quản trị cấp mật khẩu tạm -> token cũ hết hiệu lực, đăng nhập bằng mật khẩu tạm được
    uid = users()["tc_cand44@example.com"]["id"]
    me = c.get("/api/auth/me", headers=admin).json()["id"]
    assert c.post(f"/api/admin/users/{me}/password", headers=admin).status_code == 400   # không tự cấp cho chính mình
    temp = c.post(f"/api/admin/users/{uid}/password", headers=admin).json()["temp_password"]
    assert len(temp) >= 10 and c.get("/api/auth/me", headers=h).status_code == 401
    h = _login(c, "tc_cand44@example.com", temp)

    # xóa tài khoản theo yêu cầu: ứng viên -> xóa hẳn (cả CV); NTD -> ẩn danh, khóa, tin của công ty vẫn còn
    assert c.delete(f"/api/admin/users/{uid}", headers=admin).status_code == 204
    assert "tc_cand44@example.com" not in users() and c.get("/api/auth/me", headers=h).status_code == 401
    with SessionLocal() as db:
        assert db.get(CV, cv) is None
    rec44 = _register(c, "tc_rec44@example.com", "recruiter", company_name="Công ty TC44")
    j44 = c.post("/api/jobs", json={**JOB, "title": "Tin TC44 của NTD đã xóa"}, headers=rec44).json()["id"]
    rid = users()["tc_rec44@example.com"]["id"]
    assert c.delete(f"/api/admin/users/{rid}", headers=admin).status_code == 204
    gone = next(u for u in users().values() if u["id"] == rid)
    assert gone["full_name"] == "Tài khoản đã xóa" and not gone["is_active"] and "tc_rec44" not in gone["email"]
    assert c.get("/api/auth/me", headers=rec44).status_code == 401
    assert c.post("/api/auth/login", data={"username": "tc_rec44@example.com", "password": "Passw0rd!"}).status_code == 401
    assert c.get(f"/api/jobs/{j44}").status_code == 200
    assert c.delete(f"/api/admin/users/{me}", headers=admin).status_code == 400


def test_tc45_external_jobs(w):
    """TC45: việc làm từ nguồn ngoài (nguồn giả lập, không gọi mạng) — một lượt đồng bộ thêm tin kèm nguồn, link gốc, thù lao
    gốc, hình thức làm việc, nhóm ngành (ánh xạ danh mục gốc; không ánh xạ được thì kNN) và lĩnh vực con; bỏ tin không phải
    tiếng Anh/Việt; chạy lại không nhân đôi, nguồn giới hạn số lần gọi (Remotive) không bị gọi lại trong 6 giờ; tin vào bộ
    lọc hình thức/nguồn/lĩnh vực con, bộ đếm lĩnh vực, điểm phù hợp theo CV (thuật toán), chỉ gợi ý/báo cho CV cùng nhóm
    ngành (top-3), gợi ý theo CV lọc được nhóm ngành -> lĩnh vực con, hình thức, nguồn; không ứng tuyển trong hệ thống
    (409); không lẫn vào thống kê thị trường; từ khóa tự tìm chỉ gồm kỹ năng có ở >= 2 ứng viên; tin không còn ở nguồn
    quá 3 ngày -> đóng; mỗi ứng viên nhiều nhất một thông báo gộp; quản trị xem trạng thái, người khác bị chặn."""
    from datetime import datetime, timedelta, timezone

    from app.db import SessionLocal
    from app.models import CV
    from app.services import sources as src
    c, now = w["c"], datetime.now(timezone.utc)
    _upload_cv(c, _register(c, "tc_cand45@example.com", "candidate"))  # thêm một ứng viên cùng ngành: kỹ năng chung thành từ khóa
    ts = int(now.timestamp())
    fl = [{"id": 9001, "status": "active", "language": "en", "seo_url": "python/fake-9001", "title": "Java Spring developer for REST API",
           "description": "<p>We need a <b>Java</b> developer, Spring Boot, MySQL. 2+ years experience.</p><ul><li>Remote</li></ul>",
           "jobs": [{"name": "Java", "category": {"name": "Websites, IT & Software"}}, {"name": "Spring", "category": {"name": "Websites, IT & Software"}}],
           "budget": {"minimum": 250, "maximum": 750}, "currency": {"code": "USD"}, "type": "fixed", "time_submitted": ts, "bidperiod": 7},
          {"id": 9002, "status": "active", "language": "es", "seo_url": "x/fake-9002", "title": "Diseño de logo", "jobs": [],
           "budget": {}, "currency": {"code": "EUR"}, "type": "fixed", "time_submitted": ts, "bidperiod": 7},          # bị lọc
          {"id": 9003, "status": "active", "language": "en", "seo_url": "matlab/fake-9003", "title": "Matlab simulation of a robot arm",
           "description": "Simulink model", "jobs": [{"name": "Matlab", "category": {"name": "Engineering & Science"}}],
           "budget": {"minimum": 20, "maximum": 40}, "currency": {"code": "USD"}, "type": "hourly", "time_submitted": ts, "bidperiod": 5}]
    rm = [{"id": 7001, "url": "https://remotive.com/remote-jobs/fake-7001", "title": "Part-time Customer Support Agent",
           "company_name": "Công ty Giả Lập", "category": "Customer Service", "tags": ["zendesk", "english"], "job_type": "part_time",
           "publication_date": now.strftime("%Y-%m-%dT%H:%M:%S"), "candidate_required_location": "Worldwide",
           "salary": "$15 - $20 / hour", "description": "<p>Answer tickets &amp; chats</p>"}]
    calls = []
    fake = {"freelancer": (lambda cl, q: calls.append(("freelancer", q)) or fl, src.norm_freelancer),
            "remotive": (lambda cl, q: calls.append(("remotive", q)) or rm, src.norm_remotive)}
    events = src.sync("admin", fetchers=fake)
    first = list(calls)  # (nguồn, từ khóa) của lượt đầu: lượt chung (None) + mỗi từ khóa một lần gọi; Remotive chỉ lượt chung
    assert len({e[0] for e in events}) == len(events) and all(e[1] == "job_match" and e[2]["external"] for e in events)

    ext = c.get("/api/jobs", params={"origin": "external"}).json()
    assert ext["total"] == 3                                                     # tin tiếng Tây Ban Nha bị bỏ
    by = {j["title"]: j for j in ext["items"]}
    j1, j3, j7 = by["Java Spring developer for REST API"], by["Matlab simulation of a robot arm"], by["Part-time Customer Support Agent"]
    assert j1["source"] == "freelancer" and j1["external_url"] == "https://www.freelancer.com/projects/python/fake-9001"
    assert j1["pay_text"] == "250–750 USD / dự án" and j1["work_type"] == "freelance" and j1["exp_months"] == 24
    assert j1["category"] == "công_nghệ_thông_tin_kỹ_thuật_số" and j1["subcategory"] == "lap_trinh"
    assert j1["subcategory_name"] == "Lập trình phần mềm và web" and {"java", "spring"} <= {s.lower() for s in j1["skills"]}
    assert j3["category"] and j3["pay_text"] == "20–40 USD / giờ"                 # danh mục mơ hồ -> nhóm ngành do kNN gán
    assert j7["work_type"] == "part_time" and j7["company_name"] == "Công ty Giả Lập" and j7["subcategory"] == "cskh"
    assert j7["category"] == "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng" and j7["pay_text"] == "$15 - $20 / hour"
    assert "Answer tickets & chats" in j7["description"] and j7["location"] == "Từ xa"
    # bộ lọc + bộ đếm
    assert [j["id"] for j in c.get("/api/jobs", params={"origin": "external", "work_type": "part_time"}).json()["items"]] == [j7["id"]]
    sub = c.get("/api/jobs", params={"category": j1["category"], "subcategory": "lap_trinh", "origin": "external"}).json()
    assert [j["id"] for j in sub["items"]] == [j1["id"]]
    assert all(j["source"] not in src.EXTERNAL for j in c.get("/api/jobs", params={"origin": "internal", "size": 100}).json()["items"])
    # chuẩn hóa văn bản + kỹ năng tìm trong mô tả: không bắt từ tiếng Anh thường / cụm ngắn viết thường
    assert src._text("<ul><li>\n<p>Guide customers</p></li></ul>") == "• Guide customers"
    assert src.norm_freelancer({**fl[0], "title": ": https://example.netlify.app"}) is None       # tiêu đề là đường link
    found = src._skills_from_text("Platform Engineer", "Work with pre-sales teams on Google Drive. Python, Kubernetes, SQL.")
    assert not {"pre", "teams", "drive"} & set(found) and "kubernetes" in found
    # Himalayas: giây Unix, nút ứng tuyển giữ nguyên applicationLink (điều khoản nguồn), bỏ tin tình nguyện / không phải Anh-Việt
    hm = {"title": "Junior Accountant (Part-time)", "employmentType": "Part Time", "companyName": "Acme",
          "description": "<p>You will prepare the monthly reports and reconcile accounts with our finance team.</p>",
          "parentCategories": ["Finance"], "categories": ["Accountant"], "locationRestrictions": ["Vietnam", "Thailand"],
          "minSalary": 800, "maxSalary": 1200, "currency": "USD", "salaryPeriod": "monthly", "pubDate": ts,
          "expiryDate": ts + 86400 * 30, "guid": "https://himalayas.app/companies/acme/jobs/" + "x" * 80,
          "applicationLink": "https://himalayas.app/companies/acme/jobs/junior-accountant?utm_source=api"}
    h = src.norm_himalayas(hm)
    assert h["external_url"] == hm["applicationLink"] and len(h["source_id"]) <= 40 and h["work_type"] == "part_time"
    assert h["pay_text"] == "800–1.200 USD / tháng" and h["deadline"] == (now + timedelta(days=30)).date()
    assert src.CATEGORY_MAP[h["source_category"].lower()] == "tài_chính_kế_toán_ngân_hàng_bảo_hiểm" and "Việt Nam" in h["location"]
    assert src.norm_himalayas({**hm, "employmentType": "Volunteer"}) is None
    assert src.norm_himalayas({**hm, "title": "Comptable", "description": "<p>Vous préparez les rapports mensuels de la société.</p>"}) is None
    mixed = [j["source"] in src.EXTERNAL for j in c.get("/api/jobs", params={"size": 100}).json()["items"]]
    assert mixed == sorted(mixed) and not mixed[0]  # xem chung: tin trong hệ thống trước, tin ngoài (dù mới hơn) sau
    f = c.get("/api/jobs/facets", params={"origin": "external"}).json()
    it = next(x for x in f["categories"] if x["category"] == j1["category"])
    assert any(s["slug"] == "lap_trinh" and s["count"] == 1 for s in it["subs"]) and f["total"] == 3
    assert {s["source"]: s["count"] for s in f["sources"]} == {"freelancer": 2, "jobicy": 0, "remotive": 1, "himalayas": 0}
    assert next(t for t in f["work_types"] if t["slug"] == "freelance")["count"] == 2
    # gợi ý theo CV: cùng thuật toán chấm điểm; ứng tuyển trong hệ thống bị chặn
    m = c.get(f"/api/match/job/{j1['id']}", params={"cv_id": w["cv"]}, headers=w["cand"]).json()
    assert 0 <= m["score"] <= 1 and "matched_skills" in m["breakdown"]
    r = c.post("/api/applications", json={"job_id": j1["id"], "cv_id": w["cv"]}, headers=w["cand"])
    assert r.status_code == 409 and "trang gốc" in r.json()["detail"]
    # lọc cùng nhóm ngành: tin ngoài chỉ vào gợi ý / báo việc của CV có nhóm ngành của tin trong top-3; tự chọn nhóm ngành thì thấy
    from app.models import Job
    from app.services.recommend import nearest_cvs, recommend_jobs
    with SessionLocal() as db:
        cv, job = db.get(CV, w["cv"]), db.get(Job, j1["id"])
        recs = lambda **kw: {j.id for j, _ in recommend_jobs(db, cv, k=50, n=1000, **kw)}  # noqa: E731
        alerted = lambda: cv.owner_id in {o for o, _, _ in nearest_cvs(db, job, n=1000)}  # noqa: E731
        cv.category_suggestions = [{"category": j1["category"], "score": 1.0}]
        db.flush()
        assert j1["id"] in recs() and alerted()
        cv.category_suggestions = [{"category": j7["category"], "score": 1.0}]
        db.flush()
        assert j1["id"] not in recs() and not alerted() and j1["id"] in recs(category=j1["category"])
        assert w["job"] in recs()  # tin trong hệ thống không bị lọc
        db.rollback()
    # gợi ý theo CV lọc ngay trong truy vấn: nhóm ngành -> lĩnh vực con, hình thức, nguồn
    mj = lambda **p: c.get("/api/match/jobs", params={"cv_id": w["cv"], **p}, headers=w["cand"])  # noqa: E731
    assert [m["job"]["id"] for m in mj(category=j7["category"], work_type="part_time", origin="external").json()] == [j7["id"]]
    assert [m["job"]["id"] for m in mj(category=j1["category"], subcategory="lap_trinh", origin="external").json()] == [j1["id"]]
    assert all(m["job"]["source"] not in src.EXTERNAL for m in mj(origin="internal").json())
    assert mj(work_type="xyz").status_code == 422 and mj(origin="all").status_code == 422
    ov = c.get("/api/jobs/overview").json()
    assert ov["external_open"] == 3 and all(x["location"] != "Từ xa" for x in ov["top_locations"])
    # chạy lại: không nhân đôi; Remotive (tối đa 4 lần/ngày) không bị gọi lại trong 6 giờ
    src.sync("admin", fetchers=fake)
    assert c.get("/api/jobs", params={"origin": "external"}).json()["total"] == 3
    assert [x for x, q in calls if q is None] == ["freelancer", "remotive", "freelancer"] and ("remotive", None) in first
    assert all(q is None for x, q in calls if x == "remotive")
    # hướng 2: từ khóa tự tìm = kỹ năng / nhóm ngành có ở >= 2 ứng viên; kỹ năng chỉ một người có thì không gửi ra ngoài
    with SessionLocal() as db:
        cv = db.get(CV, w["cv"])
        cv.parsed = {**cv.parsed, "technical_skills": [*cv.parsed["technical_skills"], "cobol-rieng"]}
        db.commit()
        q, q6 = src.skill_queries(db, n=50), src.skill_queries(db, n=6)
    assert "cobol-rieng" not in q and "software" in q and [q for x, q in first if x == "freelancer" and q] == q6
    # 4 ngày sau: tin Remotive (không có hạn) không còn ở nguồn -> đóng; tin Freelancer còn hạn vẫn mở
    later = {"freelancer": fake["freelancer"], "remotive": (lambda cl, q: [], src.norm_remotive)}
    src.sync("admin", now=now + timedelta(days=4), fetchers=later)
    assert not c.get(f"/api/jobs/{j7['id']}").json()["is_open"] and c.get(f"/api/jobs/{j1['id']}").json()["is_open"]
    # quản trị
    st = c.get("/api/admin/sources", headers=w["admin"]).json()
    fr = next(s for s in st["sources"] if s["source"] == "freelancer")
    assert fr["open"] == 2 and fr["last"]["fetched"] == 2 and st["runs"][0]["error"] is None and not st["running"]



def test_tc46_external_search_for_cv(w, monkeypatch):
    """TC46: ứng viên tự tìm thêm việc cho một CV trên trang khác (nguồn giả lập, không gọi mạng) — xem trước đúng từ khóa sẽ
    gửi: từ khóa nhóm ngành gợi ý + tên kỹ năng có trong từ điển, tối đa 3 (kỹ năng tự ghi lạ, kỹ năng chung chung không gửi);
    mỗi nguồn tìm theo từ khóa gọi một lần cho mỗi từ khóa, không gọi Remotive; kết quả lưu kèm nguồn, chỉ hiện tin cùng nhóm
    ngành với CV, chấm bằng thuật toán, xếp giảm dần; nguồn lỗi không chặn nguồn khác, mọi nguồn lỗi thì không tính lượt; lịch sử không lưu từ khóa
    và không chặn lượt đồng bộ; hết lượt trong ngày -> 429; CV người khác -> 404; nhà tuyển dụng -> 403; CV không có kỹ năng -> 422."""
    from sqlalchemy import select

    from app.config import settings
    from app.db import SessionLocal
    from app.models import CV, SourceSync
    from app.services import sources as src
    c, cv_id, daily = w["c"], w["cv"], settings.external_cv_search_daily
    monkeypatch.setattr(src, "_cv_used", {})
    monkeypatch.setattr(src.time, "sleep", lambda s: None)
    with SessionLocal() as db:
        cv = db.get(CV, cv_id)
        keep = cv.parsed, cv.category_suggestions
        cv.parsed = {**cv.parsed, "technical_skills": ["cobol-rieng", "java", "excel", "spring", "mysql", "docker"]}
        cv.category_suggestions = [{"category": src.IT, "score": 0.9}]
        db.commit()
    url, n_ext = f"/api/match/external/{cv_id}", c.get("/api/jobs", params={"origin": "external"}).json()["total"]
    pv = c.get(url, headers=w["cand"]).json()
    assert pv["queries"] == ["software", "java", "spring"] and pv["remaining"] == daily
    assert pv["sources"] == ["Freelancer.com", "Jobicy", "Himalayas"]
    assert src.cv_queries({"technical_skills": ["java", "cobol-rieng", "mysql", "docker"]}, None) == ["java", "mysql", "docker"]
    ts = int(__import__("time").time())
    fl = [{"id": 9101, "status": "active", "language": "en", "seo_url": "java/fake-9101", "title": "Java Spring developer for REST API",
           "description": "Spring Boot, MySQL backend.", "budget": {"minimum": 300, "maximum": 600}, "currency": {"code": "USD"},
           "jobs": [{"name": "Java", "category": {"name": "Websites, IT & Software"}}, {"name": "MySQL", "category": {"name": "Websites, IT & Software"}}],
           "type": "fixed", "time_submitted": ts, "bidperiod": 7},
          {"id": 9102, "status": "active", "language": "en", "seo_url": "logo/fake-9102", "title": "Logo design for a bakery",
           "description": "Need a modern logo.", "budget": {"minimum": 30, "maximum": 80}, "currency": {"code": "USD"},
           "jobs": [{"name": "Logo Design", "category": {"name": "Design, Media & Architecture"}}],
           "type": "fixed", "time_submitted": ts, "bidperiod": 7}]
    calls = []

    def fake(name, out):
        def page(cl, q):
            calls.append((name, q))
            if out is None:
                raise RuntimeError("nguồn lỗi")
            return out
        return page
    norms = {"freelancer": src.norm_freelancer, "jobicy": src.norm_jobicy, "himalayas": src.norm_himalayas, "remotive": src.norm_remotive}
    use = lambda **o: [monkeypatch.setitem(src.FETCHERS, k, (fake(k, o.get(k, [])), norms[k])) for k in norms]  # noqa: E731
    # mọi nguồn lỗi -> không tính lượt
    use(freelancer=None, jobicy=None, himalayas=None)
    r = c.post(url, headers=w["cand"]).json()
    assert r["failed"] == ["Freelancer.com", "Jobicy", "Himalayas"] and r["jobs"] == [] and r["remaining"] == daily
    calls.clear()
    use(freelancer=fl, jobicy=None)
    r = c.post(url, headers=w["cand"])
    assert r.status_code == 200
    d = r.json()
    q = pv["queries"]
    assert sorted(calls) == sorted([("freelancer", x) for x in q] + [("himalayas", x) for x in q] + [("jobicy", q[0])])
    assert d["queries"] == q and d["failed"] == ["Jobicy"] and d["new"] == 2 and d["remaining"] == daily - 1
    scores = [m["score"] for m in d["jobs"]]
    assert scores == sorted(scores, reverse=True) and d["jobs"][0]["job"]["title"] == "Java Spring developer for REST API"
    assert all(m["job"]["source"] == "freelancer" and m["job"]["external_url"] and m["job"]["category"] == src.IT for m in d["jobs"])
    logo = c.get("/api/jobs", params={"q": "Logo design for a bakery"}).json()["items"][0]
    assert logo["category"] != src.IT and d["found"] == 1 and d["other_industry"] == 1  # tin ngành khác không hiện
    assert "java" in {s.lower() for s in d["jobs"][0]["breakdown"]["matched_skills"]}
    assert c.get("/api/jobs", params={"origin": "external"}).json()["total"] == n_ext + 2  # lưu chung với tin đồng bộ
    with SessionLocal() as db:
        runs = db.scalars(select(SourceSync).where(SourceSync.trigger == "cv")).all()
    assert len(runs) == 6 and all(x.queries == [] for x in runs)
    # lượt tìm theo CV (Himalayas vừa gọi thành công) không chặn lượt đồng bộ, dù Himalayas cần cách nhau 2 giờ
    calls.clear()
    src.sync("admin", fetchers={"himalayas": (fake("himalayas", []), src.norm_himalayas)})
    assert ("himalayas", None) in calls
    # hết lượt trong ngày -> 429 (không gọi nguồn); quyền
    for _ in range(daily - 1):
        assert c.post(url, headers=w["cand"]).status_code == 200
    calls.clear()
    r = c.post(url, headers=w["cand"])
    assert r.status_code == 429 and "lượt" in r.json()["detail"] and not calls
    assert c.get(url, headers=w["cand"]).json()["remaining"] == 0
    assert c.post(url, headers=w["cand2"]).status_code == 404 and c.get(url, headers=w["cand2"]).status_code == 404
    assert c.post(url, headers=w["rec"]).status_code == 403
    with SessionLocal() as db:
        cv = db.get(CV, cv_id)
        cv.parsed, cv.category_suggestions = {**cv.parsed, "technical_skills": ["cobol-rieng"]}, None
        db.commit()
    monkeypatch.setattr(src, "_cv_used", {})
    assert c.get(url, headers=w["cand"]).json()["queries"] == [] and c.post(url, headers=w["cand"]).status_code == 422
    with SessionLocal() as db:
        cv = db.get(CV, cv_id)
        cv.parsed, cv.category_suggestions = keep
        db.commit()
