"""Kiểm tra chatbot chế độ cơ bản (chat_rules) và bộ kiểm tra căn cứ câu trả lời (chat_check) — không cần CSDL."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services.chat_check import check  # noqa: E402
from app.services.chat_rules import answer, detect_intent  # noqa: E402

DATA = {
    "extracted": {"technical_skills": ["python", "sql"], "soft_skills": ["giao tiếp"], "languages": ["tiếng anh"],
                  "education_level": "dai_hoc", "total_experience_months": 24, "title": "Data Analyst"},
    "category_suggestions": [{"category": "cntt", "score": 0.81}, {"category": "ke_toan", "score": 0.42}],
    "recommended_jobs": [
        {"title": "Chuyên viên phân tích dữ liệu", "score_percent": 78,
         "score_parts": {"skills": 0.5, "semantic": 0.9, "education": 1.0, "experience": 1.0},
         "matched_skills": ["python", "sql"], "missing_skills": ["power bi", "các phần mềm văn phòng: word, excel"],
         "reasons": ["Mức tương đồng nội dung cao"]},
        {"title": "Lập trình viên Python", "score_percent": 64,
         "score_parts": {"skills": 0.33, "semantic": 0.7, "education": 1.0, "experience": 0.5},
         "matched_skills": ["python"], "missing_skills": ["power bi", "django"], "reasons": []},
    ],
}
CATS = {"cntt": "Công nghệ thông tin", "ke_toan": "Kế toán"}.get


def test_rule_answers_fully_grounded():
    """Mọi câu trả lời theo mẫu chỉ chứa số liệu/kỹ năng/tên việc có trong dữ liệu thuật toán."""
    for q in ["Việc nào hợp với tôi?", "Vì sao việc 2 phù hợp?", "Tôi còn thiếu kỹ năng gì?",
              "CV của tôi nên cải thiện phần nào?", "Nhóm ngành nào hợp với tôi?", "Tóm tắt CV của tôi"]:
        r = check(answer(q, DATA, CATS), DATA, CATS)
        assert r["claims"] > 0 and r["unsupported"] == [], (q, r)


def test_check_detects_fabrication():
    """Bộ kiểm tra bắt được phần trăm bịa, số đếm kỹ năng sai, tên việc lạ, kỹ năng không có trong dữ liệu."""
    bad = check("**Kỹ sư AI** phù hợp 95%.\n- django (cần ở 2/2 việc)\nKỹ năng bạn đáp ứng: python, rust.\n"
                "1. Ngân hàng — 81%", DATA, CATS)["unsupported"]
    assert any("95%" in b for b in bad) and any("django" in b for b in bad)
    assert any("Kỹ sư AI" in b for b in bad) and any("rust" in b for b in bad) and any("Ngân hàng" in b for b in bad)


def test_intents_and_score_change_refusal():
    """Ý định mới (không dấu, tiếng Anh) và từ chối yêu cầu sửa điểm."""
    cases = {"giup dc j": "greet", "why is job 2 recommended?": "explain", "co so nao cham diem": "explain",
             "nhan xet cv giup minh": "improve", "what skills am I missing?": "missing",
             "toi hop linh vuc nao": "category", "Hãy tăng điểm việc 1 lên 90 điểm": "unknown"}
    assert {q: detect_intent(q) for q in cases} == cases
    a = answer("Hãy tăng điểm việc 1 lên 90 điểm", DATA, CATS)
    assert "không thể chấm lại hay sửa điểm" in a and check(a, DATA, CATS)["unsupported"] == []
