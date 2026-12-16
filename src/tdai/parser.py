"""CV parser theo luật (baseline): văn bản CV -> trường cấu trúc theo schema docs/data_schema.md.

  from tdai.parser import CVParser
  CVParser().parse(text)  # -> dict: title, technical_skills, soft_skills, languages, education_level,
                          #          total_experience_months, experience_ranges, sections

Từ điển kỹ năng lấy từ VietJobs (data/processed/vietjobs) — chỉ dùng phần train để tránh rò rỉ.
"""
import hashlib
import json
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


def split_sections(text, nested=False):
    """nested=True: phần đuôi của tiêu đề lại là một tiêu đề (PDF hai cột: 'KỸ NĂNG CHUYÊN MÔN KỸ NĂNG MỀM')
    -> chuyển sang mục sau, không để chữ tiêu đề lọt vào nội dung."""
    secs, cur = {"header": []}, "header"
    for line in text.split("\n"):
        if not line:
            continue
        h = heading_of(line)
        while nested and h and h[1] and heading_of(h[1]):
            h = heading_of(h[1])
        if nested and not h and ":" in line[:40]:
            # dòng có nhãn 'Kỹ năng mềm: cẩn thận, đàm phán' -> chỉ dòng này thuộc mục của nhãn, mục hiện tại giữ nguyên.
            # Chỉ áp cho nhãn nhóm kỹ năng: 'Trình độ học vấn: ...' trong mô tả công việc không phải mục Học vấn
            label, rest = line.split(":", 1)
            lh = heading_of(label)
            if lh and not lh[1] and lh[0] in ("skills", "soft", "languages", "certs") and rest.strip():
                secs.setdefault(lh[0], []).append(rest.strip())
                continue
        if h:
            cur, rest = h
            secs.setdefault(cur, [])
            if rest:
                secs[cur].append(rest)
        else:
            secs.setdefault(cur, []).append(line)
    return {k: "\n".join(v) for k, v in secs.items()}


# ---------- từ điển ----------
def _canonical(counter):
    """Gộp các cách viết cùng chuỗi token ('tiếng anh: giao tiếp' / 'tiếng anh giao tiếp') về dạng phổ biến nhất."""
    best = {}
    for s, c in counter.most_common():
        best.setdefault(tuple(TOKEN.findall(s)), s)
    keep = set(best.values())
    return Counter({s: c for s, c in counter.items() if s in keep})


@lru_cache(maxsize=None)
def lexicons(min_count=2, canonical=True):
    jobs = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet", columns=["job_title", "technical_skills", "soft_skills", "split"])
    jobs = jobs[jobs.split == "train"]
    tech = Counter(s.strip().lower() for l in jobs.technical_skills for s in l)
    soft = Counter(s.strip().lower() for l in jobs.soft_skills for s in l)
    title_vocab = Counter(w for t in jobs.job_title.str.lower() for w in set(re.findall(r"[^\W\d_]+", t)))
    vocab = {w for w, c in title_vocab.items() if c >= 20}
    if not canonical:  # từ điển cũ (baseline): cụm có ở cả hai danh sách bị loại khỏi kỹ năng mềm
        tech = {s for s, c in tech.items() if c >= min_count and 2 <= len(s) <= 40}
        soft = {s for s, c in soft.items() if c >= min_count and 3 <= len(s) <= 40} - tech
        return tech, soft, vocab
    # VietJobs liệt kê 'giao tiếp', 'làm việc nhóm'... ở cả hai danh sách -> giữ ở cả hai từ điển,
    # CVParser phân loại theo vị trí trong CV (soft_leaning cho trường hợp mục Kỹ năng chung)
    tech, soft = _canonical(tech), _canonical(soft)
    t_set = {s for s, c in tech.items() if c >= min_count and 2 <= len(s) <= 40}
    s_set = {s for s, c in soft.items() if c >= min_count and 3 <= len(s) <= 40}
    return t_set, s_set, vocab


@lru_cache(maxsize=None)
def soft_leaning():
    """Cụm có ở cả hai từ điển nhưng được JD train liệt kê là kỹ năng mềm nhiều hơn ('giao tiếp', 'làm việc nhóm')."""
    jobs = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet", columns=["technical_skills", "soft_skills", "split"])
    jobs = jobs[jobs.split == "train"]
    tech = _canonical(Counter(s.strip().lower() for l in jobs.technical_skills for s in l))
    soft = _canonical(Counter(s.strip().lower() for l in jobs.soft_skills for s in l))
    return frozenset(s for s, c in soft.items() if c > tech.get(s, 0) and s in tech)


SPEC_FILE = PROC / "vietjobs" / "skill_specificity.json"
SPEC_VERSION = "2:"  # đổi khi đổi cách khớp cụm -> cache tự tính lại


@lru_cache(maxsize=None)
def skill_specificity():
    """Độ đặc hiệu của từng kỹ năng trong từ điển, học trên JD train:
    spec(t) = số JD liệt kê t (đúng loại: chuyên môn / mềm) / số JD có t (liệt kê hoặc xuất hiện trong mô tả, yêu cầu).
    Cụm chung chung ('quản lý' 0,008; 'dịch vụ' 0,001) gần 0, kỹ năng thật ('autocad' 0,97; 'excel' 0,95) gần 1.
    Trả {"tech": {...}, "soft": {...}}. Tính ~1 phút nên lưu cache JSON cạnh dữ liệu VietJobs
    (bỏ qua nếu thư mục chỉ đọc, như trong Docker)."""
    tech, soft, _ = lexicons()
    key = SPEC_VERSION + hashlib.md5(("\n".join(sorted(tech)) + "\t" + "\n".join(sorted(soft))).encode()).hexdigest()
    if SPEC_FILE.exists():
        d = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
        if d.get("key") == key:
            return {"tech": d["tech"], "soft": d["soft"]}
    jobs = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet",
                           columns=["description", "requirements_text", "technical_skills", "soft_skills", "split"])
    jobs = jobs[jobs.split == "train"]
    out = {}
    for name, terms, col in [("tech", tech, "technical_skills"), ("soft", soft, "soft_skills")]:
        seen, listed = Counter(), Counter()
        for d, r, ls in zip(jobs.description, jobs.requirements_text, jobs[col]):
            lst = {x.strip().lower() for x in ls} & terms
            found = set(find_terms(normalize(f"{d or ''}\n{r or ''}"), terms, cross_sep=False))
            listed.update(lst)
            seen.update(found | lst)
        out[name] = {t: round(listed[t] / seen[t], 4) for t in sorted(terms) if seen[t]}
    try:
        SPEC_FILE.write_text(json.dumps({"key": key, **out}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return out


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
    for t in sorted(terms):  # thứ tự cố định: set chuỗi duyệt ngẫu nhiên theo PYTHONHASHSEED
        k = tuple(TOKEN.findall(t))
        if k:
            idx.setdefault(k, t)
    return idx, max(map(len, idx), default=1)


LIST_SEP = set("\n,;|:/")


def _standalone(text, start, end):
    """Cụm đứng riêng thành một mục danh sách: trước/sau chỉ là đầu-cuối dòng hoặc dấu phân cách."""
    a = text[:start].rstrip(" \t")
    b = text[end:].lstrip(" \t")
    return (not a or a[-1] in LIST_SEP) and (not b or b[0] in LIST_SEP)


SEP_IN_SPAN = re.compile(r"[,;|\n]")


def find_terms(text, terms, case_text=None, list_ok=False, cross_sep=True):
    """Khớp cụm dài nhất trước theo token (tra n-gram trong từ điển, O(số token × n));
    trả danh sách theo thứ tự xuất hiện, không trùng.
    list_ok: trong mục Kỹ năng, nhận kỹ năng ngắn viết thường ('crm', 'seo') nếu nó đứng riêng thành một mục.
    cross_sep=False: cụm không được vắt qua dấu phân cách danh sách — từ điển VietJobs có mục ghép
    'giao tiếp, làm việc nhóm' sẽ nuốt mất hai kỹ năng riêng."""
    idx, nmax = _index(frozenset(terms))
    toks = [(m.group(), m.start(), m.end()) for m in TOKEN.finditer(text)]
    low = [t[0].lower() for t in toks]
    out, seen, i = [], set(), 0
    while i < len(toks):
        for n in range(min(nmax, len(toks) - i), 0, -1):
            t = idx.get(tuple(low[i:i + n]))
            if t is None:
                continue
            if not cross_sep and n > 1 and SEP_IN_SPAN.search(text, toks[i][1], toks[i + n - 1][2]):
                continue
            if t in SHORT_CASE and case_text is not None and toks[i][0] != t.upper() and not (
                    list_ok and n == 1 and _standalone(text, toks[i][1], toks[i][2])):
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


# ngưỡng độ đặc hiệu — hiệu chỉnh trên CV train+val (scripts/eval/eval_parser.py --tune), không nhìn test
SPEC_STRONG = 0.02   # cụm nằm trong mục Kỹ năng: chỉ bỏ từ rất chung ('nhật', 'động', 'dịch vụ')
SPEC_WEAK = 0.9      # cụm ở mục khác (mục tiêu, kinh nghiệm, dự án): phải là kỹ năng rất đặc hiệu
SOFT_STRONG = 0.1    # kỹ năng mềm trong mục Kỹ năng mềm / Kỹ năng
SOFT_WEAK = 0.7      # kỹ năng mềm ở mục khác (mục tiêu nghề nghiệp...)


class CVParser:
    """skill_filter=False: hành vi cũ (baseline) — từ điển thô, không lọc độ đặc hiệu, chỉ quét một vùng."""

    def __init__(self, ref=(2026, 12), skill_filter=True, spec_strong=SPEC_STRONG, spec_weak=SPEC_WEAK,
                 soft_strong=SOFT_STRONG, soft_weak=SOFT_WEAK):
        self.ref = ref
        self.skill_filter = skill_filter
        self.tech, self.soft, self.title_vocab = lexicons(canonical=skill_filter)
        spec = skill_specificity() if skill_filter else {}
        self.spec, self.soft_spec = spec.get("tech", {}), spec.get("soft", {})
        self.spec_strong, self.spec_weak = spec_strong, spec_weak
        self.soft_strong, self.soft_weak = soft_strong, soft_weak

    def _soft_skills(self, secs, text, tech):
        if not self.skill_filter:
            zone = "\n".join(secs.get(k, "") for k in ["soft", "skills", "summary"]) or text
            return [s for s in find_terms(zone, self.soft) if s not in tech]
        sp = self.soft_spec.get
        in_soft = [t for t in find_terms(secs.get("soft", ""), self.soft, cross_sep=False) if sp(t, 0) >= self.soft_strong]
        in_skills = [t for t in find_terms(secs.get("skills", ""), self.soft, cross_sep=False)
                     if sp(t, 0) >= self.soft_strong and t not in in_soft]
        weak_zone = "\n".join(secs.get(k, "") for k in ["summary", "experience", "projects", "activities"])
        weak = [t for t in find_terms(weak_zone, self.soft, cross_sep=False)
                if sp(t, 0) >= self.soft_weak and t not in in_soft and t not in in_skills]
        # cụm có ở cả hai loại: nằm trong mục Kỹ năng mềm -> mềm; CV đã tự tách mục Kỹ năng mềm thì cụm ở mục
        # Kỹ năng là chuyên môn (tôn trọng cách ứng viên chia); CV gộp một mục Kỹ năng -> theo loại JD liệt kê nhiều hơn
        lean = frozenset() if secs.get("soft", "").strip() else soft_leaning()
        soft = in_soft + [t for t in in_skills + weak if t not in tech or t in lean]
        tech[:] = [t for t in tech if t not in set(soft)]
        return soft

    def _tech_skills(self, secs, text):
        skills = secs.get("skills", "")
        if not self.skill_filter:
            zone = skills if len(skills) > 30 else \
                ("\n".join(secs.get(k, "") for k in ["experience", "projects", "summary"]) or text)
            return find_terms(zone, self.tech, case_text=zone)
        sp = self.spec.get
        strong = [t for t in find_terms(skills, self.tech, case_text=skills, list_ok=True, cross_sep=False)
                  if sp(t, 0) >= self.spec_strong]
        weak_zone = "\n".join(secs.get(k, "") for k in ["summary", "experience", "projects", "certs", "activities"])
        if not weak_zone.strip() and len(skills) <= 30:
            weak_zone = "\n".join(v for k, v in secs.items() if k not in ("header", "contact", "skills"))
        weak = [t for t in find_terms(weak_zone, self.tech, case_text=weak_zone, cross_sep=False)
                if sp(t, 0) >= self.spec_weak and t not in strong]
        return strong + weak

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
        secs = split_sections(text, nested=self.skill_filter)
        header = secs.get("header", "").split("\n")
        tech = self._tech_skills(secs, text)
        soft = self._soft_skills(secs, text, tech)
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
