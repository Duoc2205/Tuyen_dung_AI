"""Việc làm từ nguồn ngoài: lấy tin từ các trang việc làm có API công khai, đồng bộ theo lịch, gợi ý bằng thuật toán sẵn có.

Gộp hai hướng GVHD góp ý (28/12/2026), không dùng LLM:
  1. Theo lịch: mỗi ngày vào các giờ cố định (EXTERNAL_SYNC_HOURS, giờ Việt Nam) lấy một lượt tin mới của từng nguồn.
  2. Tự tìm theo CV: thêm từ khóa là kỹ năng và nhóm ngành phổ biến trong CV của ứng viên trên hệ thống — đếm gộp theo
     ứng viên, chỉ dùng mục có ở ít nhất EXTERNAL_MIN_CANDIDATES người, nên không gửi ra ngoài thứ gì gắn với một CV riêng.
Tin lấy về được mã hóa vector, gán nhóm ngành (ánh xạ danh mục gốc của nguồn; không ánh xạ được thì kNN như CV), gán lĩnh
vực con (tdai.taxonomy), rồi đi chung luồng gợi ý việc làm: mức phù hợp với từng CV tính bằng score_cv_job như mọi tin khác,
nhưng chỉ gợi ý / báo cho CV có nhóm ngành của tin trong top-3 nhóm ngành gợi ý (recommend.industry_ok).
Ứng viên có tin mới đủ điểm nhận MỘT thông báo gộp mỗi lượt.
Ngoài ra ứng viên tự bấm "Tìm thêm việc" cho một CV (search_for_cv): chỉ gửi tối đa 3 từ khóa — nhóm ngành gợi ý + tên kỹ
năng có trong từ điển (cv_queries) — không gửi văn bản CV hay thông tin cá nhân; chỉ hiện tin cùng nhóm ngành với CV; giới hạn
số lượt mỗi ngày (EXTERNAL_CV_SEARCH_DAILY).

Chọn nguồn theo điều kiện sử dụng: API công khai cho phép hiển thị lại tin kèm ghi nguồn, nút ứng tuyển dẫn về trang gốc.
vLance.vn chặn truy cập tự động (Cloudflare) nên không dùng — không vượt cơ chế chặn của trang nào.
Remotive khuyên gọi tối đa 4 lần/ngày -> mỗi lượt gọi 1 lần, hai lượt cách nhau >= 6 giờ (kể cả khi quản trị bấm đồng bộ).
Himalayas (điều khoản API mục 113): được hiển thị trên trang của mình, ghi rõ nguồn kèm link, nút ứng tuyển dùng đúng
applicationLink, gỡ tin khi hết hạn (deadline = expiryDate -> tự đóng), không chuyển tin cho bên thứ ba (không xuất feed hay
dữ liệu cấu trúc JobPosting).
"""
import hashlib
import html
import logging
import re
import threading
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select, update

from tdai.taxonomy import subcategory

from ..config import settings
from ..models import CV, EXTERNAL_SOURCES, Job, ParseStatus, Role, SourceSync, User
from .automation import VN

log = logging.getLogger(__name__)

SOURCES = {
    "freelancer": {"name": "Freelancer.com", "url": "https://www.freelancer.com", "min_gap_h": 0, "queries": True},
    "jobicy": {"name": "Jobicy", "url": "https://jobicy.com", "min_gap_h": 0, "queries": True},
    "remotive": {"name": "Remotive", "url": "https://remotive.com", "min_gap_h": 6, "queries": False},
    # chỉ lấy tin nhận ứng viên ở Việt Nam (country=VN); nguồn cache kết quả tìm kiếm ~4 giờ -> hai lượt cách nhau >= 2 giờ
    "himalayas": {"name": "Himalayas", "url": "https://himalayas.app", "min_gap_h": 2, "queries": True},
}
EXTERNAL = EXTERNAL_SOURCES
assert set(SOURCES) == set(EXTERNAL)
UA = "TuyenDungAI-sync/1.0"
TIMEOUT = httpx.Timeout(30.0)

IT, SALES, MKT = "công_nghệ_thông_tin_kỹ_thuật_số", "kinh_doanh_bán_hàng_chăm_sóc_khách_hàng", "marketing_truyền_thông_quảng_cáo_nội_dung"
FIN, HR, MFG = "tài_chính_kế_toán_ngân_hàng_bảo_hiểm", "nhân_sự_hành_chính_pháp_chế_tư_vấn", "sản_xuất_lao_động_phổ_thông_cơ_khí"
DES, CON = "thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí", "xây_dựng_kiến_trúc_bất_động_sản"
HOS, LOG, ELE = "du_lịch_nhà_hàng_khách_sạn_dịch_vụ", "logistics_vận_tải_chuỗi_cung_ứng", "kỹ_thuật_điện_điện_tử_viễn_thông"
EDU, MED = "giáo_dục_đào_tạo_nghiên_cứu", "y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học"
LANG, AGR = "ngôn_ngữ_dịch_thuật", "nông_nghiệp_năng_lượng_môi_trường"

# danh mục gốc (chữ thường) -> nhóm ngành; danh mục mơ hồ ("Engineering & Science", "Operations"...) để kNN quyết định
CATEGORY_MAP = {
    # Freelancer.com
    "websites, it & software": IT, "mobile phones & computing": IT, "artificial intelligence": IT, "writing & content": MKT,
    "sales & marketing": MKT, "design, media & architecture": DES, "data entry & admin": HR, "translation & languages": LANG,
    "education": EDU, "product sourcing & manufacturing": MFG, "freight, shipping & transportation": LOG, "telecommunications": ELE,
    # Remotive
    "software development": IT, "information technology": IT, "data and analytics": IT, "devops": IT, "quality assurance": IT,
    "product management": IT, "project management": IT, "customer service": SALES, "sales": SALES, "account management": SALES,
    "business development": SALES, "marketing": MKT, "communications": MKT, "writing": MKT, "finance": FIN,
    "human resources": HR, "legal": HR, "compliance": HR, "strategy": HR, "design": DES, "medical": MED, "teaching": EDU,
    "research": EDU, "travel and hospitality": HOS, "supply chain": LOG,
    # Jobicy
    "software engineering": IT, "devops & infrastructure": IT, "cybersecurity": IT, "technical support": IT,
    "data science & analytics": IT, "project & program management": IT, "customer support & success": SALES,
    "marketing & sales": MKT, "seo": MKT, "content & editorial": MKT, "creative & design": DES, "hr & recruiting": HR,
    "legal & compliance": HR, "accounting & finance": FIN, "finance & accounting": FIN, "education & training": EDU,
    "healthcare": MED,
    # Himalayas (parentCategories)
    "developer": IT, "data science": IT, "it": IT, "product": IT, "content creator": MKT, "growth": MKT,
    "accounting": FIN, "education": EDU, "medical": MED, "translation": LANG, "logistics": LOG,
}
# nhóm ngành phổ biến trong CV -> từ khóa tiếng Anh để tìm ở nguồn ngoài (hướng 2; CV ngành này thường ghi kỹ năng tiếng Việt)
CATEGORY_QUERY = {IT: "software", SALES: "sales", MKT: "marketing", FIN: "accounting", HR: "recruitment", MFG: "manufacturing",
                  DES: "graphic design", CON: "architecture", HOS: "travel", LOG: "logistics", ELE: "electronics",
                  EDU: "tutoring", MED: "medical", LANG: "translation", AGR: "environmental"}
SKILL_RX = re.compile(r"^[a-z0-9][a-z0-9 .+#/-]{1,24}$")  # chỉ kỹ năng viết bằng chữ Latin không dấu (nguồn ngoài là tiếng Anh)
GENERIC = {"english", "excel", "word", "office", "ms office", "microsoft office", "powerpoint", "internet", "email", "teamwork",
           "communication", "it", "ai", "microsoft excel", "microsoft word", "microsoft powerpoint", "microsoft outlook", "outlook",
           "ms excel", "ms word", "ms powerpoint", "budget", "management", "training", "reporting", "scheduling", "research",
           "microsoft office suite", "ms office suite", "office suite", "documentation", "windows", "computer", "ad", "adobe",
           "fast", "nghe"}  # fast: tên phần mềm kế toán nhưng trùng từ tiếng Anh; nghe: tiếng Việt mất dấu


# ---------------- chuẩn hóa tin của từng nguồn -> dict theo cột của bảng jobs ----------------
def _text(h: str | None, limit: int = 6000) -> str:
    """HTML -> văn bản (giữ xuống dòng của đoạn/mục liệt kê)."""
    if not h:
        return ""
    s = re.sub(r"(?i)<\s*li[^>]*>", "\n• ", h)
    s = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|/ul|/ol)\s*/?>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    s = re.sub(r"[ \t\xa0]+", " ", s)
    s = re.sub(r"•\s+", "• ", s)  # <li>\n<p>…</p> -> dấu mục và nội dung trên cùng một dòng
    return re.sub(r"\s*\n\s*(\n\s*)*", lambda m: "\n\n" if m.group(1) else "\n", s).strip()[:limit]


EXP_RX = re.compile(r"(?<!\d)(\d{1,2})\s*\+?\s*(?:(?:-|–|to)\s*\d{1,2}\s*)?(?:years?|yrs?)\b", re.I)


def _exp_months(text: str) -> int:
    m = EXP_RX.search(text or "")
    return min(int(m.group(1)), 20) * 12 if m else 0


def _num(x) -> str:
    return f"{x:,.0f}".replace(",", ".")


def _pay(lo, hi, cur: str, unit: str) -> str | None:
    if not (lo or hi):
        return None
    amount = f"{_num(lo)}–{_num(hi)}" if lo and hi and lo != hi else _num(lo or hi)
    return f"{amount} {cur} / {unit}".replace("  ", " ")[:120]


def _remote(geo: str | None) -> str:
    geo = html.unescape((geo or "").strip())
    return "Từ xa" + (f" · {geo}" if geo and geo.lower() not in ("anywhere", "worldwide", "remote") else "")


def _dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


LINK_RX = re.compile(r"https?://|www\.", re.I)  # dự án lấy đường link làm tiêu đề: thường là tin rác


def norm_freelancer(p: dict) -> dict | None:
    if (p.get("status") != "active" or p.get("nonpublic") or p.get("deleted") or p.get("local")
            or p.get("language") not in ("en", "vi") or not p.get("seo_url") or LINK_RX.search(p.get("title") or "")):
        return None
    jobs = p.get("jobs") or []
    cats = Counter(j["category"]["name"] for j in jobs if j.get("category"))
    b = p.get("budget") or {}
    sub = p.get("time_submitted") or p.get("submitdate")
    posted = datetime.fromtimestamp(sub, timezone.utc) if sub else None
    desc = _text(p.get("description") or p.get("preview_description"))
    return {"source": "freelancer", "source_id": f"freelancer:{p['id']}",
            "external_url": f"https://www.freelancer.com/projects/{p['seo_url']}", "title": html.unescape(p["title"]),
            "description": desc, "skills": [j["name"] for j in jobs if j.get("name")][:15], "work_type": "freelance",
            "source_category": cats.most_common(1)[0][0] if cats else None, "org_name": None, "location": "Từ xa",
            "pay_text": _pay(b.get("minimum"), b.get("maximum"), (p.get("currency") or {}).get("code", ""),
                             "giờ" if p.get("type") == "hourly" else "dự án"),
            "deadline": (posted + timedelta(days=int(p.get("bidperiod") or 7))).date() if posted else None,
            "posted_at": posted}


JOBICY_TYPE = {"full-time": "full_time", "part-time": "part_time", "contract": "freelance", "freelance": "freelance",
               "internship": "internship", "temporary": "part_time"}
PERIOD = {"hourly": "giờ", "daily": "ngày", "weekly": "tuần", "monthly": "tháng", "yearly": "năm", "annual": "năm"}


def norm_jobicy(j: dict) -> dict | None:
    if not j.get("url") or not j.get("jobTitle"):
        return None
    lo, hi = j.get("salaryMin") or j.get("annualSalaryMin"), j.get("salaryMax") or j.get("annualSalaryMax")
    ind = [html.unescape(x) for x in j.get("jobIndustry") or []]
    exp = _dt(j.get("expiryDate"))
    return {"source": "jobicy", "source_id": f"jobicy:{j['id']}", "external_url": j["url"], "title": html.unescape(j["jobTitle"]),
            "description": _text(j.get("jobDescription") or j.get("jobExcerpt")), "skills": [],
            "work_type": next((JOBICY_TYPE[t] for t in j.get("jobTypeSlugs") or [] if t in JOBICY_TYPE), "full_time"),
            "source_category": ind[0] if ind else None, "org_name": html.unescape(j.get("companyName") or "") or None,
            "location": _remote(j.get("jobGeo")),
            "pay_text": _pay(lo, hi, j.get("salaryCurrency") or "", PERIOD.get(j.get("salaryPeriod") or "yearly", "năm")),
            "deadline": exp.date() if exp else None, "posted_at": _dt(j.get("pubDate"))}


REMOTIVE_TYPE = {"full_time": "full_time", "part_time": "part_time", "contract": "freelance", "freelance": "freelance",
                 "internship": "internship"}


def norm_remotive(j: dict) -> dict | None:
    if not j.get("url") or not j.get("title"):
        return None
    return {"source": "remotive", "source_id": f"remotive:{j['id']}", "external_url": j["url"], "title": html.unescape(j["title"]),
            "description": _text(j.get("description")), "skills": [t for t in j.get("tags") or [] if 1 < len(t) <= 40][:15],
            "work_type": REMOTIVE_TYPE.get(j.get("job_type") or "", "full_time"), "source_category": j.get("category"),
            "org_name": j.get("company_name") or None, "location": _remote(j.get("candidate_required_location")),
            "pay_text": (j.get("salary") or "").strip()[:120] or None, "deadline": None, "posted_at": _dt(j.get("publication_date"))}


HIMALAYAS_TYPE = {"Full Time": "full_time", "Part Time": "part_time", "Temporary": "part_time", "Contractor": "freelance",
                  "Intern": "internship", "Other": "full_time"}  # Volunteer: không phải việc có trả công -> bỏ
VI_RX = re.compile(r"[ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.I)  # chữ chỉ tiếng Việt có (không â ê ô của tiếng Pháp)
EN_STOP = {"the", "and", "to", "of", "you", "with", "for", "in", "our", "we", "is", "a", "are", "will", "your", "on", "as", "be"}


def _lang_ok(text: str) -> bool:
    """Chỉ giữ tin tiếng Việt hoặc tiếng Anh (bộ chấm điểm, kNN, từ điển kỹ năng làm cho hai ngôn ngữ này): >= 3 chữ riêng của
    tiếng Việt, hoặc từ chức năng tiếng Anh chiếm >= 8% số từ."""
    if len(VI_RX.findall(text)) >= 3:
        return True
    words = re.findall(r"[a-zà-ÿ]+", text.lower())[:400]
    return bool(words) and sum(w in EN_STOP for w in words) / len(words) >= 0.08


def norm_himalayas(j: dict) -> dict | None:
    link, typ = j.get("applicationLink"), HIMALAYAS_TYPE.get(j.get("employmentType") or "")
    desc = _text(j.get("description"))
    if not link or len(link) > 500 or not j.get("title") or not typ or not _lang_ok(f"{j['title']}\n{desc}"):
        return None
    cats = [*(j.get("parentCategories") or []), *(j.get("categories") or [])]
    where = j.get("locationRestrictions") or []
    ts = lambda x: datetime.fromtimestamp(x, timezone.utc) if x else None  # noqa: E731 — nguồn trả giây Unix
    exp = ts(j.get("expiryDate"))
    return {"source": "himalayas", "source_id": "himalayas:" + hashlib.sha1((j.get("guid") or link).encode()).hexdigest()[:24],
            "external_url": link,  # điều khoản nguồn: nút ứng tuyển dùng đúng applicationLink, không thay bằng link khác
            "title": html.unescape(j["title"]), "description": desc, "skills": [], "work_type": typ,
            "source_category": cats[0].replace("-", " ") if cats else None, "org_name": j.get("companyName") or None,
            "location": "Từ xa" + (" · nhận ứng viên ở Việt Nam" if where else ""),
            "pay_text": _pay(j.get("minSalary"), j.get("maxSalary"), j.get("currency") or "",
                             PERIOD.get(j.get("salaryPeriod") or "annual", "năm")),
            "deadline": exp.date() if exp else None, "posted_at": ts(j.get("pubDate"))}


# ---------------- gọi API: mỗi hàm lấy MỘT trang kết quả cho một từ khóa (None = lượt chung, tin mới nhất) ----------------
def page_freelancer(client: httpx.Client, q: str | None) -> list[dict]:
    """Lượt chung: 100 dự án mới nhất + dự án của khách ở Việt Nam (countries[]=vn, có cả dự án viết tiếng Việt — các trang
    freelance trong nước như vLance không có API công khai). Từ khóa: 30 dự án phù hợp nhất."""
    url, base = "https://www.freelancer.com/api/projects/0.1/projects/active/", {"job_details": "true", "full_description": "true",
                                                                                "compact": "true"}
    out = []
    for params in ([{"limit": 30, "query": q}] if q else [{"limit": 100}, {"limit": 50, "countries[]": "vn"}]):
        if out:
            time.sleep(1)
        r = client.get(url, params={**base, **params})
        r.raise_for_status()
        out += r.json()["result"]["projects"]
    return out


def page_jobicy(client: httpx.Client, q: str | None) -> list[dict]:
    r = client.get("https://jobicy.com/api/jobs", params={"count": 20, "tag": q} if q else {"count": 50})
    r.raise_for_status()
    return r.json().get("jobs") or []


def page_remotive(client: httpx.Client, q: str | None) -> list[dict]:
    r = client.get("https://remotive.com/api/remote-jobs", params={"limit": 300})  # chỉ lượt chung: MỘT lần gọi mỗi lượt
    r.raise_for_status()
    return r.json().get("jobs") or []


def page_himalayas(client: httpx.Client, q: str | None) -> list[dict]:
    """Tìm kiếm có lọc country=VN: chỉ tin tuyển toàn cầu hoặc có Việt Nam trong danh sách nước. 20 tin/trang; lượt chung lấy
    3 trang tin mới nhất, mỗi từ khóa 1 trang phù hợp nhất."""
    out = []
    for page in (1,) if q else (1, 2, 3):
        if page > 1:
            time.sleep(1)
        params = {"country": "VN", "page": page, **({"q": q} if q else {"sort": "recent"})}
        r = client.get("https://himalayas.app/jobs/api/search", params=params)
        r.raise_for_status()
        out += r.json().get("jobs") or []
    return out


FETCHERS = {"freelancer": (page_freelancer, norm_freelancer), "jobicy": (page_jobicy, norm_jobicy),
            "remotive": (page_remotive, norm_remotive), "himalayas": (page_himalayas, norm_himalayas)}


def collect(page, client: httpx.Client, queries: list[str], general: bool = True) -> list[tuple[str | None, dict]]:
    """Lượt chung (general) + một lượt cho mỗi từ khóa -> [(từ khóa, tin thô)]; nghỉ 1 giây giữa các lần gọi (nhẹ tay với nguồn)."""
    out = []
    for i, q in enumerate([None, *queries] if general else queries):
        if i:
            time.sleep(1)
        out += [(q, x) for x in page(client, q)]
    return out


def fetch(page, norm, queries: list[str], general: bool = True) -> list[dict]:
    """Gọi một nguồn rồi chuẩn hóa -> tin hợp lệ, không trùng source_id."""
    with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": UA}, follow_redirects=True) as client:
        raw = collect(page, client, queries, general)
    return list({i["source_id"]: i for i in (norm(x) for _, x in raw) if i}.values())


# ---------------- hướng 2: từ khóa tổng hợp từ CV ----------------
def pick_queries(people: list[tuple[set, set]], n: int, min_people: int) -> list[str]:
    """people: mỗi ứng viên một cặp (tập kỹ năng chữ thường, tập nhóm ngành). Đếm theo NGƯỜI, chỉ giữ mục có ở >= min_people
    người; 2 nhóm ngành phổ biến nhất đổi sang từ khóa tiếng Anh (CATEGORY_QUERY), còn lại là kỹ năng chữ Latin phổ biến."""
    by_skill = Counter(s for sk, _ in people for s in sk if SKILL_RX.match(s) and s not in GENERIC)
    by_cat = Counter(c for _, cs in people for c in cs)
    cat_q = [CATEGORY_QUERY[c] for c, k in by_cat.most_common(2) if k >= min_people and c in CATEGORY_QUERY]
    skill_q = [s for s, k in by_skill.most_common() if k >= min_people and s not in cat_q]
    return (cat_q + skill_q)[:n]


def skill_queries(db, n: int | None = None, min_people: int | None = None) -> list[str]:
    """Từ khóa tự tìm từ CV đã phân tích của ứng viên đang hoạt động (nhóm ngành = gợi ý top-1 của CV)."""
    rows = db.execute(select(CV.owner_id, CV.parsed, CV.category_suggestions).join(User, User.id == CV.owner_id)
                      .where(CV.parse_status == ParseStatus.done, User.role == Role.candidate, User.is_active.is_(True))).all()
    people: dict[int, tuple[set, set]] = {}
    for owner, parsed, sugg in rows:
        sk, cs = people.setdefault(owner, (set(), set()))
        sk.update(s.strip().lower() for s in (parsed or {}).get("technical_skills") or [])
        if sugg:
            cs.add(sugg[0]["category"])
    return pick_queries(list(people.values()), settings.external_skill_queries if n is None else n,
                        settings.external_min_candidates if min_people is None else min_people)


# từ tiếng Anh thông thường trùng tên công cụ trong từ điển kỹ năng học từ JD tiếng Việt (Teams, Drive, Vision...)
EN_WORDS = {"teams", "team", "drive", "vision", "fast", "system", "systems", "process", "project", "support", "service", "services",
            "office", "word", "quality", "operations", "online", "mobile", "design", "data", "web", "network", "marketing",
            "base", "reach", "access", "google", "pinterest", "visa"}


# ---------------- ghi vào CSDL ----------------
def _skills_from_text(title: str, desc: str) -> list[str]:
    """Tin không kèm danh sách kỹ năng (Jobicy): tìm kỹ năng chuyên môn có trong từ điển (học trên JD VietJobs train), chỉ giữ
    cụm đặc hiệu (độ đặc hiệu >= SPEC_STRONG, như khi đọc mục Kỹ năng của CV)."""
    from tdai.parser import find_terms

    from .cv_pipeline import _get_parser
    p = _get_parser()
    text = f"{title}\n{desc[:4000]}"
    found = find_terms(text, p.tech)

    def ok(t: str) -> bool:
        if t in EN_WORDS or p.spec.get(t, 0) < p.spec_strong:
            return False
        # cụm ngắn (ai, sql, pre...) chỉ nhận khi viết hoa trong tin (từ viết tắt), tránh bắt nhầm từ tiếng Anh thường
        return len(t) > 3 or not t.isalpha() or re.search(rf"(?<![A-Za-z]){re.escape(t.upper())}(?![A-Za-z])", text) is not None
    return [t for t in dict.fromkeys(found) if ok(t)][:15]


def upsert(db, items: list[dict], now: datetime) -> dict:
    """Thêm tin mới / cập nhật tin đã có (theo source_id). Tin đã đóng mà nguồn vẫn còn đăng và chưa quá hạn -> mở lại."""
    today = now.astimezone(VN).date()
    have = {j.source_id: j for j in db.scalars(select(Job).where(Job.source_id.in_([i["source_id"] for i in items])))}
    created = updated = 0
    for it in items:
        j = have.get(it["source_id"])
        open_ = it["deadline"] is None or it["deadline"] >= today
        if j:
            j.seen_at, j.deadline, j.pay_text = now, it["deadline"], it["pay_text"]
            j.is_open = j.is_open or open_
            updated += 1
            continue
        if not open_:
            continue
        skills = it["skills"] or _skills_from_text(it["title"], it["description"])
        db.add(Job(source=it["source"], source_id=it["source_id"], title=it["title"][:255], description=it["description"],
                   requirements="", skills=skills, edu_min="khong_yeu_cau", exp_months=_exp_months(it["description"]),
                   location=(it["location"] or "")[:255] or None, work_type=it["work_type"],
                   external_url=it["external_url"][:500], org_name=(it["org_name"] or "")[:255] or None,
                   pay_text=it["pay_text"], source_category=(it["source_category"] or "")[:120] or None,
                   deadline=it["deadline"], seen_at=now, is_open=True, created_at=it["posted_at"] or now))
        created += 1
    db.flush()
    return {"created": created, "updated": updated}


def close_unseen(db, source: str, now: datetime) -> int:
    """Tin không có hạn nộp mà nhiều ngày không còn thấy ở nguồn -> coi như đã đóng (tin có hạn thì automation đóng khi quá hạn)."""
    cut = now - timedelta(days=settings.external_close_after_days)
    r = db.execute(update(Job).where(Job.source == source, Job.is_open.is_(True), Job.deadline.is_(None), Job.seen_at < cut)
                   .values(is_open=False))
    return r.rowcount or 0


def classify_new(batch: int = 128) -> list[int]:
    """Mã hóa vector + gán nhóm ngành + lĩnh vực con cho tin ngoài mới. Chạy mô hình ngoài phiên CSDL."""
    from ..db import SessionLocal
    from .embedding import embed_jobs
    from .recommend import suggest_categories
    done = []
    while True:
        with SessionLocal() as db:
            drafts = db.scalars(select(Job).where(Job.source.in_(EXTERNAL), Job.embedding.is_(None)).limit(batch)).all()
        if not drafts:
            return done
        embed_jobs(drafts)
        with SessionLocal() as db:
            for d in drafts:
                j = db.get(Job, d.id)
                j.embedding = d.embedding
                cat = CATEGORY_MAP.get((j.source_category or "").lower())
                if not cat:
                    top = suggest_categories(db, d.embedding, top=1)
                    cat = top[0]["category"] if top else "nhóm_nghề_khác"
                j.category, j.subcategory = cat, subcategory(cat, j.title, j.skills)
                done.append(j.id)
            db.commit()


def alerts(job_ids: list[int]) -> list[tuple]:
    """Mỗi ứng viên (bật báo việc) nhận MỘT thông báo gộp cho các tin ngoài mới đủ điểm: tin điểm cao nhất + số tin còn lại."""
    from ..db import SessionLocal
    from .recommend import nearest_cvs, rank_candidates
    best: dict[int, list] = {}
    with SessionLocal() as db:
        for jid in job_ids:
            job = db.get(Job, jid)
            if not job or not job.is_open:
                continue
            for uid, score in rank_candidates(job, nearest_cvs(db, job, n=100), settings.job_alert_min_score, settings.job_alert_max):
                b = best.setdefault(uid, [0.0, None, None, 0])
                b[3] += 1
                if score > b[0]:
                    b[:3] = [score, job.id, job.title]
    return [(uid, "job_match", {"job_id": jid, "job_title": title, "score": round(sc, 4), "more": n - 1, "external": True})
            for uid, (sc, jid, title, n) in best.items()]


# ---------------- một lượt đồng bộ ----------------
_running = threading.Lock()
_write = threading.Lock()  # lượt đồng bộ và các lượt tìm theo CV ghi tin lần lượt (tránh hai bên cùng thêm một source_id)


def due(db, now: datetime) -> bool:
    """Đến giờ đồng bộ theo lịch: đã qua một mốc giờ trong EXTERNAL_SYNC_HOURS mà sau mốc đó chưa có lượt theo lịch nào."""
    hours = sorted({int(h) for h in settings.external_sync_hours.split(",") if h.strip()})
    if not hours:
        return False
    local = now.astimezone(VN)
    slots = [local.replace(hour=h, minute=0, second=0, microsecond=0) for h in hours]
    last_slot = max([s for s in slots if s <= local] or [slots[-1] - timedelta(days=1)])
    last = db.scalar(select(func.max(SourceSync.started_at)).where(SourceSync.trigger == "schedule"))
    return last is None or last < last_slot


def sync(trigger: str = "schedule", now: datetime | None = None, fetchers: dict | None = None) -> list[tuple]:
    """Một lượt đồng bộ mọi nguồn (đã commit) -> danh sách thông báo cần gửi. Mỗi nguồn ghi một dòng SourceSync, lỗi nguồn này
    không chặn nguồn khác. Không giữ kết nối CSDL trong lúc gọi mạng hay chạy mô hình."""
    from ..db import SessionLocal
    if not _running.acquire(blocking=False):
        return []
    try:
        now = now or datetime.now(timezone.utc)
        with SessionLocal() as db:
            queries = skill_queries(db)
            last_ok = dict(db.execute(select(SourceSync.source, func.max(SourceSync.started_at))  # lượt tìm theo CV không tính
                                      .where(SourceSync.error.is_(None), SourceSync.trigger != "cv")
                                      .group_by(SourceSync.source)).all())
        for src, (page, norm) in (fetchers or FETCHERS).items():
            gap = SOURCES[src]["min_gap_h"]
            if gap and last_ok.get(src) and now - last_ok[src] < timedelta(hours=gap):
                continue
            q = queries if SOURCES[src]["queries"] else []
            rec = SourceSync(source=src, started_at=datetime.now(timezone.utc), trigger=trigger, queries=q)
            try:
                items = fetch(page, norm, q)
                rec.fetched = len(items)
                with _write, SessionLocal() as db:
                    st = upsert(db, items, now)
                    rec.created, rec.updated, rec.closed = st["created"], st["updated"], close_unseen(db, src, now)
                    db.commit()
            except Exception as e:  # nguồn lỗi/đổi định dạng: ghi lại cho quản trị, các nguồn khác vẫn chạy
                log.exception("Đồng bộ %s lỗi", src)
                rec.error = f"{type(e).__name__}: {e}"[:500]
            rec.finished_at = datetime.now(timezone.utc)
            with SessionLocal() as db:
                db.add(rec)
                db.commit()
        new_ids = classify_new()
        from ..routers.jobs import clear_caches
        clear_caches()
        return alerts(new_ids)
    finally:
        _running.release()


async def run(trigger: str = "schedule"):
    """Chạy sync trong threadpool rồi gửi thông báo (dùng cho vòng tự động hóa và nút của quản trị)."""
    from starlette.concurrency import run_in_threadpool

    from .automation import send
    await send(await run_in_threadpool(sync, trigger))


def is_running() -> bool:
    return _running.locked()


def last_syncs(db, limit: int = 30) -> list[SourceSync]:
    return db.scalars(select(SourceSync).order_by(SourceSync.started_at.desc()).limit(limit)).all()


# ---------------- ứng viên tự tìm thêm cho một CV ----------------
CV_SOURCES = [k for k, v in SOURCES.items() if v["queries"]]  # Remotive không tìm theo từ khóa (và chỉ 4 lần gọi/ngày)
CV_SEARCH_GATE = True  # chỉ hiện tin cùng nhóm ngành với CV (recommend.industry_ok) — chọn trên CV val, eval_sources.py mục 6
_cv_used: dict[int, tuple] = {}  # user_id -> (ngày theo giờ VN, số lượt đã dùng)
_cv_lock = threading.Lock()


def cv_skill_terms(parsed: dict | None) -> list[str]:
    """Kỹ năng của CV được phép gửi đi khi ứng viên bấm tìm: có trong từ điển kỹ năng (học trên JD VietJobs train), viết bằng
    chữ Latin, không chung chung; theo thứ tự trong CV. Kỹ năng tự ghi không có trong từ điển, văn bản CV, thông tin cá
    nhân không bao giờ được gửi."""
    from .cv_pipeline import _get_parser
    tech = _get_parser().tech
    out = []
    for s in (parsed or {}).get("technical_skills") or []:
        s = s.strip().lower()
        if s in tech and SKILL_RX.match(s) and s not in GENERIC and s not in out:
            out.append(s)
    return out


def cv_queries(parsed: dict | None, cats: list | None, n: int = 3) -> list[str]:
    """Từ khóa gửi đi cho một CV: từ khóa tiếng Anh của nhóm ngành gợi ý top-1 rồi các tên kỹ năng (cv_skill_terms), tổng cộng
    tối đa n. Chọn trên CV val (eval_sources.py mục 6: P@5 cao hơn cách chỉ dùng kỹ năng — kỹ năng chung như "project
    management" kéo về tin của ngành khác)."""
    skills = cv_skill_terms(parsed)
    cat = CATEGORY_QUERY.get(cats[0]["category"]) if cats else None
    return ([cat] if cat else []) + [s for s in skills if s != cat][:n - 1 if cat else n]


def cv_left(uid: int, now: datetime | None = None) -> int:
    """Số lượt tìm theo CV còn lại hôm nay (giờ Việt Nam) của một người dùng."""
    day = (now or datetime.now(timezone.utc)).astimezone(VN).date()
    d, k = _cv_used.get(uid, (day, 0))
    return max(0, settings.external_cv_search_daily - (k if d == day else 0))


def cv_take(uid: int, give_back: bool = False, now: datetime | None = None) -> bool:
    """Dùng một lượt (False nếu hết lượt hôm nay); give_back=True trả lại lượt khi mọi nguồn đều lỗi.
    shortcut: đếm trong bộ nhớ vì backend chạy một tiến trình uvicorn; khởi động lại thì đếm lại từ đầu — chạy nhiều tiến
    trình thì chuyển sang bảng trong CSDL."""
    day = (now or datetime.now(timezone.utc)).astimezone(VN).date()
    with _cv_lock:
        d, k = _cv_used.get(uid, (day, 0))
        k = k if d == day else 0
        if give_back:
            _cv_used[uid] = (day, max(0, k - 1))
            return True
        if k >= settings.external_cv_search_daily:
            return False
        _cv_used[uid] = (day, k + 1)
        return True


def search_for_cv(queries: list[str], now: datetime | None = None) -> dict:
    """Ứng viên bấm "Tìm thêm việc" cho một CV: mỗi nguồn tìm được theo từ khóa gọi một lần cho mỗi từ khóa (không có lượt
    chung), các nguồn chạy song song; lưu tin như lượt đồng bộ, mã hóa + gán nhóm ngành
    -> {"source_ids", "new", "ok", "failed"}. Không giữ kết nối CSDL trong lúc gọi mạng. Lịch sử (SourceSync, trigger "cv")
    không lưu từ khóa để không gắn được với CV nào; lượt này không tính vào khoảng cách tối thiểu của lượt đồng bộ."""
    from concurrent.futures import ThreadPoolExecutor

    from ..db import SessionLocal
    now = now or datetime.now(timezone.utc)

    def one(src: str):
        page, norm = FETCHERS[src]
        rec = SourceSync(source=src, started_at=datetime.now(timezone.utc), trigger="cv", queries=[])
        try:
            items = fetch(page, norm, queries, general=False)
        except Exception as e:  # nguồn lỗi: các nguồn khác vẫn trả kết quả
            log.exception("Tìm theo CV ở %s lỗi", src)
            rec.error, items = f"{type(e).__name__}: {e}"[:500], []
        rec.fetched = len(items)
        return rec, items

    with ThreadPoolExecutor(len(CV_SOURCES)) as ex:
        res = list(ex.map(one, CV_SOURCES))
    ids, new = [], 0
    with _write, SessionLocal() as db:
        for rec, items in res:
            if items:
                st = upsert(db, items, now)
                rec.created, rec.updated = st["created"], st["updated"]
                new += st["created"]
                ids += [i["source_id"] for i in items]
            rec.finished_at = datetime.now(timezone.utc)
            db.add(rec)
        db.commit()
    classify_new()
    if new:
        from ..routers.jobs import clear_caches
        clear_caches()
    return {"source_ids": ids, "new": new, "ok": sum(1 for r, _ in res if not r.error),
            "failed": [SOURCES[r.source]["name"] for r, _ in res if r.error]}
