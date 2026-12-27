"""Xử lý bộ CV LiveCareer (Kaggle snehaanbhawal/resume-dataset) thành schema CV chung.

Cách dùng (chạy từ gốc repo):
  .venv/Scripts/python.exe -X utf8 scripts/data/process_livecareer.py
  (tuỳ chọn) --csv <Resume.csv> --pdf-root <thư mục data/data> --mapping scripts/data/mappings/livecareer_to_vj.json
             --out-cv data/processed/cv/livecareer.jsonl --out-dir data/processed/livecareer

Đầu ra:
  data/processed/cv/livecareer.jsonl              mỗi dòng một CV theo docs/data_schema.md (mục 2)
  data/processed/livecareer/parse_gold.jsonl      nhãn "weak gold" lấy từ HTML (ranh giới mục, chức danh,
                                                  ngày tháng, bằng cấp) để đánh giá bộ parser PDF sau này
  data/processed/livecareer/livecareer_stats.json thống kê (số lượng, phân bố, lý do loại bỏ)
  data/processed/livecareer/dropped.csv           danh sách ID bị loại và lý do (không chứa văn bản)

Nguyên tắc:
  - Parse HTML gốc bằng BeautifulSoup: các mục có id SECTION_<MÃ> (SUMM, EXPR, EDUC, SKLL, HILT, ...),
    trường có id <số><MÃ><n> (JTIT, COMP, JSTD, EDDT, JDES, DGRE, STUY, SCHO, GRYR, ...).
  - "Company Name" (đã che sẵn trong bộ dữ liệu) -> company = null; không bao giờ tự bịa.
  - "Current"/"Present" -> mốc 2021-08 (bộ dữ liệu phát hành 2021-08-08, ngày muộn nhất trong dữ liệu là 08/2021);
    entry có is_current=true để có thể tính lại với mốc khác.
  - Mục PRIN (Personal Information) bị loại khỏi raw_text vì chứa tên/địa chỉ thật; email/SĐT/URL bị che.
  - Loại CV < 50 từ, trùng tuyệt đối và gần trùng (Jaccard 5-gram từ > 0.8), giữ ID nhỏ nhất trong cụm.
  - Chia train/val/test 80/10/10 phân tầng theo category_src, seed 42.
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # cho phép import module cùng thư mục khi chạy với -I

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup, NavigableString
from ftfy import fix_text
from scipy import sparse
from sklearn.model_selection import train_test_split

from tdai.anonymize import EMAIL, URL, PHONE, DOB, ADDR_LINE, NAME_LINE

SEED = 42
REPO = Path(__file__).resolve().parents[2]
DS_REL = "data/raw/kaggle/snehaanbhawal__resume-dataset"
CURRENT_CUTOFF = (2021, 8)  # mốc cho "Current"/"Present"
MIN_WORDS = 50
NEAR_DUP_JACCARD = 0.8
SHINGLE_N = 5

EDU_LEVELS = ["khong_yeu_cau", "thcs", "thpt", "trung_cap", "cao_dang", "dai_hoc", "thac_si", "tien_si"]
EDU_RANK = {k: i for i, k in enumerate(EDU_LEVELS)}

# ---------------------------------------------------------------- che PII
# SĐT kiểu Mỹ: (414) 768-6210, 414-768-6210, +1 414.768.6210
US_PHONE = re.compile(r"(?<![\d/])(?:\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]\d{4}(?![\d/])")


REF_NAME = re.compile(
    r"((?i:supervisor|manager|contact|reference|referee)(?:'s)?(?:\s+(?i:name|person))?\s*[:\-–]\s*)"
    r"(?:(?:Mr|Mrs|Ms|Dr|COL|LTC|MAJ|CPT|SGT|MSG|SFC|Col|Capt|Sgt)\.?\s+[A-Z][a-zA-Z'\-]+(?:\s+[A-Z][a-zA-Z'\-]+)?"
    r"|[A-Z][a-z]+(?:\s+[A-Z]\.?)?(?:\s+[A-Z][a-zA-Z'\-]+){1,2})")
# cụm 2-3 từ viết hoa chữ đầu (có thể có chữ cái đệm "J.") — chỉ áp dụng trên dòng chứa SĐT/email
CAP_NAME = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z]\.)?(?:\s+[A-Z][a-zA-Z'\-]+){1,2}\b")


def mask_pii(text, counter=None):
    """Che email, URL, SĐT (VN + Mỹ), ngày sinh, dòng địa chỉ/họ tên. Trả về chuỗi đã che."""
    if not text:
        return text
    for pat, repl, key in ((EMAIL, "[EMAIL]", "email"), (URL, "[URL]", "url"), (DOB, r"\1[DOB]", "dob"),
                           (US_PHONE, "[PHONE]", "phone"), (PHONE, "[PHONE]", "phone"),
                           (ADDR_LINE, r"\1[ADDRESS]", "address"), (NAME_LINE, r"\1[NAME]", "name")):
        text, n = pat.subn(repl, text)
        if counter is not None and n:
            counter[key] += n
    # họ tên người tham chiếu: "Supervisor: Tên Họ", và cụm Tên Họ viết hoa trên cùng dòng với SĐT/email đã che
    text, n = REF_NAME.subn(r"\1[NAME]", text)
    total = n
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if "[PHONE]" in ln or "[EMAIL]" in ln:
            lines[i], n = CAP_NAME.subn("[NAME]", ln)
            total += n
    if counter is not None and total:
        counter["reference_name"] += total
    return "\n".join(lines)


# ---------------------------------------------------------------- tiện ích văn bản
def norm_ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


BLOCK_TAGS = ["p", "li", "br", "div", "tr", "td", "ul", "ol", "table", "h1", "h2", "h3", "h4"]


def block_text(node):
    """Lấy văn bản của một node HTML, xuống dòng ở các phần tử dạng khối; mỗi <li> thành một dòng '• ...'."""
    node = BeautifulSoup(str(node), "html.parser")  # bản sao để không sửa cây gốc
    for t in node.find_all("li"):
        t.insert(0, NavigableString("• "))
    for t in node.find_all(BLOCK_TAGS):
        t.insert_after(NavigableString("\n"))
    for t in node.find_all("span", class_=["paddedline", "dates_wrapper"]):
        t.insert_after(NavigableString("\n"))
    raw = node.get_text(" ")
    lines = []
    for ln in raw.split("\n"):
        ln = norm_ws(ln)
        ln = re.sub(r"\s+([,.;:])", r"\1", ln)
        if ln and ln != "•":
            lines.append(ln)
    return "\n".join(lines)


def field(node, code):
    """Tìm phần tử có id dạng <số><code><n> trong node (vd 647602455JTIT1)."""
    return node.find(id=re.compile(r"\d" + code + r"\d+$"))


def field_text(node, code):
    el = field(node, code)
    return norm_ws(el.get_text(" ")) if el else ""


# ---------------------------------------------------------------- ngày tháng
MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
SEASONS = {"spring": 5, "summer": 8, "fall": 12, "autumn": 12, "winter": 12}
CURRENT_RE = re.compile(r"\b(current|present|now|today|ongoing)\b", re.I)


def parse_date(s):
    """Trả về (year, month, is_current) hoặc None. Chỉ có năm -> tháng 1."""
    s = (s or "").strip()
    if not s:
        return None
    if CURRENT_RE.search(s) and not re.search(r"(19|20)\d\d", s):
        return CURRENT_CUTOFF[0], CURRENT_CUTOFF[1], True
    m = re.search(r"((?:19|20)\d\d)-(\d{1,2})-\d{1,2}", s)  # 2014-05-01
    if m:
        return int(m.group(1)), int(m.group(2)), False
    m = re.search(r"(?<!\d)(\d{1,2})\s*[/\-.]\s*((?:19|20)\d\d)(?!\d)", s)  # 05/2014, 5-2014
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(2)), int(m.group(1)), False
    m = re.search(r"([A-Za-z]{3,9})\.?,?\s*((?:19|20)\d\d)", s)  # May 2014, December2014, Spring 2014
    if m:
        w = m.group(1).lower()
        mon = next((i for i, full in enumerate(MONTH_NAMES, 1) if full.startswith(w)), None) if len(w) >= 3 else None
        if mon is None:
            mon = SEASONS.get(w)
        if mon:
            return int(m.group(2)), mon, False
    m = re.search(r"(?<!\d)((?:19|20)\d\d)(?!\d)", s)
    if m:
        return int(m.group(1)), 1, False
    return None


def ym(d):
    return f"{d[0]:04d}-{d[1]:02d}" if d else None


def months_between(a, b):
    """Số tháng tính cả hai đầu (2015-01..2019-06 = 54, khớp ví dụ trong schema)."""
    return (b[0] - a[0]) * 12 + (b[1] - a[1]) + 1


def union_months(intervals):
    """Tổng số tháng của hợp các khoảng [start, end] (tránh cộng trùng các việc song song)."""
    pts = sorted((a[0] * 12 + a[1] - 1, b[0] * 12 + b[1] - 1) for a, b in intervals)
    total, cur = 0, None
    for s, e in pts:
        if cur is None or s > cur[1] + 1:
            if cur:
                total += cur[1] - cur[0] + 1
            cur = [s, e]
        else:
            cur[1] = max(cur[1], e)
    if cur:
        total += cur[1] - cur[0] + 1
    return total


# ---------------------------------------------------------------- bậc học
# Viết tắt: phân biệt hoa/thường (tránh "as", "ma" thường); chỉ áp dụng cho trường degree.
ABBR = [
    ("prof", r"\bJ\.?\s?D\b\.?|\bM\.?\s?D\b\.?|\bPharm\.?\s?D\b|\bD\.?D\.?S\b|\bD\.?V\.?M\b|\bD\.?P\.?T\b"),
    ("tien_si", r"\bPh\.?\s?D\b|\bPHD\b|\bEd\.?\s?D\b|\bPsy\.?\s?D\b|\bD\.?\s?Phil\b"),
    ("thac_si", r"\bM\.?\s?B\.?\s?A\b|\bM\.?\s?S\.?\s?c?\b\.?|\bM\.?\s?A\b\.?|\bM\.?\s?Ed\b|\bM\.?\s?Eng\b|\bMPA\b|\bMPH\b"
                r"|\bMSW\b|\bMFA\b|\bLL\.?\s?M\b|\bMCA\b|\bM\.?\s?Tech\b|\bMSN\b|\bMHA\b|\bMAcc\b|\bMSc\b"),
    ("dai_hoc", r"\bB\.?\s?S\.?\s?c?\b\.?|\bB\.?\s?A\b\.?|\bB\.?\s?B\.?\s?A\b|\bBSN\b|\bBFA\b|\bB\.?\s?Com\b|\bB\.?\s?Tech\b"
                r"|\bB\.?\s?E\b\.?|\bB\.?\s?Eng\b|\bB\.?S\.?B\.?A\b|\bBSEE\b|\bBSME\b|\bBAS\b|\bB\.?\s?Ed\b|\bBSW\b|\bLL\.?\s?B\b"),
    ("cao_dang", r"\bA\.?\s?A\.?\s?S\b\.?|\bA\.?\s?A\b\.?|\bA\.?\s?S\b\.?|\bADN\b|\bAOS\b"),
    ("thpt", r"\bGED\b|\bH\.?\s?S\.?\s?D\b|\bH\.?\s?S\.?\s+Diploma\b"),
]
WORDS = [
    ("prof", r"juris\s+doctor|doctor\s+of\s+(?:medicine|pharmacy|dental|veterinary|physical\s+therapy|chiropractic"
             r"|optometry|osteopathic|podiatr)"),
    ("tien_si", r"\bdoctor\s+of\s+philosophy|\bdoctorate\b|\bdoctoral\b|\bdoctor\s+of\s+\w+|\bph\.\s?d\b"),
    ("thac_si", r"\bmaster'?s?\b|\bmasters\b|\bm\.b\.a\b"),
    ("dai_hoc", r"\bbachelor'?s?\b|\bbachelors\b|\bbaccalaureate\b|\bundergraduate\s+degree\b|\bb\.s\.|\bb\.a\."),
    ("cao_dang", r"\bassociate'?s?\s+(?:degree|of|in)\b|\bassociates?'?\s*(?:degree)?\s*$|^\s*associates?'?\b"),
    ("trung_cap", r"\bvocational\b|\btrade\s+school\b"),
    ("thpt", r"\bhigh\s+school\b|\bg\.e\.d\b|\bgeneral\s+(?:equivalency|educational?)\s+(?:development|diploma)"
             r"|\bsecondary\s+school\b"),
]
ABBR_RE = [(lv, re.compile(p)) for lv, p in ABBR]
WORDS_RE = [(lv, re.compile(p, re.I)) for lv, p in WORDS]
IN_PROGRESS = re.compile(r"\b(in\s+progress|candidate|pursuing|expected|anticipated|currently\s+enrolled|coursework"
                         r"|course\s+work|some\s+college|no\s+degree|incomplete|ongoing|not\s+completed)\b", re.I)
PROF_LEVEL = "thac_si"  # tiến sĩ nghề nghiệp (JD, MD, PharmD...) ~ sau đại học, không phải tiến sĩ nghiên cứu


def edu_level(text, use_abbr=True):
    """Bậc học cao nhất suy ra từ chuỗi bằng cấp tiếng Anh; None nếu không nhận ra."""
    if not text:
        return None
    found = []
    t = text
    for lv, rx in ([*ABBR_RE] if use_abbr else []) + WORDS_RE:
        if rx.search(t):
            found.append(PROF_LEVEL if lv == "prof" else lv)
            if lv == "prof":  # tránh "Doctor of Pharmacy" bị khớp lại thành tien_si
                t = rx.sub(" ", t)
    return max(found, key=EDU_RANK.get) if found else None


# ---------------------------------------------------------------- kỹ năng / ngôn ngữ
SOFT = [
    ("communication", r"communicat"), ("leadership", r"\bleader"), ("teamwork", r"team\s?work|team\s+player|team[- ]oriented|collaborat"),
    ("time management", r"time[- ]management"), ("problem solving", r"problem[- ]solv"),
    ("attention to detail", r"detail[- ]oriented|attention\s+to\s+detail|meticulous"),
    ("organization", r"\borganized\b|organizational\s+skill|\borganization\s+skill|strong\s+organization"),
    ("interpersonal", r"interpersonal|people\s+skills|relationship[- ]building"),
    ("self-motivated", r"self[- ]?(?:starter|motivated|directed)|\bmotivated\b|proactive|\binitiative\b"),
    ("multitasking", r"multi[- ]?task"), ("adaptability", r"adaptab|\bflexib"), ("creativity", r"creativ"),
    ("critical thinking", r"critical\s+thinking|analytical\s+thinking"), ("decision making", r"decision[- ]making"),
    ("negotiation", r"negotiat"), ("presentation", r"presentation\s+skill|public\s+speaking"),
    ("work ethic", r"work\s+ethic|dependab|\breliab(?:le|ility)\b|punctual|hard[- ]?work"),
    ("professionalism", r"^professional(?:ism)?\b(?!\s+(?:development|services?|liability|engineer))"),
    ("results-oriented", r"results?[- ]oriented|goal[- ]oriented|results[- ]driven"),
    ("conflict resolution", r"conflict\s+resolution"),
]
SOFT_RE = [(name, re.compile(p, re.I)) for name, p in SOFT]
LANGS = ["english", "spanish", "french", "german", "italian", "portuguese", "chinese", "mandarin", "cantonese",
         "japanese", "korean", "vietnamese", "hindi", "urdu", "arabic", "russian", "tagalog", "filipino", "polish",
         "dutch", "greek", "hebrew", "turkish", "farsi", "persian", "bengali", "punjabi", "gujarati", "tamil",
         "telugu", "marathi", "swahili", "thai", "indonesian", "malay", "ukrainian", "romanian", "hungarian",
         "czech", "swedish", "norwegian", "danish", "finnish", "creole", "haitian creole", "american sign language",
         "sign language", "asl", "latin", "amharic", "somali", "armenian", "serbian", "croatian", "bosnian",
         "albanian", "nepali", "khmer", "lao", "burmese", "yoruba", "igbo", "hausa", "kannada", "malayalam"]
LANG_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, LANGS), key=len, reverse=True)) + r")\b", re.I)
LANG_CTX = re.compile(r"\b(bilingual|fluent|fluency|native|proficien|conversational|speak|language)", re.I)
LANG_NORM = {"asl": "american sign language", "filipino": "tagalog", "persian": "farsi", "mandarin": "chinese"}

SPLIT_ITEMS = re.compile(r"\s*(?:[,;•·●▪■◦|]|\s~\s|\s-\s|\*|\n)\s*")


def clean_item(x):
    x = norm_ws(x).strip(" .:-–—*•·\"'")
    x = re.sub(r"^(?:and|&)\s+", "", x, flags=re.I)
    if x.startswith("(") and ")" not in x:
        x = x[1:].strip()
    if x.endswith(")") and "(" not in x:
        x = x[:-1].strip()
    if x.count("(") > x.count(")"):
        x += ")"
    return x


def split_skill_items(texts):
    """Tách danh sách kỹ năng theo dấu phẩy/chấm phẩy/gạch đầu dòng; lọc bảo thủ (2-50 ký tự, <=5 từ)."""
    out = []
    for t in texts:
        for part in SPLIT_ITEMS.split(t):
            it = clean_item(part)
            if not (2 <= len(it) <= 50) or not re.search(r"[A-Za-z]", it):
                continue
            nw = len(it.split())
            if nw > 5 or (nw > 3 and part.strip().endswith(".")):
                continue
            if re.fullmatch(r"(?i)(skills?|highlights|qualifications|expert|advanced|intermediate|beginner|"
                            r"experience|total years|last used|none|n/a|select one|\d+\+?\s*(years?)?)", it):
                continue
            out.append(it)
    return out


# từ chung chung xuất hiện nhiều trong mục SKLL tự sinh của LiveCareer nhưng không phải kỹ năng
GENERIC_NOT_SKILL = {"clients", "client", "policies", "meetings", "processes", "materials", "progress", "director",
                     "managing", "managed", "functional", "phone", "market", "personnel", "strategic", "staff",
                     "detail", "fast", "focus", "will", "pass", "special", "mail", "money", "sound", "basis",
                     "approach", "goals", "skills", "excellent", "manager", "executive", "team", "teams", "customers",
                     "people", "products", "product", "services", "success", "receiving", "operations", "office"}
# viết tắt mơ hồ trong danh sách kỹ năng LiveCareer -> tên đầy đủ
RENAME_SKILL = {"excel": "microsoft excel", "word": "microsoft word", "outlook": "microsoft outlook",
                "access": "microsoft access", "powerpoint": "microsoft powerpoint", "ms office": "microsoft office"}


def classify_skills(items):
    tech, soft = [], []
    for it in items:
        low = it.lower()
        if low in RENAME_SKILL:
            tech.append(RENAME_SKILL[low])
            continue
        if low in GENERIC_NOT_SKILL:
            continue
        hits = [name for name, rx in SOFT_RE if rx.search(it)]
        if hits:
            soft.extend(hits)
        else:
            tech.append(it.lower())
    return dedup(tech), dedup(soft)


def dedup(xs):
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


# ---------------------------------------------------------------- tiêu đề CV
ACRONYMS = {"hr", "it", "bpo", "ceo", "cfo", "coo", "cto", "vp", "rn", "lpn", "cna", "qa", "qc", "us", "sql", "ui",
            "ux", "cad", "sap", "erp", "crm", "pr", "seo", "ii", "iii", "iv", "avp", "svp", "evp", "ar", "ap",
            "gm", "cpa", "pmp", "noc", "etl", "hvac", "ems", "emt", "esl", "k-12", "ap/ar", "sr.", "jr."}


def nice_title(s):
    s = norm_ws(s)
    if not s:
        return None
    out = []
    for w in s.split(" "):
        lw = w.lower()
        if lw in ACRONYMS:
            out.append(w.upper() if lw not in ("sr.", "jr.") else lw.capitalize())
        elif lw in ("of", "and", "for", "the", "in", "to", "at", "&") and out:
            out.append(lw)
        else:
            out.append(re.sub(r"[A-Za-z][a-z']*", lambda m: m.group(0)[:1].upper() + m.group(0)[1:], lw))
    return " ".join(out)


# ---------------------------------------------------------------- mục (section)
SECTION_TYPE = {"NAME": "title", "SUMM": "summary", "OBJC": "summary", "EXPR": "experience", "WRKH": "experience",
                "EXFU": "experience", "EEXP": "experience", "MILI": "experience", "EDUC": "education",
                "SKLL": "skills", "HILT": "skills", "TSKL": "skills", "CERT": "certifications",
                "LANG": "languages", "ACCM": "accomplishments", "AWAR": "accomplishments",
                "PRIN": "personal_info", "AFIL": "affiliations", "ADDI": "additional", "INTR": "interests"}
EXP_CODES = {"EXPR", "WRKH", "EXFU", "EEXP", "MILI"}
SKILL_CODES = {"SKLL", "HILT", "TSKL"}


def section_code(sec):
    m = re.match(r"SECTION_([A-Z]{4})", sec.get("id", ""))
    return m.group(1) if m else "OTHR"


def parse_resume(html, pii):
    """Parse một CV HTML. Trả về (record_fields, gold_fields, raw_text)."""
    soup = BeautifulSoup(html, "html.parser")
    sections = soup.find_all("div", id=re.compile(r"^SECTION_"))
    raw_parts, gold_sections, offset = [], [], 0
    title = None
    summary_parts, experience, education, skill_texts, certs, lang_texts = [], [], [], [], [], []
    gold_exp, gold_edu = [], []

    for order, sec in enumerate(sections):
        code = section_code(sec)
        stype = SECTION_TYPE.get(code, "other")
        hdr_el = sec.find(id=re.compile(r"^SECTNAME_"))
        header = norm_ws(hdr_el.get_text(" ")) if hdr_el else ""
        paragraphs = sec.find_all("div", class_="paragraph")

        if code == "NAME":
            nm = norm_ws(" ".join(norm_ws(e.get_text(" ")) for e in sec.find_all(id=re.compile(r"\d(FNAM|LNAM)\d+$"))))
            if not nm:
                nm = norm_ws(sec.get_text(" "))
            # tiêu đề LiveCareer là chức danh viết HOA; nếu không viết hoa có thể là họ tên thật -> che
            if nm and nm.upper() == nm and re.search(r"[A-Z]", nm):
                title = nice_title(nm)
                body = nm
            else:
                body = "[NAME]" if nm else ""
                pii["name_title_masked"] += bool(nm)
        elif code == "PRIN":
            body = "[PERSONAL_INFO_REMOVED]"
        elif re.match(r"(?i)references?\b", header):  # mục người tham chiếu: toàn họ tên + SĐT
            body = "[REFERENCES_REMOVED]"
            pii["references_section_removed"] += 1
        else:
            body_soup = BeautifulSoup(str(sec), "html.parser")
            h = body_soup.find(class_="heading")
            if h:
                h.decompose()
            body = block_text(body_soup)

        # --- trích trường có cấu trúc
        if stype == "summary":
            summary_parts.append(body)
        if code in EXP_CODES or (code not in ("EDUC",) and paragraphs and any(field(p, "JTIT") for p in paragraphs)):
            for p in paragraphs:
                jt, comp = field_text(p, "JTIT"), field_text(p, "COMP")
                sd_raw, ed_raw = field_text(p, "JSTD"), field_text(p, "EDDT")
                desc_el = field(p, "JDES")
                if not (jt or sd_raw or ed_raw or desc_el):
                    continue
                bullets = []
                if desc_el is not None:
                    lis = desc_el.find_all("li")
                    if lis:
                        bullets = [norm_ws(li.get_text(" ")) for li in lis]
                    else:
                        bullets = [ln.lstrip("•").strip() for ln in block_text(desc_el).split("\n")]
                bullets = [b for b in bullets if len(b) > 1]
                sd, ed = parse_date(sd_raw), parse_date(ed_raw)
                months = months_between(sd, ed) if sd and ed and (ed[:2] >= sd[:2]) else None
                company = None if (not comp or comp.lower() in ("company name", "company")) else comp
                if company is not None:
                    pii["company_unmasked_nulled"] += 1
                    company = None  # tên công ty không được che trong nguồn -> coi là rò rỉ, bỏ (không tự bịa)
                experience.append({"title": jt or None, "company": company, "start": ym(sd), "end": ym(ed),
                                   "months": months, "is_current": bool(ed and ed[2]), "bullets": bullets,
                                   "_interval": (sd, ed) if months else None})
                gold_exp.append({"section": code, "title": jt or None, "start_raw": sd_raw or None,
                                 "end_raw": ed_raw or None, "start": ym(sd), "end": ym(ed)})
        if code == "EDUC":
            for p in paragraphs:
                deg_raw = field_text(p, "DGRE")
                if deg_raw.lower() in ("select one",):
                    deg_raw = ""
                major = field_text(p, "STUY") or None
                inst = field_text(p, "SCHO") or None
                yr_raw = field_text(p, "GRYR")
                ptext = norm_ws(p.get_text(" "))
                if not (deg_raw or major or inst or ptext):
                    continue
                level = edu_level(deg_raw) if deg_raw else None
                level_src = "degree" if level else None
                if level is None:  # dự phòng: chỉ dùng mẫu chữ (không viết tắt) trên toàn đoạn
                    level = edu_level(ptext, use_abbr=False)
                    level_src = "paragraph" if level else None
                if level is None and inst and re.search(r"high\s+school", inst, re.I):
                    level, level_src = "thpt", "institution"
                if major is None and deg_raw:
                    m = re.search(r"\b(?:in|:)\s+([A-Z][\w&,/ \-]{2,60})$", deg_raw)
                    if m:
                        major = m.group(1).strip()
                year = None
                for src in (yr_raw, deg_raw):
                    ys = [int(y) for y in re.findall(r"(?<!\d)((?:19[5-9]|20[0-2])\d)(?!\d)", src or "")]
                    ys = [y for y in ys if y <= CURRENT_CUTOFF[0] + 6]
                    if ys:
                        year = max(ys)
                        break
                in_prog = bool(IN_PROGRESS.search(deg_raw or ptext) or CURRENT_RE.search(yr_raw or "")
                               or (year is not None and (year, 12) > CURRENT_CUTOFF and year > CURRENT_CUTOFF[0]))
                if not (deg_raw or major or inst or level or year):
                    continue  # đoạn chỉ có "City, State" hoặc rỗng
                education.append({"degree": deg_raw or None, "level": level, "major": major,
                                  "institution": inst, "year": year, "in_progress": in_prog})
                gold_edu.append({"degree_raw": deg_raw or None, "level": level, "level_source": level_src,
                                 "major": major, "year_raw": yr_raw or None, "year": year})
        if code in SKILL_CODES and body not in ("[REFERENCES_REMOVED]",):
            named = sec.find_all(id=re.compile(r"\dSKIL\d+$"))  # bảng TSKL: chỉ lấy tên kỹ năng
            if named:
                skill_texts.extend(norm_ws(e.get_text(" ")) for e in named)
            else:
                skill_texts.append(body)
        if stype == "certifications":
            certs.extend(body.split("\n"))
        if stype == "languages":
            lang_texts.append(body)

        text_block = "\n".join(x for x in ([header] if header else []) + ([body] if body else []))
        if text_block:
            start = offset
            raw_parts.append(text_block)
            offset += len(text_block) + 2  # "\n\n" giữa các mục
            gold_sections.append({"order": order, "code": code, "type": stype, "header": header or None,
                                  "start_char": start, "end_char": start + len(text_block)})

    raw_text = "\n\n".join(raw_parts)

    # ngôn ngữ: mục LANG (mọi tên ngôn ngữ) + câu có ngữ cảnh "bilingual/fluent/..." ở phần còn lại
    langs = []
    for t in lang_texts:
        langs += [m.group(1).lower() for m in LANG_RE.finditer(t)]
    for ln in raw_text.split("\n"):
        if LANG_CTX.search(ln):
            for m in LANG_RE.finditer(ln):
                w = m.group(1)
                if w == "ASL" or w.lower() != "asl":
                    langs.append(w.lower())
    langs = dedup(LANG_NORM.get(x, x) for x in langs)

    items = split_skill_items(skill_texts)
    tech, soft = classify_skills(items)
    certs = dedup(c for c in (clean_item(x.lstrip("•")) for x in certs) if 3 <= len(c) <= 150)

    intervals = [e.pop("_interval") for e in experience]
    intervals = [iv for iv in intervals if iv]
    total = union_months([(a, b) for a, b in intervals]) if intervals else 0

    done = [e["level"] for e in education if e["level"] and not e["in_progress"]]
    edu_lvl = max(done, key=EDU_RANK.get) if done else "khong_yeu_cau"

    rec = {"title": title, "summary": norm_ws(" ".join(summary_parts)) or None,
           "technical_skills": tech, "soft_skills": soft, "languages": langs,
           "education": education, "education_level": edu_lvl, "experience": experience,
           "total_experience_months": total, "certifications": certs}
    gold = {"title": title, "sections": gold_sections, "experience": gold_exp, "education": gold_edu}
    return rec, gold, raw_text


def mask_record(rec, pii):
    """Che PII trong mọi chuỗi của bản ghi (đệ quy)."""
    if isinstance(rec, str):
        return mask_pii(rec, pii)
    if isinstance(rec, list):
        return [mask_record(x, pii) for x in rec]
    if isinstance(rec, dict):
        return {k: mask_record(v, pii) for k, v in rec.items()}
    return rec


# ---------------------------------------------------------------- trùng lặp
def shingles(text, n=SHINGLE_N):
    toks = re.findall(r"[a-z0-9]+", text.lower())
    return {hash_tok(" ".join(toks[i:i + n])) for i in range(max(1, len(toks) - n + 1))} if toks else set()


def hash_tok(s):
    return int.from_bytes(hashlib.md5(s.encode("utf-8")).digest()[:8], "little")


def near_dup_pairs(texts, thr):
    """Jaccard 5-gram từ cho mọi cặp bằng tích ma trận thưa (n nhỏ nên tính đủ, không cần MinHash)."""
    sets = [shingles(t) for t in texts]
    vocab = {}
    rows, cols = [], []
    for i, s in enumerate(sets):
        for h in s:
            rows.append(i)
            cols.append(vocab.setdefault(h, len(vocab)))
    X = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, cols)), shape=(len(sets), len(vocab)))
    inter = (X @ X.T).tocoo()
    size = np.array([len(s) for s in sets], dtype=np.float32)
    out = []
    for i, j, v in zip(inter.row, inter.col, inter.data):
        if i < j:
            jac = v / (size[i] + size[j] - v)
            if jac > thr:
                out.append((int(i), int(j), float(jac)))
    return out


class DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[max(a, b)] = min(a, b)


# ---------------------------------------------------------------- main
def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=str(REPO / DS_REL / "Resume/Resume.csv"))
    ap.add_argument("--pdf-root", default=str(REPO / DS_REL / "data/data"))
    ap.add_argument("--mapping", default=str(REPO / "scripts/data/mappings/livecareer_to_vj.json"))
    ap.add_argument("--out-cv", default=str(REPO / "data/processed/cv/livecareer.jsonl"))
    ap.add_argument("--out-dir", default=str(REPO / "data/processed/livecareer"))
    a = ap.parse_args()

    mapping = json.loads(Path(a.mapping).read_text(encoding="utf-8"))["mapping"]
    df = pd.read_csv(a.csv, dtype={"ID": "int64"}).sort_values("ID", kind="stable").reset_index(drop=True)
    n_in = len(df)
    missing_map = sorted(set(df.Category) - set(mapping))
    if missing_map:
        raise SystemExit(f"Thiếu ánh xạ ngành cho: {missing_map}")

    pii = Counter()
    ftfy_changed = {"html": 0, "resume_str": 0}
    rows = []
    for r in df.itertuples(index=False):
        html_fixed = fix_text(r.Resume_html, unescape_html=False)
        ftfy_changed["html"] += html_fixed != r.Resume_html
        rs = r.Resume_str if isinstance(r.Resume_str, str) else ""
        ftfy_changed["resume_str"] += fix_text(rs) != rs
        rec, gold, raw = parse_resume(html_fixed, pii)
        raw = mask_pii(raw, pii)
        rec = mask_record(rec, pii)
        gold = mask_record(gold, Counter())
        rows.append({"ID": int(r.ID), "cat": r.Category, "rec": rec, "gold": gold, "raw": raw,
                     "n_words": len(raw.split()), "n_words_resume_str": len(rs.split())})

    # ---- lọc: quá ngắn -> trùng tuyệt đối -> gần trùng
    drops = {}
    for i, x in enumerate(rows):
        if x["n_words"] < MIN_WORDS:
            drops[i] = ("too_short", None)
    alive = [i for i in range(len(rows)) if i not in drops]
    seen = {}
    for i in alive:
        key = hashlib.md5(norm_ws(rows[i]["raw"]).lower().encode("utf-8")).hexdigest()
        if key in seen:
            drops[i] = ("exact_duplicate", rows[seen[key]]["ID"])
        else:
            seen[key] = i
    alive = [i for i in range(len(rows)) if i not in drops]
    pairs = near_dup_pairs([rows[i]["raw"] for i in alive], NEAR_DUP_JACCARD)
    dsu = DSU(len(alive))
    for i, j, _ in pairs:
        dsu.union(i, j)
    clusters = defaultdict(list)
    for k in range(len(alive)):
        clusters[dsu.find(k)].append(alive[k])
    dup_clusters = []
    for members in clusters.values():
        if len(members) > 1:
            members.sort(key=lambda i: rows[i]["ID"])  # giữ ID nhỏ nhất
            cats = sorted({rows[i]["cat"] for i in members})
            dup_clusters.append({"keep_id": rows[members[0]]["ID"], "drop_ids": [rows[i]["ID"] for i in members[1:]],
                                 "categories": cats, "label_conflict": len(cats) > 1})
            for i in members[1:]:
                drops[i] = ("near_duplicate", rows[members[0]]["ID"])
    # các cặp trùng tuyệt đối cũng ghi nhận xung đột nhãn
    exact_conflicts = sum(1 for i, (rsn, ref) in drops.items() if rsn == "exact_duplicate"
                          and rows[i]["cat"] != next(x["cat"] for x in rows if x["ID"] == ref))

    kept = [i for i in range(len(rows)) if i not in drops]

    # ---- chia tập 80/10/10 phân tầng theo category_src
    ids = np.array(kept)
    cats = np.array([rows[i]["cat"] for i in kept])
    tr, tmp = train_test_split(ids, test_size=0.2, stratify=cats, random_state=SEED)
    tmp_cats = np.array([rows[i]["cat"] for i in tmp])
    va, te = train_test_split(tmp, test_size=0.5, stratify=tmp_cats, random_state=SEED)
    split_of = {**{int(i): "train" for i in tr}, **{int(i): "val" for i in va}, **{int(i): "test" for i in te}}

    # ---- ghi
    out_cv, out_dir = Path(a.out_cv), Path(a.out_dir)
    out_cv.parent.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_root = Path(a.pdf_root)
    st = Counter()
    edu_dist, exp_months, per_cat_split = Counter(), [], defaultdict(Counter)
    n_pdf_missing = 0
    with open(out_cv, "w", encoding="utf-8", newline="\n") as fc, \
            open(out_dir / "parse_gold.jsonl", "w", encoding="utf-8", newline="\n") as fg:
        for i in kept:
            x = rows[i]
            pdf = pdf_root / x["cat"] / f"{x['ID']}.pdf"
            if pdf.is_file():
                try:
                    fpath = pdf.resolve().relative_to(REPO).as_posix()
                except ValueError:
                    fpath = pdf.as_posix()
            else:
                fpath = None
                n_pdf_missing += 1
            cv_id = f"lc_{x['ID']:08d}"
            rec = x["rec"]
            out = {"cv_id": cv_id, "source": "livecareer", "lang": "en", "category_src": x["cat"],
                   "category_vj": mapping[x["cat"]]["category_vj"], **rec, "raw_text": x["raw"],
                   "file_path": fpath, "split": split_of[i]}
            # đúng thứ tự khoá như schema
            order = ["cv_id", "source", "lang", "category_src", "category_vj", "title", "summary", "technical_skills",
                     "soft_skills", "languages", "education", "education_level", "experience",
                     "total_experience_months", "certifications", "raw_text", "file_path", "split"]
            out = {k: out[k] for k in order}
            fc.write(json.dumps(out, ensure_ascii=False) + "\n")
            g = {"cv_id": cv_id, "file_path": fpath, "category_src": x["cat"], "split": split_of[i], **x["gold"],
                 "raw_text_len": len(x["raw"])}
            fg.write(json.dumps(g, ensure_ascii=False) + "\n")

            # thống kê
            per_cat_split[x["cat"]][split_of[i]] += 1
            edu_dist[rec["education_level"]] += 1
            exp_months.append(rec["total_experience_months"])
            st["title"] += rec["title"] is not None
            st["summary"] += rec["summary"] is not None
            st["experience"] += bool(rec["experience"])
            st["experience_with_dates"] += any(e["months"] for e in rec["experience"])
            st["education"] += bool(rec["education"])
            st["education_level_known"] += rec["education_level"] != "khong_yeu_cau"
            st["technical_skills"] += bool(rec["technical_skills"])
            st["soft_skills"] += bool(rec["soft_skills"])
            st["languages"] += bool(rec["languages"])
            st["certifications"] += bool(rec["certifications"])
            st["n_exp_entries"] += len(rec["experience"])
            st["n_exp_entries_company_null"] += sum(e["company"] is None for e in rec["experience"])
            st["n_exp_entries_current"] += sum(e["is_current"] for e in rec["experience"])
            st["n_exp_entries_no_months"] += sum(e["months"] is None for e in rec["experience"])
            st["n_edu_entries"] += len(rec["education"])
            st["n_edu_entries_level_known"] += sum(e["level"] is not None for e in rec["education"])

    pd.DataFrame([{"ID": rows[i]["ID"], "category_src": rows[i]["cat"], "reason": rsn, "duplicate_of_ID": ref,
                   "n_words": rows[i]["n_words"]} for i, (rsn, ref) in sorted(drops.items())]
                 ).to_csv(out_dir / "dropped.csv", index=False, encoding="utf-8")

    n = len(kept)
    em = np.array(exp_months)
    bins = [0, 1, 12, 36, 60, 120, 240, 10 ** 6]
    labels = ["0", "1-11", "12-35", "36-59", "60-119", "120-239", "240+"]
    hist = Counter(pd.cut(em, bins=bins, labels=labels, right=False).astype(str))
    stats = {
        "source": "livecareer (Kaggle snehaanbhawal/resume-dataset, CC0 theo khai báo, cào từ livecareer.com)",
        "input_rows": n_in, "output_rows": n,
        "params": {"seed": SEED, "min_words": MIN_WORDS, "near_dup_jaccard_gt": NEAR_DUP_JACCARD,
                   "shingle": f"{SHINGLE_N}-gram từ", "current_cutoff": f"{CURRENT_CUTOFF[0]}-{CURRENT_CUTOFF[1]:02d}",
                   "months_convention": "tính cả hai đầu (inclusive); total = hợp các khoảng (không cộng trùng)"},
        "dropped": dict(Counter(r for r, _ in drops.values())),
        "duplicate_clusters": dup_clusters,
        "duplicate_label_conflicts": {"near": sum(c["label_conflict"] for c in dup_clusters), "exact": exact_conflicts},
        "ftfy_changed_rows": ftfy_changed,
        "pii_masked": dict(pii),
        "pdf_missing": n_pdf_missing,
        "per_category": {c: {"total": sum(v.values()), **dict(sorted(v.items()))} for c, v in sorted(per_cat_split.items())},
        "per_split": dict(Counter(split_of.values())),
        "per_category_vj": dict(Counter(mapping[rows[i]["cat"]]["category_vj"] for i in kept).most_common()),
        "field_coverage_pct": {k: pct(st[k], n) for k in ["title", "summary", "experience", "experience_with_dates",
                                                         "education", "education_level_known", "technical_skills",
                                                         "soft_skills", "languages", "certifications"]},
        "experience_entries": {"total": st["n_exp_entries"], "company_null": st["n_exp_entries_company_null"],
                               "is_current": st["n_exp_entries_current"], "months_null": st["n_exp_entries_no_months"]},
        "education_entries": {"total": st["n_edu_entries"], "level_known": st["n_edu_entries_level_known"]},
        "education_level_dist": {k: edu_dist.get(k, 0) for k in EDU_LEVELS},
        "total_experience_months": {"mean": round(float(em.mean()), 1), "median": float(np.median(em)),
                                    "p90": float(np.percentile(em, 90)), "max": int(em.max()),
                                    "zero": int((em == 0).sum()), "hist": {k: hist.get(k, 0) for k in labels}},
        "raw_text_words": {"mean": round(float(np.mean([rows[i]["n_words"] for i in kept])), 1),
                           "min": int(min(rows[i]["n_words"] for i in kept)),
                           "max": int(max(rows[i]["n_words"] for i in kept))},
    }
    (out_dir / "livecareer_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đầu vào {n_in} dòng -> giữ {n} CV; loại: {stats['dropped']}")
    print(f"Split: {stats['per_split']}; thiếu PDF: {n_pdf_missing}")
    print(f"Độ phủ trường (%): {stats['field_coverage_pct']}")
    print(f"Bậc học: {stats['education_level_dist']}")
    print(f"PII đã che: {stats['pii_masked']}")
    print("Đã ghi:", out_cv, out_dir / "parse_gold.jsonl", out_dir / "livecareer_stats.json", out_dir / "dropped.csv")


if __name__ == "__main__":
    main()
