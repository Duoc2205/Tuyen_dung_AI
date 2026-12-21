"""Kiểm tra câu chữ tin tuyển dụng có thể phân biệt đối xử (quy tắc, không dùng LLM).

Căn cứ: Bộ luật Lao động 2019 — Điều 3 khoản 8 (phân biệt đối xử dựa trên giới tính, độ tuổi, tình trạng thai sản,
hôn nhân, dân tộc, tôn giáo, nguồn gốc xã hội...) và Điều 8 (cấm phân biệt đối xử trong lao động); Luật Bình đẳng giới 2006.
Ngoại hình, hộ khẩu không được liệt kê trực tiếp nhưng thường không liên quan năng lực -> mức "nên xem lại".
Cùng tinh thần với ẩn danh CV: hệ thống không dùng các thông tin này khi xếp hạng ứng viên.
Mẫu được dò trên VietJobs (scripts/eval/eval_jd_check.py -> reports/jd_check.json).
"""
import re

_ALT = r"(?!\s*(/|,|và|hoặc|-|–)?\s*(nam|nữ)\b)"       # "nam/nữ", "nam hoặc nữ", "nam nữ" -> không phân biệt
_PLACE = r"(?!\s+(định|bộ|trung|á|phi|mỹ|cực|sơn|kỳ|hà|sài gòn|giang))"  # Nam Định, miền Nam Bộ...

RULES = [
    {"key": "gender", "label": "Giới tính", "severity": "high",
     "pattern": rf"giới tính\s*[:\-]?\s*(nam|nữ)\b{_ALT}|(chỉ\s+)?(tuyển|nhận|ưu tiên|yêu cầu)\s+(ứng viên\s+)?(nam|nữ)\b{_ALT}{_PLACE}"
                rf"|\b(nam|nữ) giới\b|không (tuyển|nhận) (nam|nữ)\b",
     "advice": "Yêu cầu/ưu tiên một giới là phân biệt đối xử theo Bộ luật Lao động 2019 (Điều 3 khoản 8, Điều 8) và Luật Bình đẳng giới. "
               "Hãy mô tả năng lực, điều kiện công việc thay vì giới tính."},
    {"key": "age", "label": "Độ tuổi", "severity": "high",
     "pattern": r"(độ\s+)?tuổi\s*[:\-]?\s*(từ\s*)?\d{2}\s*(-|–|đến|tới)\s*\d{2}|(dưới|không quá|tối đa|trên|từ)\s*\d{2}\s*tuổi"
                r"|sinh năm\s*(19|20)\d{2}|\b[89]x\s+(hoặc|hay|,|/)\s*[89]x\b",
     "advice": "Giới hạn tuổi có thể loại ứng viên đủ năng lực (Bộ luật Lao động 2019 liệt kê độ tuổi là căn cứ phân biệt đối xử). "
               "Nêu kinh nghiệm/kỹ năng cần có thay cho tuổi, trừ khi pháp luật quy định riêng cho công việc."},
    {"key": "family", "label": "Hôn nhân, thai sản", "severity": "high",
     "pattern": r"độc thân|(chưa|đã) (lập gia đình|kết hôn|có gia đình)|(không|chưa có kế hoạch|cam kết không) (mang thai|có thai|sinh con)\b",
     "advice": "Tình trạng hôn nhân, thai sản là căn cứ phân biệt đối xử bị cấm (Bộ luật Lao động 2019, Điều 3 khoản 8; lao động nữ được bảo vệ thai sản)."},
    {"key": "ethnic_religion", "label": "Dân tộc, tôn giáo", "severity": "high",
     "pattern": r"dân tộc\s*[:\-]?\s*kinh\b|(chỉ\s+)?(tuyển|nhận) người (kinh|dân tộc)\b(?! doanh)|không theo (tôn giáo|đạo)|tôn giáo\s*[:\-]",
     "advice": "Không được yêu cầu dân tộc, tôn giáo, tín ngưỡng (Bộ luật Lao động 2019, Điều 3 khoản 8)."},
    {"key": "appearance", "label": "Ngoại hình", "severity": "medium",
     "pattern": r"ngoại hình|ưa nhìn|dễ nhìn|xinh xắn|xinh đẹp|chiều cao|cân nặng|\b1m\d{2}\b|cao\s*(từ|trên|tối thiểu)\s*1\s*m",
     "advice": "Ngoại hình, chiều cao thường không liên quan năng lực; chỉ nêu khi công việc thật sự cần (vd. bảo vệ, tiếp viên) và giải thích lý do."},
    {"key": "origin", "label": "Hộ khẩu, quê quán", "severity": "medium",
     "pattern": r"hộ khẩu|quê quán|người miền (bắc|nam|trung)\b|người (gốc|quê)\s",
     "advice": "Yêu cầu hộ khẩu/quê quán dễ loại ứng viên vì nguồn gốc xã hội; nếu cần ứng viên ở gần, hãy ghi “có thể làm việc tại …”."},
]
_COMPILED = [(r, re.compile(r["pattern"], re.I | re.M)) for r in RULES]
SEVERITY_VI = {"high": "Cần sửa", "medium": "Nên xem lại"}


def _sentence(text: str, start: int, end: int, width=70) -> str:
    """Trích đoạn quanh chỗ khớp (cắt theo dòng/câu) để người dùng thấy đúng câu cần sửa."""
    s = max(text.rfind("\n", 0, start), text.rfind(". ", 0, start - 1), start - width)
    e = [i for i in (text.find("\n", end), text.find(". ", end)) if i != -1]
    e = min(e + [end + width])
    return ("…" if s > 0 else "") + text[max(s, 0):e].strip(" .-–•*\n") + ("…" if e < len(text) else "")


def check_bias(text: str) -> list[dict]:
    """Trả danh sách cảnh báo [{key, label, severity, quote, match, advice}], mỗi loại tối đa 3 trích dẫn."""
    out = []
    for r, rx in _COMPILED:
        quotes = []
        for m in rx.finditer(text or ""):
            q = _sentence(text, m.start(), m.end())
            if q in quotes:  # nhiều từ khớp trong cùng một câu -> một cảnh báo
                continue
            quotes.append(q)
            out.append({"key": r["key"], "label": r["label"], "severity": r["severity"], "match": m.group(0).strip(),
                        "quote": q, "advice": r["advice"]})
            if len(quotes) == 3:
                break
    return out
