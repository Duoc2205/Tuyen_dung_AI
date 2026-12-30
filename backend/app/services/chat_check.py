"""Kiểm tra độ trung thực (grounding) của câu trả lời chatbot so với kết quả thuật toán.

Nguyên tắc đề cương: chatbot chỉ diễn giải dữ liệu hệ thống đã tính, không tự chấm hay sửa điểm.
Hàm check() trích các "khẳng định" kiểm chứng được trong câu trả lời và đối chiếu với dữ liệu ngữ cảnh
(data = chat.context_data: extracted, category_suggestions, recommended_jobs):
  - mọi con số phần trăm phải là điểm/điểm thành phần/độ tương đồng nhóm ngành có trong dữ liệu;
  - "cần ở n/N việc": kỹ năng phải nằm trong kỹ năng còn thiếu và n đúng bằng số việc yêu cầu;
  - cụm in đậm (tên việc) phải là chức danh của việc được gợi ý;
  - danh sách kỹ năng/ngoại ngữ sau nhãn ("Kỹ năng bạn đáp ứng: ...") phải có trong dữ liệu;
  - dòng nhóm ngành "1. <tên> — x%" phải là nhóm ngành được gợi ý;
  - nguồn của việc lấy từ trang ngoài ("tin từ <nguồn>") phải đúng nguồn của chính việc đó.
Dùng cho đánh giá chế độ cơ bản (scripts/eval/eval_chatbot.py) và áp dụng được cho câu trả lời của LLM.
"""
import re
from collections import Counter

LIST_LABELS = r"(Kỹ năng bạn đáp ứng|Kỹ năng chuyên môn|Kỹ năng mềm|Ngoại ngữ|Nếu đã có các kỹ năng sau thì nên ghi rõ trong CV \(nhiều việc được gợi ý yêu cầu\))"


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def check(answer: str, data: dict, category_name=lambda c: c) -> dict:
    """Trả {"claims": số khẳng định đã kiểm, "unsupported": [mô tả khẳng định không có trong dữ liệu]}."""
    p = data.get("extracted") or {}
    jobs = data.get("recommended_jobs") or []
    cats = data.get("category_suggestions") or []
    pct = {j["score_percent"] for j in jobs}
    pct |= {round(v * 100) for j in jobs for v in (j.get("score_parts") or {}).values() if v is not None}
    pct |= {round(c["score"] * 100) for c in cats}
    titles = {_norm(j["title"]) for j in jobs}
    missing = Counter(s for j in jobs for s in (j.get("missing_skills") or []))
    vocab = {_norm(x) for x in (p.get("technical_skills") or []) + (p.get("soft_skills") or []) + (p.get("languages") or [])}
    vocab |= {_norm(s) for j in jobs for s in (j.get("matched_skills") or []) + (j.get("missing_skills") or [])}
    cat_names = {_norm(category_name(c["category"])) for c in cats}

    claims, bad = 0, []
    # tên việc có thể chứa phần trăm ("Remote 50%") -> bỏ tên việc có thật trước khi soi con số
    body = re.sub(r"\*\*(.+?)\*\*", lambda m: "" if _norm(m.group(1)) in titles else m.group(0), answer)
    for m in re.finditer(r"(\d{1,3})\s*%", body):
        claims += 1
        if int(m.group(1)) not in pct:
            bad.append(f"phần trăm {m.group(0)}")
    for m in re.finditer(r"-\s*(.+?)\s*\(cần ở (\d+)/(\d+) việc\)", answer):
        claims += 1
        skill, n, total = m.group(1), int(m.group(2)), int(m.group(3))
        if missing.get(skill) != n or total != len(jobs):
            bad.append(f"kỹ năng thiếu {skill} {n}/{total}")
    for m in re.finditer(r"\*\*(.+?)\*\*", answer):
        t = m.group(1).strip()
        if re.fullmatch(r"\d{1,3}\s*%", t):
            continue  # đã kiểm ở phần trăm
        claims += 1
        if _norm(t) not in titles:
            bad.append(f"tên việc {t}")
    # danh sách sau nhãn: khớp từng mục với danh mục trong dữ liệu (cụm dài trước — tên kỹ năng VietJobs
    # có thể chứa dấu phẩy, vd "các phần mềm văn phòng: word, excel"); phần chữ còn thừa = không có căn cứ
    by_len = sorted(vocab, key=len, reverse=True)
    for m in re.finditer(LIST_LABELS + r":\s*(.+)", answer):
        rest = f", {_norm(m.group(2))},"
        if rest.strip(" ,.") == "chưa nhận ra":
            continue
        for v in by_len:
            token = f", {v},"
            while v and token in rest:
                claims += 1
                rest = rest.replace(token, ",", 1)
            if v and rest.endswith(f", {v}.,"):  # mục cuối kèm dấu chấm câu
                claims += 1
                rest = rest[: -len(f", {v}.,")] + ","
        left = rest.strip(" ,.")
        if left:
            claims += 1
            bad.append(f"{m.group(1)}: {left}")
    for m in re.finditer(r"^\d+\.\s+([^*\n]+?)\s+—\s+\d{1,3}%$", answer, re.M):
        claims += 1
        if _norm(m.group(1)) not in cat_names:
            bad.append(f"nhóm ngành {m.group(1)}")
    src = {(_norm(j["title"]), j["external_source"]) for j in jobs if j.get("external_source")}
    for m in re.finditer(r"\*\*(.+?)\*\* — phù hợp \d{1,3}% \(tin từ ([^)\n]+)\)", answer):
        claims += 1
        if (_norm(m.group(1)), m.group(2)) not in src:
            bad.append(f"nguồn {m.group(2)} của {m.group(1)}")
    m, head = re.search(r"^Tin lấy từ (.+?) — ", answer, re.M), re.match(r"\*\*(.+?)\*\*", answer)
    if m:
        claims += 1
        if not head or (_norm(head.group(1)), m.group(1)) not in src:
            bad.append(f"nguồn {m.group(1)}")
    return {"claims": claims, "unsupported": bad}
