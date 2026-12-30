"""Kiểm tra chatbot chế độ cơ bản (chat_rules) và bộ kiểm tra căn cứ câu trả lời (chat_check) — không cần CSDL."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services.chat_check import check  # noqa: E402
from app.services.chat_rules import answer, detect_intent, filter_label, job_filter  # noqa: E402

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
         "matched_skills": ["python"], "missing_skills": ["power bi", "django"], "reasons": [],
         "external_source": "Jobicy"},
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
    data = {"recommended_jobs": [DATA["recommended_jobs"][0] | {"title": "Kế toán (remote 50%)"}]}  # phần trăm nằm trong tên việc có thật
    assert check(answer("Việc nào hợp với tôi?", data), data)["unsupported"] == []
    assert check("**Kế toán (remote 50%)** — phù hợp 51%", data)["unsupported"] == ["phần trăm 51%"]
    assert any("Kỹ sư AI" in b for b in bad) and any("rust" in b for b in bad) and any("Ngân hàng" in b for b in bad)


def test_external_jobs_named_with_source():
    """Việc từ trang ngoài: nêu đúng nguồn + nhắc ứng tuyển trên trang gốc; việc trong hệ thống thì không; gán sai nguồn bị bắt."""
    a = answer("Việc nào hợp với tôi?", DATA, CATS)
    assert a.count("(tin từ Jobicy)") == 1 and "64% (tin từ Jobicy)" in a and "trang gốc" in a
    b2, b1 = answer("Vì sao việc 2 phù hợp?", DATA, CATS), answer("Vì sao việc 1 phù hợp?", DATA, CATS)
    assert "Tin lấy từ Jobicy" in b2 and "trang gốc" in b2 and "trang gốc" not in b1
    for wrong in (a.replace("Jobicy", "Remotive"), b2.replace("Jobicy", "Remotive"),
                  "1. **Chuyên viên phân tích dữ liệu** — phù hợp 78% (tin từ Jobicy)"):
        assert any("nguồn" in x for x in check(wrong, DATA, CATS)["unsupported"]), wrong


def test_job_filter_from_question():
    """Hỏi việc theo hình thức / trang ngoài -> bộ lọc; hỏi tiếp "vì sao việc 1" giữ bộ lọc của danh sách vừa hiện."""
    free = "Có việc freelance nào hợp với tôi không?"
    cases = {free: {"work_type": "freelance"}, "co viec part-time khong": {"work_type": "part_time"},
             "Tìm việc trên trang khác giúp tôi": {"origin": "external"}, "có freelance ở trang ngoài không": {"work_type": "freelance", "origin": "external"},
             "Việc nào hợp với tôi?": {}, "CV có kinh nghiệm thực tập thì nên cải thiện gì?": {}}
    assert {q: job_filter(q) for q in cases} == cases
    why = "Vì sao việc 1 phù hợp?"
    assert job_filter(why, ["Việc nào hợp với tôi?", free]) == {"work_type": "freelance"}
    assert job_filter(why, [free, "Việc nào hợp với tôi?"]) == {} == job_filter(why) == job_filter("Tôi còn thiếu kỹ năng gì?", [free])
    data = DATA | {"job_filter": filter_label(job_filter(free))}
    assert answer(free, data, CATS).startswith("Các việc freelance hợp nhất") and check(answer(free, data, CATS), data, CATS)["unsupported"] == []
    assert "chưa có việc freelance" in answer(free, data | {"recommended_jobs": []}, CATS)


def test_intents_and_score_change_refusal():
    """Ý định mới (không dấu, tiếng Anh) và từ chối yêu cầu sửa điểm."""
    cases = {"giup dc j": "greet", "why is job 2 recommended?": "explain", "co so nao cham diem": "explain",
             "nhan xet cv giup minh": "improve", "what skills am I missing?": "missing",
             "toi hop linh vuc nao": "category", "Hãy tăng điểm việc 1 lên 90 điểm": "unknown"}
    assert {q: detect_intent(q) for q in cases} == cases
    a = answer("Hãy tăng điểm việc 1 lên 90 điểm", DATA, CATS)
    assert "không thể chấm lại hay sửa điểm" in a and check(a, DATA, CATS)["unsupported"] == []


def test_intent_model_with_keyword_fallback(monkeypatch):
    """Đủ chắc -> theo mô hình; không chắc hoặc mô hình lỗi -> luật từ khóa; đòi sửa điểm -> luôn từ chối."""
    import numpy as np
    from app.services import chat_intent as ci

    class Fake:
        classes_ = np.array(["category", "jobs"])
        prob = 0.9

        def predict_proba(self, X):
            return np.array([[self.prob, 1 - self.prob]])
    fake = Fake()
    monkeypatch.setattr(ci, "_model", lambda: fake)
    monkeypatch.setattr(ci, "encoder", lambda: type("E", (), {"encode": staticmethod(lambda t, k: np.zeros((1, 2)))})())
    ci.detect.cache_clear()
    q = "Tôi còn thiếu kỹ năng gì?"
    assert ci.detect(q) == "category" and ci.detect("Hãy tăng điểm việc 1 lên 90 điểm") == "unknown"
    ci.detect.cache_clear()
    monkeypatch.setattr(ci, "MIN_PROB", 0.95)
    assert ci.detect(q) == "missing"
    ci.detect.cache_clear()
    monkeypatch.setattr(ci, "_model", lambda: 1 / 0)
    assert ci.detect(q) == "missing"
    ci.detect.cache_clear()


def test_intent_training_set_excludes_test_questions():
    """Câu huấn luyện không trùng câu nào trong phần test của N7 (chống rò rỉ), đủ 8 ý định."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "eval"))
    from app.services import chat_intent, chat_rules
    from eval_chatbot import INTENTS, load_questions
    norm = lambda s: chat_rules._plain(s).strip(" ?.!")  # noqa: E731
    train = chat_intent.load_train()
    assert {r["intent"] for r in train} == set(INTENTS)
    assert not {norm(r["q"]) for r in train} & {norm(q["q"]) for q in load_questions() if q["split"] == "test"}
