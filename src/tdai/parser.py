"""CV parser theo luật (baseline): văn bản CV -> trường cấu trúc theo schema docs/data_schema.md.

  from tdai.parser import CVParser
  CVParser().parse(text)  # -> dict: title, technical_skills, soft_skills, languages, education_level,
                          #          total_experience_months, experience_ranges, sections

Từ điển kỹ năng lấy từ VietJobs (data/processed/vietjobs) — chỉ dùng phần train để tránh rò rỉ.
"""
import re
import unicodedata
from collections import Counter
from functools import lru_cache

import pandas as pd

from .data import EDU_RANK, PROC

# ---------- chuẩn hóa ----------
BULLET = re.compile(r"\(cid:\d+\)|[•▪◦●■□➢➤►✓✔]")


def normalize(text):
    text = unicodedata.normalize("NFC", BULLET.sub(" ", text))
    text = re.sub(r"[̀-ͯ]", "", text)  # dấu rời (PDF Canva)
    text = re.sub(r"[ \t ]+", " ", text)
    return "\n".join(l.strip() for l in text.split("\n"))


def unspace(line):
    """'M Ụ C T I Ê U N G H Ề' -> 'MỤCTIÊUNGHỀ' khi dòng là chữ cách từng ký tự."""
    toks = line.split()
    if len(toks) >= 4 and sum(len(t) == 1 for t in toks) / len(toks) > 0.8:
        return "".join(toks)
    return line


def _key(s):
    return re.sub(r"[^\w]", "", unspace(s).lower())


# ---------- mục ----------
SECTIONS = {
    "summary": ["mục tiêu nghề nghiệp", "mục tiêu", "giới thiệu bản thân", "giới thiệu", "tóm tắt", "objective",
                "career objective", "summary", "profile", "about me"],
    "experience": ["kinh nghiệm làm việc", "kinh nghiệm", "quá trình công tác", "work experience", "experience",
                   "employment history", "work history"],
    "projects": ["dự án cá nhân", "dự án", "dự án tham gia", "projects", "personal projects", "academic projects"],
    "education": ["học vấn", "trình độ học vấn", "quá trình học tập", "education", "academic background"],
    "skills": ["kỹ năng chuyên môn", "kỹ năng", "chuyên môn", "kỹ năng kỹ thuật", "technical skills", "skills",
               "tech stack", "công nghệ"],
    "soft": ["kỹ năng mềm", "điểm mạnh", "soft skills", "strengths"],
    "languages": ["ngoại ngữ", "ngôn ngữ", "languages"],
    "certs": ["chứng chỉ", "chứng nhận", "certifications", "certificates", "licenses"],
    "awards": ["giải thưởng", "thành tích", "danh hiệu", "awards", "achievements", "honors"],
    "activities": ["hoạt động", "hoạt động ngoại khóa", "activities", "volunteer"],
    "interests": ["sở thích", "interests", "hobbies"],
    "references": ["người tham chiếu", "người tham khảo", "references"],
    "contact": ["thông tin cá nhân", "liên hệ", "thông tin liên hệ", "contact", "personal information"],
}
_HEADS = sorted(((_key(h), sec) for sec, hs in SECTIONS.items() for h in hs), key=lambda x: -len(x[0]))


def heading_of(line):
    """Trả (mục, phần còn lại của dòng) nếu dòng bắt đầu bằng một tiêu đề mục, ngược lại None.
    PDF hai cột hay dính tiêu đề với nội dung cột bên kia: 'HỌC VẤN Đại học Đại Nam'."""
    raw = unspace(line)
    if not raw or len(raw) > 90:
        return None
    k = _key(raw)
    for hk, sec in _HEADS:
        if k == hk:
            return sec, ""
        if k.startswith(hk) and raw[:1].isupper():
            # tiêu đề phải viết hoa toàn bộ khi có phần đuôi, tránh nhầm câu thường 'Kỹ năng giao tiếp...'
            n = 0
            for i, ch in enumerate(raw):
                if ch.isalnum():
                    n += 1
                if n == len(hk):
                    head, rest = raw[:i + 1], raw[i + 1:]
                    if head.upper() == head:
                        return sec, rest.strip(" :-–|")
                    break
    return None


def split_sections(text):
    secs, cur = {"header": []}, "header"
    for line in text.split("\n"):
        if not line:
            continue
        h = heading_of(line)
        if h:
            cur, rest = h
            secs.setdefault(cur, [])
            if rest:
                secs[cur].append(rest)
        else:
            secs.setdefault(cur, []).append(line)
    return {k: "\n".join(v) for k, v in secs.items()}


# ---------- từ điển ----------
@lru_cache(maxsize=None)
def lexicons(min_count=2):
    jobs = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet", columns=["job_title", "technical_skills", "soft_skills", "split"])
    jobs = jobs[jobs.split == "train"]
    tech = Counter(s.strip().lower() for l in jobs.technical_skills for s in l)
    soft = Counter(s.strip().lower() for l in jobs.soft_skills for s in l)
    title_vocab = Counter(w for t in jobs.job_title.str.lower() for w in set(re.findall(r"[^\W\d_]+", t)))
    tech = {s for s, c in tech.items() if c >= min_count and 2 <= len(s) <= 40}
    soft = {s for s, c in soft.items() if c >= min_count and 3 <= len(s) <= 40} - tech
    return tech, soft, {w for w, c in title_vocab.items() if c >= 20}


LANG_PAT = {
    "tiếng anh": r"tiếng anh|english|ielts|toeic|toefl", "tiếng nhật": r"tiếng nhật|japanese|jlpt|\bn[1-5]\b",
    "tiếng trung": r"tiếng trung|chinese|\bhsk", "tiếng hàn": r"tiếng hàn|korean|topik",
    "tiếng pháp": r"tiếng pháp|french", "tiếng đức": r"tiếng đức|german",
}
# kỹ năng ngắn dễ trùng từ thường (ai = 'ai' tiếng Việt, go, r...) chỉ nhận khi viết đúng kiểu ký hiệu
SHORT_CASE = {"ai", "go", "r", "c", "ba", "qa", "qc", "hr", "pr", "ui", "ux", "it", "pm", "kpi", "seo", "sem", "erp", "crm"}


TOKEN = re.compile(r"[\w+#.]*[\w+#]")  # giữ c++, c#, node.js, asp.net


@lru_cache(maxsize=None)
def _index(terms):
    """terms (frozenset) -> (dict chuỗi token -> term, độ dài n-gram tối đa)."""
    idx = {}
    for t in terms:
        k = tuple(TOKEN.findall(t))
        if k:
            idx.setdefault(k, t)
    return idx, max(map(len, idx), default=1)


def find_terms(text, terms, case_text=None):
    """Khớp cụm dài nhất trước theo token (tra n-gram trong từ điển, O(số token × n));
    trả danh sách theo thứ tự xuất hiện, không trùng."""
    idx, nmax = _index(frozenset(terms))
    toks = [(m.group(), m.start(), m.end()) for m in TOKEN.finditer(text)]
    low = [t[0].lower() for t in toks]
    out, seen, i = [], set(), 0
    while i < len(toks):
        for n in range(min(nmax, len(toks) - i), 0, -1):
            t = idx.get(tuple(low[i:i + n]))
            if t is None:
                continue
            if t in SHORT_CASE and case_text is not None and toks[i][0] != t.upper():
                continue
            if t not in seen:
                seen.add(t)
                out.append(t)
            i += n
            break
        else:
            i += 1
    return out


# ---------- học vấn ----------
EDU_PAT = [("tien_si", r"tiến sĩ|\bph\.?d\b|doctor of"), ("thac_si", r"thạc sĩ|master|\bmsc\b|\bmba\b|cao học"),
           ("dai_hoc", r"đại học|university|bachelor|cử nhân|\bkỹ sư\b|engineer'?s degree|học viện|\bb\.?sc?\b"),
           ("cao_dang", r"cao đẳng|college"), ("trung_cap", r"trung cấp|vocational"),
           ("thpt", r"\bthpt\b|trung học phổ thông|high school")]


def education_level(text):
    low = text.lower()
    hits = [lvl for lvl, p in EDU_PAT if re.search(p, low)]
    return max(hits, key=EDU_RANK.get) if hits else None


# ---------- kinh nghiệm ----------
_M = r"(?:(?:tháng|th\.?|t)\s*)?(?:\d{1,2}\s*/\s*(?=\d{1,2}\s*/))?(\d{1,2})\s*[/.\-]\s*((?:19|20)\d{2})"
_Y = r"((?:19|20)\d{2})"
_NOW = r"(nay|hiện tại|hiện nay|present|now|current|đến nay)"
_END = rf"(?:{_M}|{_Y}|{_NOW})"
RANGE = re.compile(rf"(?:{_M}|{_Y})\s*(?:-|–|—|~|đến|to|until)\s*{_END}", re.I)


def date_ranges(text, ref):
    """Các khoảng (start_idx, end_idx) theo số tháng tuyệt đối y*12+m-1. Năm trơn: start=1, end=12."""
    out = []
    for m in RANGE.finditer(text):
        g = m.groups()
        if g[0]:
            s = int(g[1]) * 12 + int(g[0]) - 1
        else:
            s = int(g[2]) * 12
        if g[3]:
            e = int(g[4]) * 12 + int(g[3]) - 1
        elif g[5]:
            e = int(g[5]) * 12 + 11
        else:
            e = ref[0] * 12 + ref[1] - 1
        e = min(e, ref[0] * 12 + ref[1] - 1)
        if 0 <= e - s <= 12 * 45 and (not g[0] or 1 <= int(g[0]) <= 12):
            out.append((s, e))
    return out


EDU_LINE = re.compile(r"đại học|cao đẳng|trung cấp|university|college|học viện|\bgpa\b|tốt nghiệp|cử nhân|bachelor|"
                      r"sinh viên|khóa học|ngành:|chuyên ngành|học vấn|education|thpt|high school", re.I)


def experience_ranges(text, ref):
    """Khoảng thời gian làm việc/dự án trên toàn văn, bỏ dòng thuộc học vấn (xét dòng đó + 2 dòng trước)."""
    lines = text.split("\n")
    out = []
    for i, l in enumerate(lines):
        rs = date_ranges(l, ref)
        if rs and not any(EDU_LINE.search(x) for x in lines[max(0, i - 2):i + 1]):
            out += rs
    return out


def union_months(ranges):
    months = set()
    for s, e in ranges:
        months.update(range(s, e + 1))
    return len(months)


class CVParser:
    def __init__(self, ref=(2026, 12)):
        self.ref = ref
        self.tech, self.soft, self.title_vocab = lexicons()

    def _title(self, header_lines):
        best, score = None, 0.0
        for l in header_lines[:10]:
            l2 = unspace(l).strip(" |-–")
            if not l2 or "@" in l2 or "[" in l2 or re.search(r"\d{4}", l2) or len(l2) > 70:
                continue
            w = re.findall(r"[^\W\d_]+", l2.lower())
            if not w:
                continue
            sc = sum(x in self.title_vocab for x in w) / len(w)
            if sc > score:
                best, score = l2, sc
        return best if score >= 0.5 else None

    def parse(self, text):
        text = normalize(text)
        secs = split_sections(text)
        header = secs.get("header", "").split("\n")
        skill_zone = secs.get("skills") if len(secs.get("skills", "")) > 30 else \
            ("\n".join(secs.get(k, "") for k in ["experience", "projects", "summary"]) or text)
        tech = find_terms(skill_zone, self.tech, case_text=skill_zone)
        soft_zone = "\n".join(secs.get(k, "") for k in ["soft", "skills", "summary"]) or text
        soft = [s for s in find_terms(soft_zone, self.soft) if s not in tech]
        lang_zone = text.lower()
        langs = [k for k, p in LANG_PAT.items() if re.search(p, lang_zone)]
        edu = education_level(secs.get("education", "")) or education_level(text)
        exp_zone = "\n".join(secs.get(k, "") for k in ["experience", "projects"]).strip()
        # có mục Kinh nghiệm/Dự án -> tin ranh giới mục (người làm tại trường vẫn tính);
        # không có mục, hoặc mục không chứa ngày (PDF hai cột: ngày rơi sang mục cột bên) -> quét toàn văn, bỏ dòng học vấn
        ranges = date_ranges(exp_zone, self.ref) or experience_ranges(text, self.ref)
        return {"title": self._title(header) or next((l for l in header[1:4] if "[" not in l), None),
                "technical_skills": tech, "soft_skills": soft, "languages": langs,
                "education_level": edu, "total_experience_months": union_months(ranges),
                "experience_ranges": ranges, "sections": sorted(k for k in secs if secs[k])}
