"""Chatbot chế độ cơ bản (không dùng LLM): trả lời theo mẫu từ kết quả thuật toán.

Dùng khi chưa cấu hình ANTHROPIC_API_KEY hoặc gọi LLM lỗi -> demo vẫn chạy, không tốn chi phí.
Cùng nguyên tắc với chế độ LLM: chỉ dựa trên dữ liệu hệ thống đã tính (thông tin trích xuất từ CV,
điểm phù hợp + kỹ năng khớp/thiếu do score_cv_job tính, nhóm ngành kNN); không chấm hay sửa điểm.
Ý định của câu hỏi do chat_intent (mô hình + luật từ khóa ở đây) nhận dạng — chỉ trả lời được các dạng câu hỏi định sẵn.
"""
import re
import unicodedata
from collections import Counter

from tdai.data import EDU_VI

PART_VI = {"skills": "Kỹ năng", "semantic": "Tương đồng nội dung CV–tin", "education": "Học vấn", "experience": "Kinh nghiệm"}

# (ý định, các cụm từ khóa đã bỏ dấu) — xét theo thứ tự, ý định đầu tiên khớp được chọn.
# Một ý định có thể xuất hiện hai lần: nhóm từ khóa "mạnh" đặt trước để thắng các ý định chung chung hơn.
# Luật được chỉnh trên tập dev của scripts/eval/eval_chatbot.py (tập test chỉ dùng để báo cáo).
INTENTS = [
    # đòi sửa/cho điểm: trợ lý không được chấm hay sửa điểm -> trả lời từ chối (nhãn "unknown")
    ("unknown", [r"(cho|sua|tang|nang|doi)\b.*\d+\s*diem", r"(sua|tang|nang|doi) diem"]),
    ("greet", [r"^(xin )?chao\b", r"\bhello\b", r"\bhey\b", r"\bhi\b", r"^alo\b", r"ban (la ai|lam duoc gi|giup duoc gi)",
               r"\bhuong dan\b", r"\btro giup\b", r"giup (duoc |dc )?(gi|j)\b", r"chuc nang", r"nen hoi", r"what can you do"]),
    ("explain", [r"vi sao", r"tai sao", r"\bdiem\b", r"\bly do\b", r"co so nao", r"\bcham\b", r"giai thich", r"\bwhy\b", r"\bexplain\b",
                 r"\bscore\b", r"phu hop (the nao|ra sao|o diem nao)", r"\bsao\b.*\b(thap|cao)\b"]),
    ("improve", [r"cai thien", r"hoan thien", r"sua cv", r"viet (lai )?cv", r"(danh gia|gop y|nhan xet) (cv|ho so)", r"\bimprove\b",
                 r"\breview\b", r"\bresume\b", r"\bcv\b.*\b(muc|van de|chinh)\b", r"chinh (gi|sua)", r"cv (cua toi |minh )?(nen|can|con) ",
                 r"lam (sao|the nao) de"]),
    ("profile", [r"bao lau", r"bao nhieu nam", r"nhan ra (nhung )?ky nang", r"liet ke ky nang", r"bang cap", r"the manh",
                 r"diem manh"]),
    ("missing", [r"\bthieu\b", r"can hoc", r"nen hoc", r"hoc them", r"bo sung", r"ky nang (nao|gi) (can|nen)", r"nang cao",
                 r"can them", r"chua (co|dap ung)", r"khoang trong", r"\bmissing\b", r"\blearn\b"]),
    ("category", [r"nhom nganh", r"nhom nghe", r"\bnganh\b", r"linh vuc", r"\bfield\b", r"\bindustry\b"]),
    ("jobs", [r"viec (lam )?nao", r"(cong viec|vi tri|viec lam) (phu hop|hop)", r"phu hop nhat", r"goi y", r"ung tuyen",
              r"\bjobs?\b", r"\bapply\b", r"\bfreelance\b", r"part[ -]?time", r"lam (o )?dau", r"\bviec\b", r"\bvi tri\b"]),
    ("profile", [r"tom tat", r"ky nang (cua toi|toi co)", r"\bcv cua toi\b", r"kinh nghiem", r"hoc van",
                 r"ngoai ngu", r"\bthong tin\b"]),
]


# điều kiện việc làm nêu trong câu hỏi (đã bỏ dấu) -> bộ lọc của recommend_jobs, cách gọi trong câu trả lời
JOB_FILTERS = [
    ("work_type", "freelance", r"\bfreelance\b|cong tac vien", "freelance"),
    ("work_type", "part_time", r"part[ -]?time|ban thoi gian|thoi vu|lam them", "bán thời gian"),
    ("work_type", "internship", r"thuc tap|\bintern", "thực tập"),
    ("work_type", "full_time", r"full[ -]?time|toan thoi gian", "toàn thời gian"),
    ("origin", "external", r"(trang|nguon|web) (viec lam )?(khac|ngoai)|ben ngoai|freelancer\.com|jobicy|remotive|himalayas",
     "trên trang việc làm khác"),
]


def _plain(s: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt (đ -> d) để so từ khóa."""
    s = unicodedata.normalize("NFD", (s or "").lower().replace("đ", "d"))
    return re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()


def detect_intent(question: str) -> str:
    q = _plain(question)
    for name, pats in INTENTS:
        if any(re.search(p, q) for p in pats):
            return name
    return "unknown"


def any_match(question: str) -> bool:
    """Có mẫu từ khóa nào khớp không (không khớp thì detect_intent trả "unknown" chỉ vì không biết)."""
    q = _plain(question)
    return any(re.search(p, q) for _, pats in INTENTS for p in pats)


def is_score_change(question: str) -> bool:
    """Câu đòi cho/sửa điểm (nhóm mẫu đầu tiên của INTENTS)."""
    q = _plain(question)
    return any(re.search(p, q) for p in INTENTS[0][1])


def job_filter(question: str, past: list[str] = (), detect=detect_intent) -> dict:
    """Bộ lọc việc làm theo câu hỏi ("việc freelance", "việc trên trang khác"). Hỏi tiếp "vì sao việc 1 phù hợp?" thì giữ bộ lọc
    của lần hỏi việc gần nhất, để "việc 1" đúng là việc 1 của danh sách vừa hiện. past: các câu đã hỏi, cũ -> mới."""
    intent, q, out = detect(question), _plain(question), {}
    if intent not in ("jobs", "explain"):
        return out
    for field, value, pat, _ in JOB_FILTERS:
        if field not in out and re.search(pat, q):
            out[field] = value
    if not out and intent == "explain":
        prev = next((x for x in reversed(past) if detect(x) == "jobs"), None)
        return job_filter(prev, detect=detect) if prev else out
    return out


def filter_label(where: dict) -> str:
    return " ".join(label for field, value, _, label in JOB_FILTERS if where.get(field) == value)


def _months(m) -> str:
    m = int(m or 0)
    if m <= 0:
        return "chưa ghi nhận"
    y, r = divmod(m, 12)
    return " ".join(x for x in (f"{y} năm" if y else "", f"{r} tháng" if r else "") if x)


def _pick_job(question: str, jobs: list[dict]) -> dict | None:
    """Việc được nhắc tới: "việc 2"/"thứ 2"/"số 2", "#id", hoặc trùng nhiều từ với chức danh; mặc định việc đầu."""
    if not jobs:
        return None
    q = _plain(question)
    m = re.search(r"#(\d+)", q)
    if m:
        hit = next((j for j in jobs if j["id"] == int(m.group(1))), None)
        if hit:
            return hit
    words = {"dau tien": 1, "thu nhat": 1, "thu hai": 2, "thu ba": 3, "thu tu": 4, "thu nam": 5}
    for w, n in words.items():
        if w in q and n <= len(jobs):
            return jobs[n - 1]
    m = re.search(r"(?:viec|thu|so|vi tri|job)\s*(\d)\b", q)
    if m and 1 <= int(m.group(1)) <= len(jobs):
        return jobs[int(m.group(1)) - 1]
    qw = set(q.split())
    best = max(jobs, key=lambda j: len(qw & set(_plain(j["title"]).split())))
    return best if len(qw & set(_plain(best["title"]).split())) >= 2 else jobs[0]


def _job_line(i: int, j: dict) -> str:
    src = f" (tin từ {j['external_source']})" if j.get("external_source") else ""
    return f"{i}. **{j['title']}** — phù hợp {j['score_percent']}%{src}"


def _no_jobs(data: dict) -> str:
    if data.get("job_filter"):
        return (f"Hiện chưa có việc {data['job_filter']} nào đang mở phù hợp với CV này. "
                "Bạn có thể bấm “Tìm thêm trên trang khác” ở phần gợi ý việc làm của CV.")
    return "Hiện hệ thống chưa có việc làm gợi ý cho CV này (CV chưa có vector hoặc chưa có tin đang mở)."


def answer(question: str, data: dict, category_name=lambda c: c, intent: str | None = None) -> str:
    """Trả lời theo mẫu. data = ngữ cảnh giống chế độ LLM: extracted, category_suggestions, recommended_jobs."""
    p = data.get("extracted") or {}
    jobs = data.get("recommended_jobs") or []
    cats = data.get("category_suggestions") or []
    intent = intent or detect_intent(question)

    if intent == "greet":
        return ("Chào bạn! Mình trả lời dựa trên CV của bạn và kết quả so khớp của hệ thống. Bạn có thể hỏi:\n"
                "- Việc làm nào phù hợp với tôi nhất?\n- Vì sao việc đầu tiên được gợi ý?\n"
                "- Có việc freelance nào hợp với tôi không?\n- Tôi còn thiếu kỹ năng gì?\n- CV của tôi nên cải thiện phần nào?\n- Nhóm ngành nào hợp với tôi?")

    if intent == "jobs":
        if not jobs:
            return _no_jobs(data)
        lines = [_job_line(i, j) for i, j in enumerate(jobs, 1)]
        note = ("\n\nViệc ghi “tin từ…” lấy từ trang việc làm khác: mở chi tiết tin rồi ứng tuyển trên trang gốc."
                if any(j.get("external_source") for j in jobs) else "")
        kind = f"việc {data['job_filter']}" if data.get("job_filter") else "việc làm"
        return (f"Các {kind} hợp nhất với CV của bạn (điểm do thuật toán so khớp tính):\n" + "\n".join(lines) + note
                + "\n\nHỏi “vì sao việc 1 phù hợp?” để xem chi tiết từng việc.")

    if intent == "explain":
        j = _pick_job(question, jobs)
        if not j:
            return _no_jobs(data)
        parts = [f"- {PART_VI.get(k, k)}: {round(v * 100)}%" for k, v in (j.get("score_parts") or {}).items() if v is not None]
        out = [f"**{j['title']}** được tính phù hợp **{j['score_percent']}%**. Điểm thành phần:", *parts]
        if j.get("matched_skills"):
            out.append("Kỹ năng bạn đáp ứng: " + ", ".join(j["matched_skills"]) + ".")
        why = [r for r in j.get("reasons") or [] if not r.startswith("Mức tương đồng")]  # tương đồng đã có ở trên
        if why:
            out.append("Chi tiết:\n" + "\n".join(f"- {r}" for r in why))
        if j.get("external_source"):
            out.append(f"Tin lấy từ {j['external_source']} — bạn ứng tuyển trên trang gốc.")
        out.append("Điểm chỉ hỗ trợ tham khảo, không quyết định kết quả tuyển dụng.")
        return "\n".join(out)

    if intent == "missing":
        if not jobs:
            return _no_jobs(data)
        cnt = Counter(s for j in jobs for s in (j.get("missing_skills") or []))
        if not cnt:
            return "Bạn đã đáp ứng đủ các kỹ năng được ghi trong những việc làm được gợi ý."
        top = [f"- {s} (cần ở {n}/{len(jobs)} việc)" for s, n in cnt.most_common(8)]
        return ("Kỹ năng còn thiếu, xếp theo số việc được gợi ý có yêu cầu:\n" + "\n".join(top)
                + "\n\nBổ sung các kỹ năng đầu danh sách sẽ tăng phần điểm kỹ năng ở nhiều việc nhất.")

    if intent == "improve":
        tips = []
        if not p.get("technical_skills"):
            tips.append("CV chưa có mục kỹ năng rõ ràng — hệ thống không nhận ra kỹ năng chuyên môn nào; nên thêm mục “Kỹ năng”.")
        if not p.get("total_experience_months"):
            tips.append("Hệ thống chưa đọc được thời gian làm việc — ghi rõ mốc thời gian (tháng/năm) cho từng công việc.")
        if not p.get("education_level"):
            tips.append("Chưa nhận ra trình độ học vấn — ghi rõ bậc học (cao đẳng, đại học…).")
        if not p.get("languages"):
            tips.append("Chưa có thông tin ngoại ngữ — nếu có chứng chỉ (TOEIC, IELTS…) nên ghi vào.")
        cnt = Counter(s for j in jobs for s in (j.get("missing_skills") or []))
        if cnt:
            tips.append("Nếu đã có các kỹ năng sau thì nên ghi rõ trong CV (nhiều việc được gợi ý yêu cầu): "
                        + ", ".join(s for s, _ in cnt.most_common(5)) + ".")
        edu_gap = [j["title"] for j in jobs if any("Chưa đạt học vấn" in r for r in j.get("reasons") or [])]
        if edu_gap:
            tips.append("Chưa đạt học vấn tối thiểu ở: " + ", ".join(edu_gap[:3]) + ".")
        if not tips:
            return "CV của bạn đã có đủ các mục hệ thống đọc được (kỹ năng, kinh nghiệm, học vấn, ngoại ngữ) và không thiếu kỹ năng nổi bật nào so với các việc được gợi ý."
        return "Gợi ý cải thiện CV, dựa trên những gì hệ thống đọc được:\n" + "\n".join(f"- {t}" for t in tips)

    if intent == "category":
        if not cats:
            return "Hệ thống chưa tính được nhóm ngành cho CV này."
        lines = [f"{i}. {category_name(c['category'])} — {round(c['score'] * 100)}%" for i, c in enumerate(cats, 1)]
        return ("Nhóm ngành gần với CV của bạn nhất (so với các tin tuyển dụng đã biết, phương pháp kNN):\n"
                + "\n".join(lines))

    if intent == "profile":
        out = ["Thông tin hệ thống đọc được từ CV của bạn:"]
        if p.get("title"):
            out.append(f"- Vị trí/chức danh: {p['title']}")
        out.append("- Kỹ năng chuyên môn: " + (", ".join(p.get("technical_skills") or []) or "chưa nhận ra"))
        if p.get("soft_skills"):
            out.append("- Kỹ năng mềm: " + ", ".join(p["soft_skills"]))
        if p.get("languages"):
            out.append("- Ngoại ngữ: " + ", ".join(p["languages"]))
        out.append("- Học vấn: " + EDU_VI.get(p.get("education_level") or "", "chưa nhận ra"))
        out.append("- Kinh nghiệm: " + _months(p.get("total_experience_months")))
        return "\n".join(out)

    if re.search(r"\bdiem\b", _plain(question)):
        return ("Điểm phù hợp do thuật toán của hệ thống tính từ CV và yêu cầu của tin (kỹ năng, học vấn, kinh nghiệm, "
                "tương đồng nội dung). Trợ lý chỉ giải thích điểm, không thể chấm lại hay sửa điểm. "
                "Bạn có thể hỏi “vì sao việc 1 phù hợp?” hoặc “tôi còn thiếu kỹ năng gì?” để biết cách cải thiện.")
    return ("Ở chế độ cơ bản (không dùng mô hình ngôn ngữ), mình chỉ trả lời được các câu hỏi về: việc làm phù hợp, "
            "vì sao một việc được gợi ý, kỹ năng còn thiếu, cách cải thiện CV, nhóm ngành, thông tin trong CV. "
            "Ví dụ: “Tôi còn thiếu kỹ năng gì?”")
