"""Xử lý bộ Bitfest (Kaggle saugataroyarghya/resume-dataset, CC BY-NC 4.0) thành CV, JD và cặp CV–JD.

Bộ gốc là tích chéo ~344 CV x 28 JD (9.544 dòng), mỗi dòng có `matched_score` in [0, 0.97].
Những điểm cần xử lý:
  - header có ký tự BOM ở giữa (cột `\\ufeffjob_position_name`), các cột gõ sai
    (`educationaL_requirements`, `experiencere_requirement`, `related_skils_in_job`, `responsibilities.1`);
  - cột list là chuỗi Python-list -> đọc bằng ast.literal_eval (KHÔNG eval);
  - cột `responsibilities` phía CV trùng 100% với `responsibilities.1` của JD (rò rỉ nhãn) -> bỏ khỏi CV;
  - `address` là dữ liệu cá nhân -> bỏ; mọi văn bản tự do được che [EMAIL] [URL] [PHONE].

Cách dùng (chạy từ gốc repo):
  .venv/Scripts/python.exe -X utf8 scripts/data/process_bitfest.py
  (tùy chọn) --input ... --livecareer ... --out-root data/processed --ref-month 2024-12

Đầu ra:
  data/processed/cv/bitfest.jsonl                 CV theo schema mục 2 (docs/data_schema.md)
  data/processed/bitfest/jds.parquet (+ jds_sample.csv)
  data/processed/pairs/bitfest.csv                cặp CV–JD, score = matched_score, label rỗng
  data/processed/bitfest/overlap_livecareer.csv   CV Bitfest nghi trùng với LiveCareer
  data/processed/bitfest/bitfest_stats.json       số liệu cho data card
Chia split theo CV (nhóm các CV gần trùng), 80/10/10, seed 42; cặp kế thừa split của CV.
CV Bitfest nghi là bản sao CV LiveCareer được gán cùng split với CV LiveCareer đó (đọc
data/processed/cv/livecareer.jsonl nếu đã có -> nên chạy process_livecareer.py trước; tắt: --no-align-livecareer).
Che PII: email/URL/SĐT và câu tự giới thiệu họ tên ('My name is ...' -> [NAME]); sửa mojibake bằng ftfy;
chuỗi mẫu LiveCareer ('Company Name', 'Name of Major', 'City , State') -> null.
"""
import argparse, ast, hashlib, json, re
from collections import Counter, defaultdict
from pathlib import Path

import ftfy
import numpy as np
import pandas as pd

from tdai.anonymize import EMAIL, URL, PHONE

SEED = 42
EDU_LEVELS = ["khong_yeu_cau", "thcs", "thpt", "trung_cap", "cao_dang", "dai_hoc", "thac_si", "tien_si"]
EDU_RANK = {k: i for i, k in enumerate(EDU_LEVELS)}

# SĐT quốc tế / Ấn Độ / Mỹ (bổ sung cho PHONE của anonymize.py vốn dành cho số VN)
PHONE_INTL = re.compile(r"(?<![\w/])(?:\+\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?![\w/])")
# câu tự giới thiệu họ tên trong career_objective, vd "My full name is A B C D." -> "My full name is [NAME]."
#   (tiền tố không phân biệt hoa thường; phần tên phân biệt: chỉ các từ viết hoa liền nhau)
NAME_INTRO = re.compile(r"(\b(?i:my\s+(?:full\s+|real\s+)?name\s+is|i\s+am\s+called|name\s*:)\s+)"
                        r"[A-Z][\w'’-]*(?:[ \t]+(?:[A-Z][\w'’-]*|de|da|van|von|bin|binti))*")
# chuỗi mẫu (template) của LiveCareer không mang thông tin -> null
PLACEHOLDER_RE = re.compile(r"^(?:company\s*name|name\s+of\s+(?:major|company|school|university|institution)|"
                            r"school\s*name|university\s*name|month\s+and\s+year.*|city\s*,\s*state)"
                            r"(?:\s*[-–:,]?\s*city\s*,\s*state)?$", re.I)

# cột khoá CV (theo yêu cầu) và các cột phía JD
CV_KEY_COLS = ["skills", "degree_names", "major_field_of_studies", "positions",
               "professional_company_names", "start_dates", "end_dates"]
JD_COLS = ["job_position_name", "educationaL_requirements", "experiencere_requirement",
           "age_requirement", "responsibilities.1", "skills_required"]
LEAK_COLS = ["responsibilities"]          # trùng JD -> bỏ
PII_COLS = ["address"]                    # dữ liệu cá nhân -> bỏ
NULLISH = {"", "n/a", "na", "none", "null", "nan", "select one", "-"}
PLACEHOLDER_COMPANY = {"company name", "company", "name"}

SOFT_TERMS = ["communication", "teamwork", "team work", "team player", "leadership", "problem solving",
              "problem-solving", "time management", "critical thinking", "interpersonal", "adaptab",
              "creativ", "collaborat", "negotiat", "presentation skill", "public speaking",
              "decision making", "decision-making", "attention to detail", "detail oriented",
              "detail-oriented", "customer service", "organizational skill", "organisational skill",
              "multitask", "multi-task", "work ethic", "self-motivat", "self motivat", "flexib",
              "conflict resolution", "emotional intelligence", "quick learner", "hard work",
              "hardworking", "fast learner", "soft skill", "motivat", "punctual", "positive attitude"]

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                                      "sep", "oct", "nov", "dec"], 1)}
CURRENT_RE = re.compile(r"^(current(ly)?|till\s*date|to\s*date|ongoing|present|now|continuing)$", re.I)


# ---------------------------------------------------------------- tiện ích chung
def mask_pii(text):
    """Che email / URL / SĐT / họ tên tự giới thiệu ('My full name is ...') trong văn bản tự do."""
    if not text:
        return text
    text = NAME_INTRO.sub(lambda m: m.group(1) + "[NAME]", text)
    text = EMAIL.sub("[EMAIL]", text)
    text = URL.sub("[URL]", text)
    text = PHONE_INTL.sub("[PHONE]", text)
    text = PHONE.sub("[PHONE]", text)
    return text


def ws(s):
    """Sửa mojibake (ftfy; 'ï¼' là dấu ':' full-width bị hỏng), bỏ zero-width, chuẩn hoá khoảng trắng."""
    s = ftfy.fix_text(str(s)).replace("ï¼", ":").replace("​", "").replace("﻿", "")
    return re.sub(r"\s+", " ", s).strip()


def is_null(v):
    return v is None or (isinstance(v, float) and np.isnan(v)) or ws(v).lower() in NULLISH


def parse_list(v):
    """Chuỗi list Python -> list (an toàn bằng ast.literal_eval). NaN -> []."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return []
    try:
        out = ast.literal_eval(v)
    except (ValueError, SyntaxError):
        return [v]
    return list(out) if isinstance(out, (list, tuple)) else [out]


def clean_item(v):
    """Phần tử list -> chuỗi sạch hoặc None. List lồng nhau (vd certification_skills=[['Advanced']]) được nối lại."""
    if isinstance(v, (list, tuple)):
        parts = [clean_item(x) for x in v]
        parts = [x for x in parts if x]
        return ", ".join(parts) if parts else None
    if is_null(v):
        return None
    v = ws(v)
    return None if PLACEHOLDER_RE.match(v) else v


def norm_skill(s):
    s = ws(re.sub(r"^[\s•●▪◦*\-–]+", "", str(s))).strip(" .;,").lower()
    return s or None


def split_skills(items):
    """Tách danh sách kỹ năng đã chuẩn hoá thành (technical, soft), giữ thứ tự, bỏ trùng."""
    tech, soft, seen = [], [], set()
    for it in items:
        s = norm_skill(it) if it is not None else None
        if not s or s in seen or s in NULLISH:
            continue
        seen.add(s)
        (soft if any(t in s for t in SOFT_TERMS) else tech).append(s)
    return tech, soft


def md5(s, n=10):
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:n]


# ---------------------------------------------------------------- bậc học
_D = r"(?:\.\s?|\s)"   # dấu chấm hoặc khoảng trắng giữa chữ viết tắt
EDU_PATTERNS = [
    ("tien_si", re.compile(r"\bph\.?\s?d\b|doctor|doctorate|\bd\.b\.a\b", re.I)),
    ("thac_si", re.compile(r"master|\bm\.?\s?(?:sc|tech|eng|com|ca|phil|bm|ba|b\.a)\b|\bm\.\s?[aes]\b\.?|"
                           r"\bm\.?\s?b\.?\s?a\b|\bmba\b|\bmbm\b|\bmcom\b|\bmsc\b|\bms\b(?!\s*(?:office|excel|word|project|access))|"
                           r"hauptdiplom|post\s*-?\s*grad", re.I)),
    ("dai_hoc", re.compile(r"bachelor|\bb\.?\s?(?:sc|tech|eng|com|ca|ba|ed|bm)\b|\bb\.\s?[aes]\b\.?|"
                           r"\bbs\b|\bba\b|\bbba\b|\bbca\b|\bbsc\b|honou?rs|vordiplom|undergraduate|"
                           r"graduate degree|\bdegree in\b|university degree", re.I)),
    ("thpt", re.compile(r"high\s*school|\bhsc\b|\bxii\b|class\s*12|grade\s*12|\ba[\s-]?level|\bged\b|\bkcse\b|"
                        r"secondary school certificate|intermediate", re.I)),
    ("cao_dang", re.compile(r"associate|\ba\.\s?a\.?(?:\s?s\.?)?(?=\W|$)|\baas\b|\ba\.s\.?(?=\W|$)|diploma|polytechnic|college degree", re.I)),
    ("thcs", re.compile(r"^\s*(?:class\s*)?x\s*$|\bssc\b|\bkcpe\b|matric|\bo[\s-]?level", re.I)),
]


def degree_level(text):
    """Bậc học cao nhất nhận diện được trong một tên bằng (None nếu không nhận ra: chứng chỉ, khoá học...)."""
    if is_null(text):
        return None
    t = str(text)
    if re.search(r"\bcandidate\b", t, re.I) and re.search(r"ph\.?\s?d|doctor", t, re.I):
        return "thac_si"   # NCS chưa bảo vệ -> tính bậc đã đạt (thạc sĩ)
    if re.search(r"\bpg\b|post\s*grad", t, re.I) and re.search(r"diploma|certificate", t, re.I):
        return "dai_hoc"   # PG Diploma: yêu cầu có bằng ĐH, không phải thạc sĩ
    for lv, pat in EDU_PATTERNS:
        if pat.search(t):
            return lv
    return None


def levels_in_text(text):
    """Mọi bậc học được nhắc tới trong văn bản yêu cầu của JD."""
    if is_null(text):
        return []
    found = []
    for lv, pat in EDU_PATTERNS:
        if lv == "thcs":
            continue
        if pat.search(str(text)):
            found.append(lv)
    return found


# ---------------------------------------------------------------- thời gian
def parse_month(s, ref, is_end):
    """'Nov 2019' | 'January 2016' | '01/2011' | '2020' | 'Current' -> (YYYY-MM | None, is_current)."""
    if is_null(s):
        return None, False
    t = ws(s)
    if CURRENT_RE.match(t):
        return ref, True
    m = re.match(r"^(\d{1,2})\s*[/.\-]\s*(\d{4})$", t)
    if m and 1 <= int(m.group(1)) <= 12:
        return f"{int(m.group(2)):04d}-{int(m.group(1)):02d}", False
    m = re.match(r"^([A-Za-z]{3,9})\.?,?\s+(\d{4})$", t)
    if m and m.group(1)[:3].lower() in MONTHS:
        return f"{int(m.group(2)):04d}-{MONTHS[m.group(1)[:3].lower()]:02d}", False
    m = re.match(r"^([A-Za-z]{3,9})\.?\s+\d{1,2},?\s+(\d{4})$", t)  # 'February 15, 2021'
    if m and m.group(1)[:3].lower() in MONTHS:
        return f"{int(m.group(2)):04d}-{MONTHS[m.group(1)[:3].lower()]:02d}", False
    m = re.match(r"^(\d{4})$", t)
    if m:
        return f"{m.group(1)}-{'12' if is_end else '01'}", False
    return None, False   # '20xx', 'May 20XX', ...


def month_index(ym):
    y, m = ym.split("-")
    return int(y) * 12 + int(m) - 1


def months_between(start, end):
    """Số tháng tính cả hai đầu (2015-01 -> 2019-06 = 54, như ví dụ trong schema)."""
    if not start or not end:
        return None
    d = month_index(end) - month_index(start) + 1
    return d if d > 0 else None


def exp_months_req(text):
    """'At least 3 years' -> (36, None); '2 to 5 years' -> (24, 60); NaN -> (0, None) và specified=False."""
    if is_null(text):
        return 0, None, False
    t = str(text).lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:to|-|–)\s*(\d+(?:\.\d+)?)\s*year", t)
    if m:
        return int(round(float(m.group(1)) * 12)), int(round(float(m.group(2)) * 12)), True
    m = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*year", t)
    if m:
        return int(round(float(m.group(1)) * 12)), None, True
    return 0, None, True


# ---------------------------------------------------------------- split theo nhóm
def group_split(group_ids, seed=SEED, ratios=(0.8, 0.1, 0.1), forced=None):
    """Gán train/val/test cho từng nhóm (đã sort trước khi xáo để tái lập được).

    forced: {nhóm: split} cố định trước; các nhóm còn lại lấp phần chỉ tiêu 80/10/10 (tính trên tổng số nhóm)
    còn thiếu, theo thứ tự hoán vị seed 42.
    """
    forced = dict(forced or {})
    groups = sorted(set(group_ids))
    n = len(groups)
    n_tr = int(round(ratios[0] * n))
    n_va = int(round(ratios[1] * n))
    quota = {"train": n_tr, "val": n_va, "test": n - n_tr - n_va}
    for s in forced.values():
        quota[s] -= 1
    free = [g for g in groups if g not in forced]
    rng = np.random.default_rng(seed)
    perm = [free[i] for i in rng.permutation(len(free))]
    out = dict(forced)
    i = 0
    for s in ("train", "val", "test"):
        for _ in range(max(quota[s], 0)):
            if i < len(perm):
                out[perm[i]] = s
                i += 1
    for g in perm[i:]:          # chỉ tiêu âm do forced quá nhiều -> phần dư vào train
        out[g] = "train"
    return out


class UnionFind:
    def __init__(self, items):
        self.p = {x: x for x in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


# ---------------------------------------------------------------- dựng CV
def build_cv(row, cv_id, ref):
    skills_raw = [clean_item(s) for s in parse_list(row["skills"])]
    tech, soft = split_skills([s for s in skills_raw if s])

    # học vấn: các list song song degree / major / institution / year
    degs = parse_list(row["degree_names"])
    majors = parse_list(row["major_field_of_studies"])
    insts = parse_list(row["educational_institution_name"])
    years = parse_list(row["passing_years"])
    education = []
    for i, d in enumerate(degs):
        deg = clean_item(d)
        maj = clean_item(majors[i]) if i < len(majors) else None
        ins = clean_item(insts[i]) if i < len(insts) else None
        yr_raw = clean_item(years[i]) if i < len(years) else None
        yr = None
        if yr_raw:
            m = re.search(r"(19|20)\d{2}", yr_raw)
            yr = int(m.group(0)) if m else None
        if not (deg or maj or ins):
            continue
        education.append({"degree": deg, "level": degree_level(deg), "major": maj,
                          "institution": ins, "year": yr})
    lvls = [e["level"] for e in education if e["level"]]
    edu_level = max(lvls, key=EDU_RANK.get) if lvls else "khong_yeu_cau"

    # kinh nghiệm: positions / companies / start / end / related_skils_in_job song song
    pos = parse_list(row["positions"])
    comps = parse_list(row["professional_company_names"])
    starts = parse_list(row["start_dates"])
    ends = parse_list(row["end_dates"])
    rel = parse_list(row["related_skils_in_job"])
    experience, covered, n_undated = [], set(), 0
    for i in range(max(len(pos), len(comps))):
        title = clean_item(pos[i]) if i < len(pos) else None
        comp = clean_item(comps[i]) if i < len(comps) else None
        if comp and comp.lower() in PLACEHOLDER_COMPANY:
            comp = None   # placeholder ẩn danh kiểu LiveCareer, không mang thông tin
        if not (title or comp):
            continue
        st, _ = parse_month(starts[i] if i < len(starts) else None, ref, False)
        en, cur = parse_month(ends[i] if i < len(ends) else None, ref, True)
        mo = months_between(st, en)
        rs = rel[i] if i < len(rel) else []
        rs = rs if isinstance(rs, (list, tuple)) else [rs]
        job_skills, _seen = [], set()
        for s in rs:
            ns = norm_skill(s) if not is_null(s) else None
            if ns and ns not in _seen:
                _seen.add(ns); job_skills.append(ns)
        experience.append({"title": title, "company": comp, "start": st,
                           "end": None if cur else en, "is_current": cur,
                           "months": mo, "bullets": [], "skills": job_skills})
        if mo:
            covered.update(range(month_index(st), month_index(en) + 1))
        else:
            n_undated += 1
    if not experience:
        total = 0
    elif covered:
        total = len(covered)   # hợp các khoảng (không cộng trùng thời gian song song)
    else:
        total = None

    langs, seen = [], set()
    for l in parse_list(row["languages"]):
        l = clean_item(l)
        if l and l.lower() not in seen:
            seen.add(l.lower()); langs.append(l.lower())

    certs = []
    provs = parse_list(row["certification_providers"])
    cskills = parse_list(row["certification_skills"])
    for i in range(max(len(provs), len(cskills))):
        p = clean_item(provs[i]) if i < len(provs) else None
        s = clean_item(cskills[i]) if i < len(cskills) else None
        c = f"{p}: {s}" if (s and p) else (s or p)
        if c and c not in certs:
            certs.append(mask_pii(c))

    summary = None if is_null(row["career_objective"]) else mask_pii(ws(row["career_objective"]))
    title = next((e["title"] for e in experience if e["title"]), None)

    # văn bản thô dựng lại từ các trường (KHÔNG dùng cột responsibilities rò rỉ, KHÔNG có address)
    parts = []
    if summary:
        parts += ["CAREER OBJECTIVE", summary, ""]
    if skills_raw:
        parts += ["SKILLS", ", ".join(s for s in skills_raw if s), ""]
    if experience:
        parts.append("EXPERIENCE")
        for e in experience:
            span = f"{e['start'] or '?'} - {'Present' if e['is_current'] else (e['end'] or '?')}"
            parts.append(" | ".join(x for x in [e["title"], e["company"], span] if x))
            if e["skills"]:
                parts.append("  Skills: " + ", ".join(e["skills"]))
        parts.append("")
    if education:
        parts.append("EDUCATION")
        for e in education:
            parts.append(", ".join(str(x) for x in [e["degree"], e["major"], e["institution"], e["year"]] if x))
        parts.append("")
    if certs:
        parts += ["CERTIFICATIONS", "; ".join(certs), ""]
    if langs:
        parts += ["LANGUAGES", ", ".join(langs)]
    raw_text = mask_pii("\n".join(parts).strip())

    return {
        "cv_id": cv_id, "source": "bitfest", "lang": "en",
        "category_src": None, "category_vj": None,
        "title": title, "summary": summary,
        "technical_skills": tech, "soft_skills": soft, "languages": langs,
        "education": education, "education_level": edu_level,
        "experience": experience, "total_experience_months": total,
        "certifications": certs, "raw_text": raw_text, "file_path": None,
    }, n_undated


# ---------------------------------------------------------------- dựng JD
def split_lines(text):
    if is_null(text):
        return []
    out = []
    for ln in re.split(r"[\n•]+", str(text)):
        ln = ws(ln).strip(" .;")
        if ln:
            out.append(ln)
    return out


def build_jd(row, jd_id):
    edu_txt = None if is_null(row["educationaL_requirements"]) else ws(row["educationaL_requirements"].replace("•", " "))
    lv = levels_in_text(edu_txt)
    edu_min = min(lv, key=EDU_RANK.get) if lv else "khong_yeu_cau"
    exp_txt = None if is_null(row["experiencere_requirement"]) else ws(row["experiencere_requirement"])
    e_min, e_max, e_spec = exp_months_req(exp_txt)
    skills_list = split_lines(row["skills_required"])
    tech, soft = split_skills(skills_list)
    resp = split_lines(row["responsibilities.1"])
    title = ws(row["job_position_name"])
    req_parts = [f"Education: {edu_txt}" if edu_txt else None,
                 f"Experience: {exp_txt}" if exp_txt else None,
                 f"Skills: {', '.join(skills_list)}" if skills_list else None]
    return {
        "jd_id": jd_id, "job_title": title,
        "technical_skills": tech, "soft_skills": soft,
        "skills_required_raw": skills_list,
        "education_requirement": edu_txt, "education_level_min": edu_min,
        "experience_requirement": exp_txt, "experience_months": e_min,
        "experience_months_max": e_max, "experience_specified": e_spec,
        "age_requirement": None if is_null(row["age_requirement"]) else ws(row["age_requirement"]),
        "responsibilities": resp,
        "description": mask_pii(title + "\n" + "\n".join(resp)),
        "requirements_text": mask_pii("\n".join(p for p in req_parts if p)),
    }


# ---------------------------------------------------------------- trùng với LiveCareer
def overlap_livecareer(cv_rows, lc_path, top_k=5):
    """So khớp mờ CV Bitfest với Resume.csv của LiveCareer.

    B1: TF-IDF (1-2 gram) giữa văn bản CV Bitfest (mục tiêu, kỹ năng, chức danh, bằng cấp) và Resume_str,
        lấy top_k ứng viên.
    B2: với mỗi ứng viên đo tỉ lệ kỹ năng / chức danh / mốc ngày của CV Bitfest xuất hiện nguyên văn
        trong văn bản LiveCareer, và 60 ký tự đầu của career_objective.
    strong   : skill_frac >= 0.8 (>=3 kỹ năng) và (position_frac >= 0.8 hoặc date_frac >= 0.8 hoặc objective khớp)
    probable : position_frac >= 0.8 và (date_frac >= 0.5 hoặc objective khớp) và cosine >= 0.1
    (bỏ điều kiện chỉ dựa trên kỹ năng: chức danh chung như 'Intern' gây dương tính giả)
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    lc = pd.read_csv(lc_path, usecols=["ID", "Resume_str", "Category"])
    lc_text = [re.sub(r"\s+", " ", str(t)).lower() for t in lc["Resume_str"].fillna("")]
    bf_text = [r["_match_text"] for r in cv_rows]
    vec = TfidfVectorizer(sublinear_tf=True, stop_words="english", ngram_range=(1, 2)).fit(bf_text + lc_text)
    sim = cosine_similarity(vec.transform(bf_text), vec.transform(lc_text))
    out = []
    for i, r in enumerate(cv_rows):
        order = np.argsort(-sim[i], kind="stable")[:top_k]
        best = None
        for j in order:
            T = lc_text[j]
            frac = lambda xs: (sum(x in T for x in xs) / len(xs)) if xs else None
            sk, ps, ds = frac(r["_skills"]), frac(r["_positions"]), frac(r["_dates"])
            obj = (r["_objective"][:60] in T) if len(r["_objective"]) >= 30 else None
            strong = (sk is not None and sk >= 0.8 and len(r["_skills"]) >= 3) and \
                     ((ps is not None and ps >= 0.8) or (ds is not None and ds >= 0.8) or bool(obj))
            probable = (ps is not None and ps >= 0.8) and sim[i, j] >= 0.1 and \
                       ((ds is not None and ds >= 0.5) or bool(obj))
            conf = "strong" if strong else ("probable" if probable else None)
            rank = {"strong": 2, "probable": 1, None: 0}[conf]
            cand = (rank, float(sim[i, j]), j, sk, ps, ds, obj, conf)
            if best is None or cand[:2] > best[:2]:
                best = cand
        rank, cos, j, sk, ps, ds, obj, conf = best
        if conf:
            lc_id = int(lc["ID"].iloc[j])
            out.append({"cv_id": r["cv_id"], "lc_id": lc_id, "lc_cv_id": f"lc_{lc_id:08d}",
                        "lc_category": lc["Category"].iloc[j], "confidence": conf,
                        "tfidf_cosine": round(cos, 4),
                        "skill_frac": None if sk is None else round(sk, 3),
                        "position_frac": None if ps is None else round(ps, 3),
                        "date_frac": None if ds is None else round(ds, 3),
                        "objective_match": obj})
    return pd.DataFrame(out, columns=["cv_id", "lc_id", "lc_cv_id", "lc_category", "confidence", "tfidf_cosine",
                                      "skill_frac", "position_frac", "date_frac", "objective_match"])


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default="data/raw/kaggle/saugataroyarghya__resume-dataset/resume_data.csv")
    ap.add_argument("--livecareer", default="data/raw/kaggle/snehaanbhawal__resume-dataset/Resume/Resume.csv")
    ap.add_argument("--out-root", default="data/processed")
    ap.add_argument("--ref-month", default="2024-12",
                    help="tháng quy chiếu cho 'Current/Till Date' (bộ dữ liệu phát hành 12/2024)")
    ap.add_argument("--near-dup-threshold", type=float, default=0.95,
                    help="cosine TF-IDF giữa raw_text để gộp CV gần trùng vào cùng nhóm split")
    ap.add_argument("--livecareer-processed", default="data/processed/cv/livecareer.jsonl",
                    help="đầu ra của track LiveCareer (chỉ đọc) để CV trùng LiveCareer theo cùng split")
    ap.add_argument("--no-align-livecareer", action="store_true",
                    help="không căn split theo LiveCareer (chia ngẫu nhiên thuần theo nhóm)")
    a = ap.parse_args()

    out_root = Path(a.out_root)
    d_cv, d_bf, d_pairs = out_root / "cv", out_root / "bitfest", out_root / "pairs"
    for d in (d_cv, d_bf, d_pairs):
        d.mkdir(parents=True, exist_ok=True)
    stats = {"source": "saugataroyarghya/resume-dataset (Bitfest 2025, Neuralframe AI)", "license": "CC BY-NC 4.0",
             "seed": SEED, "ref_month_for_current": a.ref_month}

    df = pd.read_csv(a.input, dtype=str, keep_default_na=True)
    df.columns = [c.replace("﻿", "").strip() for c in df.columns]
    stats["input_rows"] = int(len(df))
    stats["input_columns"] = list(df.columns)
    df["matched_score"] = df["matched_score"].astype(float)
    cv_cols = [c for c in df.columns if c not in JD_COLS + ["matched_score"]]
    cv_content_cols = [c for c in cv_cols if c not in LEAK_COLS + PII_COLS]

    # --- rò rỉ: responsibilities (CV) == responsibilities.1 (JD)
    same = (df["responsibilities"].fillna("<NA>") == df["responsibilities.1"].fillna("<NA>")).mean()
    stats["leakage_responsibilities_equal_frac"] = round(float(same), 4)

    # --- khoá CV / JD
    key = lambda r, cols: "\x1f".join("<NA>" if pd.isna(r[c]) else str(r[c]) for c in cols)
    df["_cv_key"] = df.apply(lambda r: hashlib.sha1(key(r, CV_KEY_COLS).encode("utf-8")).hexdigest(), axis=1)
    df["_jd_key"] = df.apply(lambda r: hashlib.sha1(key(r, JD_COLS).encode("utf-8")).hexdigest(), axis=1)
    df["_cv_full"] = df.apply(lambda r: hashlib.sha1(key(r, cv_content_cols).encode("utf-8")).hexdigest(), axis=1)
    n_cv, n_jd = df["_cv_key"].nunique(), df["_jd_key"].nunique()
    stats["unique_cv_keys"] = int(n_cv)
    stats["unique_jd_keys"] = int(n_jd)
    stats["unique_jd_titles"] = int(df["job_position_name"].nunique())
    stats["unique_cv_full_content"] = int(df["_cv_full"].nunique())

    # khoá CV có khi nào mang giá trị khác ở các cột CV khác không?
    incons = {}
    for c in cv_cols:
        n = int(df.groupby("_cv_key")[c].agg(lambda s: s.fillna("<NA>").nunique()).gt(1).sum())
        if n:
            incons[c] = n
    stats["cv_key_inconsistent_columns"] = incons   # mong đợi: chỉ 'responsibilities' (là cột JD)
    rows_per_cv = df.groupby("_cv_key").size()
    stats["rows_per_cv"] = {str(k): int(v) for k, v in rows_per_cv.value_counts().sort_index().items()}
    stats["cvs_scored_on_all_jds"] = int((df.groupby("_cv_key")["_jd_key"].nunique() == n_jd).sum())
    dup_pairs = df.groupby(["_cv_key", "_jd_key"])["matched_score"].agg(["size", "nunique"])
    stats["duplicate_cv_jd_rows"] = int((dup_pairs["size"] > 1).sum())
    stats["duplicate_cv_jd_rows_conflicting_score"] = int((dup_pairs["nunique"] > 1).sum())

    # --- id ổn định
    cv_first = df.drop_duplicates("_cv_key").sort_values("_cv_key").reset_index(drop=True)
    jd_first = df.drop_duplicates("_jd_key").sort_values("_jd_key").reset_index(drop=True)
    cv_id_of = {k: f"bf_{k[:10]}" for k in cv_first["_cv_key"]}
    jd_id_of = {k: f"bfjd_{k[:10]}" for k in jd_first["_jd_key"]}
    assert len(set(cv_id_of.values())) == len(cv_id_of) and len(set(jd_id_of.values())) == len(jd_id_of)

    # --- CV
    ref = a.ref_month
    cvs, n_undated = [], 0
    for _, r in cv_first.iterrows():
        rec, nu = build_cv(r, cv_id_of[r["_cv_key"]], ref)
        n_undated += nu
        rec["_match_text"] = " ".join([rec["summary"] or ""] + rec["technical_skills"] + rec["soft_skills"] +
                                      [e["title"] or "" for e in rec["experience"]] +
                                      [e["degree"] or "" for e in rec["education"]] +
                                      [e["major"] or "" for e in rec["education"]]).lower()
        rec["_skills"] = [s for s in rec["technical_skills"] + rec["soft_skills"] if len(s) >= 2]
        rec["_positions"] = [ws(e["title"]).lower() for e in rec["experience"] if e["title"]]
        rec["_dates"] = []
        for col in ("start_dates", "end_dates"):
            for v in parse_list(r[col]):
                if not is_null(v) and re.search(r"\d", str(v)) and not re.search(r"x", str(v), re.I):
                    rec["_dates"].append(ws(v).lower())
        rec["_objective"] = ws(r["career_objective"]).lower() if not is_null(r["career_objective"]) else ""
        cvs.append(rec)
    stats["experience_entries_undated"] = n_undated

    # --- CV gần trùng (khác khoá nhưng nội dung gần như nhau)
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    texts = [c["raw_text"] for c in cvs]
    X = TfidfVectorizer(sublinear_tf=True).fit_transform(texts)
    S = cosine_similarity(X)
    np.fill_diagonal(S, 0)
    uf = UnionFind([c["cv_id"] for c in cvs])
    near = []
    # trùng chính xác sau chuẩn hoá: cùng tập kỹ năng + kinh nghiệm (chức danh, công ty, thời gian)
    # + học vấn (bằng, ngành), không phân biệt thứ tự / chữ hoa -> gộp nhóm split
    canon, same_skills = defaultdict(list), defaultdict(list)
    for c in cvs:
        sk = sorted(c["technical_skills"] + c["soft_skills"])
        sig = json.dumps([sk,
                          sorted(json.dumps([(e["title"] or "").lower(), (e["company"] or "").lower(),
                                             e["start"], e["end"]]) for e in c["experience"]),
                          sorted(json.dumps([(e["degree"] or "").lower(), (e["major"] or "").lower()])
                                 for e in c["education"])])
        canon[sig].append(c["cv_id"])
        if sk:
            same_skills[json.dumps([sk, sorted((e["title"] or "").lower() for e in c["experience"])])].append(c["cv_id"])
    canon_dups = [v for v in canon.values() if len(v) > 1]
    # chỉ trùng kỹ năng + chức danh (khác học vấn/công ty/thời gian): KHÔNG gộp, chỉ báo cáo
    skill_only = [v for v in same_skills.values() if len(v) > 1]
    for grp in canon_dups:
        for x in grp[1:]:
            uf.union(grp[0], x)
    ii, jj = np.where(np.triu(S, 1) >= a.near_dup_threshold)
    for i, j in zip(ii, jj):
        uf.union(cvs[i]["cv_id"], cvs[j]["cv_id"])
        near.append((cvs[i]["cv_id"], cvs[j]["cv_id"], round(float(S[i, j]), 4)))
    stats["near_duplicate_threshold"] = a.near_dup_threshold
    stats["near_duplicate_cv_pairs"] = len(near)
    stats["canonical_duplicate_cv_groups"] = len(canon_dups)

    # điểm của các cặp CV trùng/gần trùng trên cùng một JD
    key_of_id = {v: k for k, v in cv_id_of.items()}
    piv = df.pivot_table(index="_cv_key", columns="_jd_key", values="matched_score", aggfunc="first")
    dup_score_report = []
    for a_id, b_id, cos in near + [(g[0], x, None) for g in canon_dups for x in g[1:]]:
        ra, rb = piv.loc[key_of_id[a_id]], piv.loc[key_of_id[b_id]]
        both = ra.notna() & rb.notna()
        diff = (ra[both] - rb[both]).abs()
        dup_score_report.append({"cv_a": a_id, "cv_b": b_id, "cosine": cos, "shared_jds": int(both.sum()),
                                 "jds_with_different_score": int((diff > 1e-9).sum()),
                                 "max_abs_score_diff": round(float(diff.max()), 4) if len(diff) else None})
    stats["duplicate_cv_score_conflicts"] = dup_score_report
    skill_report = []
    for grp in skill_only:
        for x in grp[1:]:
            ra, rb = piv.loc[key_of_id[grp[0]]], piv.loc[key_of_id[x]]
            both = ra.notna() & rb.notna()
            diff = (ra[both] - rb[both]).abs()
            skill_report.append({"cv_a": grp[0], "cv_b": x, "shared_jds": int(both.sum()),
                                 "jds_with_different_score": int((diff > 1e-9).sum()),
                                 "max_abs_score_diff": round(float(diff.max()), 4) if len(diff) else None,
                                 "note": "same skills+titles, different education/company/dates (not merged)"})
    stats["same_skills_titles_cv_pairs"] = skill_report

    # --- trùng với LiveCareer (tính TRƯỚC khi chia split để căn split theo bản LiveCareer)
    ov_path = d_bf / "overlap_livecareer.csv"
    ov = None
    if Path(a.livecareer).exists():
        ov = overlap_livecareer(cvs, a.livecareer)
        ov = ov.sort_values("cv_id").reset_index(drop=True)

    # --- split theo nhóm CV
    #   CV Bitfest là bản sao của một CV LiveCareer -> theo split của CV LiveCareer đó (đọc từ
    #   cv/livecareer.jsonl nếu có), để không có cùng một CV nằm ở train bộ này và test bộ kia.
    #   Các nhóm còn lại xáo seed 42 rồi lấp cho đủ chỉ tiêu 80/10/10 tổng thể.
    groups = {c["cv_id"]: uf.find(c["cv_id"]) for c in cvs}
    forced = {}
    lc_split = {}
    lc_proc = Path(a.livecareer_processed)
    if ov is not None and not a.no_align_livecareer and lc_proc.exists():
        with open(lc_proc, encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    rr = json.loads(ln)
                    lc_split[rr["cv_id"]] = rr.get("split")
        prio = {"test": 2, "val": 1, "train": 0}
        for r in ov.itertuples():
            s = lc_split.get(r.lc_cv_id)
            if s in prio:
                g = groups[r.cv_id]
                if g not in forced or prio[s] > prio[forced[g]]:
                    forced[g] = s
    gsplit = group_split(groups.values(), forced=forced)
    for c in cvs:
        c["split"] = gsplit[groups[c["cv_id"]]]
    stats["cv_split_groups"] = len(set(groups.values()))
    stats["split_aligned_to_livecareer"] = {
        "enabled": bool(lc_split), "livecareer_processed": str(lc_proc),
        "groups_forced": len(forced),
        "forced_by_split": {k: int(v) for k, v in sorted(Counter(forced.values()).items())}}

    if ov is not None:
        ov.to_csv(ov_path, index=False, encoding="utf-8")
        stats["livecareer_overlap"] = {
            "suspected_total": int(len(ov)),
            "by_confidence": {k: int(v) for k, v in ov["confidence"].value_counts().sort_index().items()},
            "distinct_livecareer_docs": int(ov["lc_id"].nunique()),
            "by_split": {k: int(v) for k, v in pd.Series([c["split"] for c in cvs if c["cv_id"] in set(ov.cv_id)])
                         .value_counts().sort_index().items()},
            "by_livecareer_category": {k: int(v) for k, v in ov["lc_category"].value_counts().items()},
        }
        xt = Counter()
        bf_split = {c["cv_id"]: c["split"] for c in cvs}
        for r in ov.itertuples():
            xt[f"{bf_split[r.cv_id]}|{lc_split.get(r.lc_cv_id, 'not_in_livecareer_output')}"] += 1
        stats["livecareer_overlap"]["split_bitfest_vs_livecareer"] = dict(sorted(xt.items()))
        ov_set = set(ov["cv_id"])
        # kiểm tra: mọi CV trùng có bản LiveCareer trong đầu ra LiveCareer phải cùng split
        #   (chỉ lệch được khi một nhóm gần trùng chứa nhiều CV trùng LiveCareer thuộc split khác nhau)
        stats["split_aligned_to_livecareer"]["mismatched_after_alignment"] = int(sum(
            bf_split[r.cv_id] != lc_split[r.lc_cv_id] for r in ov.itertuples() if r.lc_cv_id in lc_split)) \
            if lc_split else None
    else:
        stats["livecareer_overlap"] = "skipped: file not found"
        ov_set = set()

    # --- ghi CV
    with open(d_cv / "bitfest.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for c in sorted(cvs, key=lambda x: x["cv_id"]):
            rec = {k: v for k, v in c.items() if not k.startswith("_")}
            rec["n_jd_scored"] = int(rows_per_cv[key_of_id[c["cv_id"]]])
            rec["dup_group"] = groups[c["cv_id"]]
            rec["overlap_livecareer"] = c["cv_id"] in ov_set
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # --- JD (28 JD dùng chung cho mọi split; thêm split JD riêng cho đánh giá nghiêm ngặt)
    jds = pd.DataFrame([build_jd(r, jd_id_of[r["_jd_key"]]) for _, r in jd_first.iterrows()])
    jsplit = group_split(jds["jd_id"])
    jds["split"] = jds["jd_id"].map(jsplit)
    jd_mean = df.groupby("_jd_key")["matched_score"].mean()
    jd_std = df.groupby("_jd_key")["matched_score"].std(ddof=0)
    jds["n_cv_scored"] = jds["jd_id"].map({jd_id_of[k]: int(v) for k, v in df.groupby("_jd_key").size().items()})
    jds["score_mean"] = jds["jd_id"].map({jd_id_of[k]: round(float(v), 4) for k, v in jd_mean.items()})
    jds["score_std"] = jds["jd_id"].map({jd_id_of[k]: round(float(v), 4) for k, v in jd_std.items()})
    jds["experience_months_max"] = jds["experience_months_max"].astype("Int64")
    jds = jds.sort_values("jd_id").reset_index(drop=True)
    jds.to_parquet(d_bf / "jds.parquet", index=False)
    jds.head(200).to_csv(d_bf / "jds_sample.csv", index=False, encoding="utf-8")

    # --- cặp
    p = df[["_cv_key", "_jd_key", "matched_score"]].copy()
    p["cv_id"] = p["_cv_key"].map(cv_id_of)
    p["jd_id"] = p["_jd_key"].map(jd_id_of)
    p["score"] = p["matched_score"].astype(float)
    g = p.groupby("jd_id")["score"]
    p["score_rank_in_jd"] = g.rank(ascending=False, method="min").astype(int)
    mu, sd = g.transform("mean"), g.transform(lambda s: s.std(ddof=0))
    p["score_z_in_jd"] = ((p["score"] - mu) / sd.replace(0, np.nan)).round(4)
    cv_split = {c["cv_id"]: c["split"] for c in cvs}
    p["split"] = p["cv_id"].map(cv_split)
    p["jd_split"] = p["jd_id"].map(jsplit)
    p["split_strict"] = np.where(p["split"] == p["jd_split"], p["split"], "")
    p["pair_id"] = p["cv_id"] + "__" + p["jd_id"]
    p["label"] = pd.array([pd.NA] * len(p), dtype="Int64")
    p["label_source"] = "bitfest_score"
    cols = ["pair_id", "cv_id", "jd_id", "label", "score", "label_source", "split",
            "score_rank_in_jd", "score_z_in_jd", "jd_split", "split_strict"]
    p = p[cols].sort_values(["jd_id", "cv_id"]).reset_index(drop=True)
    assert p["pair_id"].is_unique
    p.to_csv(d_pairs / "bitfest.csv", index=False, encoding="utf-8")

    # --- kiểm tra không rò rỉ CV giữa các split
    assert p.groupby("cv_id")["split"].nunique().max() == 1

    # --- thống kê
    cvdf = pd.DataFrame([{k: v for k, v in c.items() if not k.startswith("_")} for c in cvs])
    stats["output"] = {
        "cv_records": int(len(cvdf)), "jd_records": int(len(jds)), "pairs": int(len(p)),
        "cv_split": {k: int(v) for k, v in cvdf["split"].value_counts().sort_index().items()},
        "pair_split": {k: int(v) for k, v in p["split"].value_counts().sort_index().items()},
        "jd_split": {k: int(v) for k, v in jds["split"].value_counts().sort_index().items()},
        "pair_split_strict": {(k or "excluded"): int(v) for k, v in p["split_strict"].value_counts().sort_index().items()},
    }
    stats["cv_fields"] = {
        "education_level": {k: int(v) for k, v in cvdf["education_level"].value_counts().items()},
        "with_summary": int(cvdf["summary"].notna().sum()),
        "no_skills": int((cvdf["technical_skills"].map(len) + cvdf["soft_skills"].map(len) == 0).sum()),
        "no_experience": int((cvdf["experience"].map(len) == 0).sum()),
        "no_education": int((cvdf["education"].map(len) == 0).sum()),
        "total_experience_months": {k: round(float(v), 1) for k, v in
                                    cvdf["total_experience_months"].dropna().describe().items()},
        "total_experience_months_null": int(cvdf["total_experience_months"].isna().sum()),
        "technical_skills_per_cv_median": float(cvdf["technical_skills"].map(len).median()),
        "unmapped_degree_names": dict(Counter(e["degree"] for es in cvdf["education"] for e in es
                                              if e["level"] is None and e["degree"]).most_common(40)),
    }
    stats["jd_fields"] = {
        "education_level_min": {k: int(v) for k, v in jds["education_level_min"].value_counts().items()},
        "experience_specified": int(jds["experience_specified"].sum()),
        "experience_months": {r.job_title: int(r.experience_months) for r in jds.itertuples()},
    }
    sc = p["score"]
    stats["score"] = {
        "describe": {k: round(float(v), 4) for k, v in sc.describe().items()},
        "n_unique": int(sc.nunique()),
        "hist_0.1": {f"{b:.1f}": int(n) for b, n in zip(np.arange(0, 1.0, 0.1),
                                                          np.histogram(sc, bins=np.arange(0, 1.01, 0.1))[0])},
        "per_jd_mean_min": round(float(jd_mean.min()), 4), "per_jd_mean_max": round(float(jd_mean.max()), 4),
        "per_jd": {r.job_title: {"mean": r.score_mean, "std": r.score_std, "n": int(r.n_cv_scored)}
                   for r in jds.itertuples()},
    }
    stats["dropped_columns"] = {"responsibilities": "target leakage (== JD responsibilities.1)",
                                "address": "PII", "locations": "not in schema (job city)",
                                "company_urls/online_links/extra_curricular_*": "not in schema"}
    stats["outputs"] = [str(d_cv / "bitfest.jsonl"), str(d_bf / "jds.parquet"), str(d_bf / "jds_sample.csv"),
                        str(d_pairs / "bitfest.csv"), str(ov_path)]
    with open(d_bf / "bitfest_stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2, default=str)

    print(f"CV: {len(cvdf)} | JD: {len(jds)} | cặp: {len(p)}")
    print("split CV:", stats["output"]["cv_split"], "| split cặp:", stats["output"]["pair_split"])
    print("CV gần trùng (cặp):", len(near), "| nhóm trùng chuẩn hoá:", len(canon_dups))
    if isinstance(stats["livecareer_overlap"], dict):
        print("Nghi trùng LiveCareer:", stats["livecareer_overlap"]["suspected_total"],
              stats["livecareer_overlap"]["by_confidence"])
    print("Thống kê:", d_bf / "bitfest_stats.json")


if __name__ == "__main__":
    main()
