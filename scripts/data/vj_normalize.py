"""Các hàm chuẩn hoá dùng chung cho dữ liệu JD VietJobs (và bộ sinh CV synthetic).

Không chạy trực tiếp; được import bởi scripts/data/process_vietjobs.py và các script khác:
  from vj_normalize import norm_skills, map_provinces, infer_education_level, EDU_LEVELS

Nội dung:
  - EDU_LEVELS, EDU_RANK            : enum bậc học (docs/data_schema.md)
  - norm_text, mask_pii, parse_list : làm sạch văn bản, che PII, đọc chuỗi list Python
  - norm_skill, norm_skills         : chuẩn hoá kỹ năng (bảo thủ, có tài liệu bên dưới)
  - parse_experience_months         : "N năm" / "N tháng" / "Không yêu cầu" -> số tháng
  - parse_salary                    : "X - Y triệu" / "0.0 triệu" (thoả thuận) -> dict
  - map_provinces                   : địa điểm thô -> tỉnh/thành sau sáp nhập 2025 (34 đơn vị)
  - infer_education_level           : suy ra bậc học tối thiểu bằng regex tiếng Việt
  - make_jd_id                      : vj_ + 10 ký tự md5(title + "\\n" + description)

Mọi hàm là thuần (pure), tất định, không phụ thuộc thư viện ngoài thư viện chuẩn.
"""
import ast
import hashlib
import re
import unicodedata

# ---------------------------------------------------------------------------
# Bậc học
# ---------------------------------------------------------------------------
EDU_LEVELS = ["khong_yeu_cau", "thcs", "thpt", "trung_cap", "cao_dang", "dai_hoc", "thac_si", "tien_si"]
EDU_RANK = {lv: i for i, lv in enumerate(EDU_LEVELS)}

# ---------------------------------------------------------------------------
# Văn bản chung
# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")


def norm_ws(s):
    """Chỉ gộp khoảng trắng + strip (dùng cho jd_id theo schema)."""
    if s is None:
        return ""
    return _WS.sub(" ", str(s)).strip()


def norm_text(s, lower=False):
    """NFC + gộp khoảng trắng + strip; tuỳ chọn chữ thường. None/NaN -> ''."""
    if s is None or (isinstance(s, float) and s != s):
        return ""
    s = unicodedata.normalize("NFC", str(s))
    s = _WS.sub(" ", s).strip()
    return s.lower() if lower else s


def norm_multiline(s):
    """Như norm_text nhưng giữ xuống dòng (gộp khoảng trắng trong từng dòng, bỏ dòng trống lặp)."""
    if s is None or (isinstance(s, float) and s != s):
        return ""
    s = unicodedata.normalize("NFC", str(s)).replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in s.split("\n")]
    out = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    return "\n".join(out).strip()


def strip_accents(s):
    """Bỏ dấu tiếng Việt (đ -> d), dùng làm khoá so khớp."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


# --- che PII (dựa trên scripts/data/anonymize.py, chỉnh cho văn bản JD) -----------
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL = re.compile(r"(?:https?://|www\.)\S+|(?:linkedin|facebook|github|zalo|tiktok|instagram)\.(?:com|me|vn)[\w./-]*", re.I)
# SĐT VN. Khác anonymize.py: không bắt đầu ngay sau dấu chấm/phẩy/chữ số (tránh nhầm số tiền
# kiểu "8.000.000-10.000.000"), và chữ số thứ hai khác 0.
PHONE = re.compile(r"(?<![\d.,])(?:\+?84|0)[1-9](?:[\s.\-]?\d){7,9}(?![\d])")
_MONEY_LIKE = re.compile(r"^\d{1,3}(?:[.,]\d{3})+$")


def mask_pii(s):
    """Thay email/URL/SĐT bằng [EMAIL]/[URL]/[PHONE]. Trả về (text, Counter-like dict)."""
    counts = {"email": 0, "url": 0, "phone": 0}
    if not s:
        return s, counts
    s, n = EMAIL.subn("[EMAIL]", s)
    counts["email"] += n
    s, n = URL.subn("[URL]", s)
    counts["url"] += n

    def _ph(m):
        txt = m.group(0)
        if _MONEY_LIKE.match(txt.strip()):
            return txt
        counts["phone"] += 1
        return "[PHONE]"

    s = PHONE.sub(_ph, s)
    return s, counts


def parse_list(v):
    """Chuỗi list Python ("['a', 'b']") -> list[str] đã strip; NaN/rỗng -> []. Không eval code."""
    if v is None or (isinstance(v, float) and v != v):
        return []
    if isinstance(v, (list, tuple)):
        items = list(v)
    else:
        s = str(v).strip()
        if not s:
            return []
        try:
            items = ast.literal_eval(s)  # chỉ literal, an toàn
            if not isinstance(items, (list, tuple)):
                items = [items]
        except (ValueError, SyntaxError):
            items = [s]
    out = []
    for it in items:
        t = norm_text(it)
        if t:
            out.append(t)
    return out


# ---------------------------------------------------------------------------
# Kỹ năng
# ---------------------------------------------------------------------------
# Quy tắc (bảo thủ):
#  1. NFC, chữ thường, gộp khoảng trắng, bỏ ngoặc kép bao quanh và dấu câu cuối (.,;:!).
#  2. Bỏ (lặp lại) các tiền tố mô tả mức độ/hành động: "kỹ năng", "thành thạo", "sử dụng",
#     "có kinh nghiệm", "kiến thức về", "am hiểu", "khả năng"... và hậu tố "thành thạo",
#     "tốt", "cơ bản", "nâng cao". Nếu bỏ xong mà rỗng thì giữ bản gốc.
#  3. Tách mục gộp: "X (a, b, c)" và "X: a, b, c" -> [X, a, b, c] khi các phần tử ngắn
#     (<= 4 từ). Ngoặc chỉ chứa một bổ ngữ không phải công cụ ("excel (cao cấp)") bị bỏ.
#     KHÔNG tách theo "/" (c/c++, ui/ux, seo/sem) và không tách dấu phẩy ở cấp ngoài cùng.
#  4. Ánh xạ bí danh nhỏ (SKILL_ALIASES). Các viết tắt mơ hồ ("ai", "pr", "ps") giữ nguyên.
SKILL_PREFIXES = [
    "sử dụng thành thạo", "sử dụng tốt", "sử dụng được", "biết sử dụng", "có khả năng sử dụng",
    "thành thạo", "thông thạo", "sử dụng", "kỹ năng sử dụng", "kĩ năng sử dụng",
    "kỹ năng", "kĩ năng", "có kinh nghiệm về", "có kinh nghiệm", "kinh nghiệm về", "kinh nghiệm",
    "kiến thức về", "kiến thức", "am hiểu về", "am hiểu", "hiểu biết về", "hiểu biết",
    "khả năng", "nắm vững", "biết",
]
SKILL_SUFFIXES = ["thành thạo", "tốt", "cơ bản", "nâng cao"]
_PREFIX_RE = re.compile(r"^(?:" + "|".join(re.escape(p) for p in sorted(SKILL_PREFIXES, key=len, reverse=True)) + r")\b[\s:,-]*")
_SUFFIX_RE = re.compile(r"[\s,-]+(?:" + "|".join(re.escape(p) for p in SKILL_SUFFIXES) + r")$")
_TRAIL_PUNCT = re.compile(r"[\s.,;:!?…\-–]+$")
_LEAD_PUNCT = re.compile(r"^[\s.,;:!?…\-–•*+]+")

SKILL_ALIASES = {
    # văn phòng
    "ms excel": "excel", "microsoft excel": "excel", "excel (cao cấp)": "excel",
    "ms word": "word", "microsoft word": "word", "microsoft office word": "word",
    "ms powerpoint": "powerpoint", "microsoft powerpoint": "powerpoint", "power point": "powerpoint",
    "ppt": "powerpoint",
    "ms office": "microsoft office", "office": "microsoft office", "ms office 365": "microsoft office",
    "office 365": "microsoft office", "microsoft 365": "microsoft office",
    "vi tính văn phòng": "tin học văn phòng", "tin học văn phòng cơ bản": "tin học văn phòng",
    "phần mềm văn phòng": "tin học văn phòng",
    "google sheet": "google sheets", "gg sheet": "google sheets",
    "ms project": "ms project", "microsoft project": "ms project",
    "ms outlook": "outlook", "microsoft outlook": "outlook",
    # đồ hoạ / video
    "adobe photoshop": "photoshop", "adobe illustrator": "illustrator", "adobe indesign": "indesign",
    "adobe premiere": "premiere pro", "premiere": "premiere pro", "adobe premiere pro": "premiere pro",
    "adobe premier": "premiere pro", "premier": "premiere pro", "premier pro": "premiere pro",
    "after effect": "after effects", "adobe after effects": "after effects", "adobe after effect": "after effects",
    "adobe lightroom": "lightroom", "lightroom classic": "lightroom", "adobe xd": "adobe xd",
    "final cut": "final cut pro", "capcut pro": "capcut", "davinci": "davinci resolve",
    "corel": "coreldraw", "corel draw": "coreldraw", "corel draw x7": "coreldraw",
    # kỹ thuật / xây dựng
    "auto cad": "autocad", "autocad 2d": "autocad", "autocad 3d": "autocad", "acad": "autocad",
    "3d max": "3ds max", "3dsmax": "3ds max", "3dmax": "3ds max", "3ds max": "3ds max",
    "sketch up": "sketchup", "solidwork": "solidworks", "solid works": "solidworks",
    "revit architecture": "revit", "autodesk revit": "revit",
    # kế toán
    "phần mềm misa": "misa", "phần mềm kế toán misa": "misa", "misa sme": "misa",
    # lập trình / dữ liệu
    "reactjs": "react", "react.js": "react", "react js": "react",
    "nodejs": "node.js", "node js": "node.js", "vuejs": "vue.js", "vue": "vue.js",
    "angularjs": "angular", "js": "javascript", "ts": "typescript", "golang": "go",
    "postgres": "postgresql", "ms sql": "sql server", "mssql": "sql server", "ms sql server": "sql server",
    "microsoft sql server": "sql server", "k8s": "kubernetes", "c sharp": "c#",
    "power bi desktop": "power bi", "powerbi": "power bi", "chat gpt": "chatgpt",
    # marketing
    "google adwords": "google ads", "gg ads": "google ads", "fb ads": "facebook ads", "meta ads": "facebook ads",
    "facebook ads manager": "facebook ads", "tiktok ad": "tiktok ads", "marketing digital": "digital marketing",
}
# Gốc chung (umbrella) cho phép tách "X (a, b)" / "X: a, b"; các trường hợp khác chỉ tách khi
# phần trong ngoặc là danh sách có dấu phẩy.
_PAREN = re.compile(r"^(?P<base>[^()]*?)\s*\((?P<inner>[^()]*)\)\s*(?P<rest>.*)$")
_COLON = re.compile(r"^(?P<base>[^:]{2,40}):\s*(?P<inner>.+)$")
_ITEM_SPLIT = re.compile(r"\s*(?:,|;|\bvà\b|\bhoặc\b|&)\s*")
_ITEM_NOISE = re.compile(r"^(?:e\.g\.?|ví dụ|vd|như|bao gồm|including|etc\.?|v\.v\.?|\.\.\.)[\s:,]*|[\s.…]*(?:etc\.?|v\.v\.?|\.\.\.|…)$", re.I)


def _clean_skill_atom(s):
    s = unicodedata.normalize("NFC", s).lower()
    s = s.strip().strip("'\"`“”‘’")
    s = _WS.sub(" ", s)
    s = _LEAD_PUNCT.sub("", s)
    s = _TRAIL_PUNCT.sub("", s)
    orig = s
    for _ in range(3):
        new = _PREFIX_RE.sub("", s).strip()
        new = _SUFFIX_RE.sub("", new).strip()
        if new == s:
            break
        s = new
    s = _TRAIL_PUNCT.sub("", s)
    if not s:
        s = orig
    return SKILL_ALIASES.get(s, s)


def _split_items(inner):
    items = []
    for it in _ITEM_SPLIT.split(inner):
        it = _ITEM_NOISE.sub("", it.strip()).strip()
        if it:
            items.append(it)
    return items


def norm_skill(s):
    """Chuẩn hoá MỘT mục kỹ năng -> list[str] (có thể >1 phần tử khi tách mục gộp)."""
    s = norm_text(s, lower=True)
    if not s:
        return []
    m = _PAREN.match(s)
    if m and not m.group("rest"):
        base, inner = m.group("base"), m.group("inner")
        items = _split_items(inner)
        is_list = len(items) >= 2 or ("," in inner)
        short = all(len(it.split()) <= 4 for it in items)
        out = [_clean_skill_atom(base)] if base.strip() else []
        if items and short and (is_list or base.strip() in _UMBRELLAS or _clean_skill_atom(base) in _UMBRELLAS):
            out += [_clean_skill_atom(it) for it in items]
        elif not base.strip():
            out = [_clean_skill_atom(inner)]
        return [x for x in out if x]
    m = _COLON.match(s)
    if m:
        items = _split_items(m.group("inner"))
        if len(items) >= 2 and all(len(it.split()) <= 4 for it in items):
            out = [_clean_skill_atom(m.group("base"))] + [_clean_skill_atom(it) for it in items]
            return [x for x in out if x]
    atom = _clean_skill_atom(s)
    return [atom] if atom else []


_UMBRELLAS = {
    "tin học văn phòng", "microsoft office", "phần mềm kế toán", "phần mềm", "lập trình",
    "ngôn ngữ lập trình", "phần mềm thiết kế", "phần mềm đồ họa", "phần mềm đồ hoạ", "công cụ",
    "cơ sở dữ liệu", "database", "framework", "phần mềm dựng phim", "phần mềm chỉnh sửa video",
    "quảng cáo", "mạng xã hội", "ngoại ngữ",
}


def norm_skills(items):
    """Chuẩn hoá danh sách kỹ năng (chuỗi list hoặc list) -> list[str] duy nhất, giữ thứ tự."""
    if not isinstance(items, (list, tuple)):
        items = parse_list(items)
    seen, out = set(), []
    for it in items:
        for sk in norm_skill(it):
            if sk and len(sk) <= 80 and sk not in seen:
                seen.add(sk)
                out.append(sk)
    return out


# ---------------------------------------------------------------------------
# Kinh nghiệm, lương
# ---------------------------------------------------------------------------
_EXP = re.compile(r"(\d+(?:[.,]\d+)?)\s*(năm|tháng)")


def parse_experience_months(s):
    """'Không yêu cầu' -> 0; '2 năm' -> 24; '6 tháng' -> 6; không đọc được -> None."""
    t = norm_text(s, lower=True)
    if not t:
        return None
    if "không yêu cầu" in t or "chưa có kinh nghiệm" in t:
        return 0
    m = _EXP.search(t)
    if not m:
        return None
    n = float(m.group(1).replace(",", "."))
    return int(round(n * 12)) if m.group(2) == "năm" else int(round(n))


_NUM = re.compile(r"\d+(?:\.\d+)?")
SALARY_HIGH_MIL = 100.0  # > 100 triệu/tháng: đánh dấu outlier (giữ giá trị)
SALARY_LOW_MIL = 1.0     # < 1 triệu/tháng: nhiều khả năng lương giờ/ngày/sản phẩm (giữ giá trị)


def parse_salary(salary, salary_avg=None):
    """Đọc cột salary ("X - Y triệu", "X triệu", "0.0 triệu") của VietJobs.

    Trả về dict: negotiable, min, max, avg (triệu VND/tháng, float|None), flags (list[str]).
    - "0.0 triệu" (salary_avg = "Thoả thuận") -> negotiable=True, số liệu None.
    - "0.0 - Y" -> min None, max Y, avg None, flag 'up_to'.
    - "X - 0.0" -> min X, max None, avg None, flag 'min_gt_max' (khoảng không hợp lệ).
    - X > Y > 0 -> giữ nguyên, flag 'min_gt_max'.
    - avg = (min+max)/2 tính lại từ số thập phân của cột salary (cột salary_avg gốc bị làm tròn
      xuống số nguyên nên chỉ dùng để đối chiếu).
    - flag 'high_outlier' nếu max > 100, 'low_outlier' nếu min (hoặc max) < 1.
    """
    out = {"negotiable": False, "min": None, "max": None, "avg": None, "flags": []}
    t = norm_text(salary, lower=True)
    avg_t = norm_text(salary_avg, lower=True)
    nums = [float(x) for x in _NUM.findall(t)]
    if not nums or ("thoả thuận" in avg_t or "thỏa thuận" in avg_t) and all(n == 0 for n in nums):
        out["negotiable"] = True
        return out
    if len(nums) == 1:
        if nums[0] == 0:
            out["negotiable"] = True
            return out
        lo = hi = nums[0]
    else:
        lo, hi = nums[0], nums[1]
    if lo == 0 and hi == 0:
        out["negotiable"] = True
        return out
    if lo == 0:
        out["max"] = hi
        out["flags"].append("up_to")
    elif hi == 0:
        out["min"] = lo
        out["flags"].append("min_gt_max")
    else:
        out["min"], out["max"] = lo, hi
        out["avg"] = round((lo + hi) / 2, 2)
        if lo > hi:
            out["flags"].append("min_gt_max")
    top = out["max"] if out["max"] is not None else out["min"]
    bottom = out["min"] if out["min"] is not None else out["max"]
    if top is not None and top > SALARY_HIGH_MIL:
        out["flags"].append("high_outlier")
    if bottom is not None and bottom < SALARY_LOW_MIL:
        out["flags"].append("low_outlier")
    return out


# ---------------------------------------------------------------------------
# Địa điểm -> 34 tỉnh/thành sau sáp nhập 2025 (Nghị quyết 202/2025/QH15, hiệu lực 12/6/2025)
# ---------------------------------------------------------------------------
# Tên chuẩn: chữ thường, có dấu, kiểu bỏ dấu "mới" (hóa/hòa). Mỗi đơn vị mới -> các tỉnh cũ gộp vào.
PROVINCE_MERGE_2025 = {
    # 11 đơn vị giữ nguyên
    "hà nội": ["hà nội", "hà tây"],
    "huế": ["thừa thiên huế", "thừa thiên - huế", "huế"],
    "lai châu": ["lai châu"],
    "điện biên": ["điện biên"],
    "sơn la": ["sơn la"],
    "lạng sơn": ["lạng sơn"],
    "quảng ninh": ["quảng ninh"],
    "thanh hóa": ["thanh hóa"],
    "nghệ an": ["nghệ an"],
    "hà tĩnh": ["hà tĩnh"],
    "cao bằng": ["cao bằng"],
    # 23 đơn vị hình thành sau sáp nhập
    "tuyên quang": ["tuyên quang", "hà giang"],
    "lào cai": ["lào cai", "yên bái"],
    "thái nguyên": ["thái nguyên", "bắc kạn", "bắc cạn"],
    "phú thọ": ["phú thọ", "vĩnh phúc", "hòa bình"],
    "bắc ninh": ["bắc ninh", "bắc giang"],
    "hưng yên": ["hưng yên", "thái bình"],
    "hải phòng": ["hải phòng", "hải dương"],
    "ninh bình": ["ninh bình", "hà nam", "nam định"],
    "quảng trị": ["quảng trị", "quảng bình"],
    "đà nẵng": ["đà nẵng", "quảng nam"],
    "quảng ngãi": ["quảng ngãi", "kon tum", "kontum"],
    "gia lai": ["gia lai", "bình định"],
    "khánh hòa": ["khánh hòa", "ninh thuận"],
    "lâm đồng": ["lâm đồng", "đắk nông", "đắc nông", "đăk nông", "bình thuận"],
    "đắk lắk": ["đắk lắk", "đắc lắc", "đăk lăk", "đắk lăk", "phú yên"],
    "hồ chí minh": ["hồ chí minh", "thành phố hồ chí minh", "tp hồ chí minh", "hcm", "tphcm", "tp hcm",
                    "sài gòn", "saigon", "ho chi minh city", "bình dương", "bà rịa vũng tàu",
                    "bà rịa - vũng tàu", "bà rịa-vũng tàu", "brvt", "vũng tàu", "bà rịa"],
    "đồng nai": ["đồng nai", "bình phước"],
    "tây ninh": ["tây ninh", "long an"],
    "cần thơ": ["cần thơ", "sóc trăng", "hậu giang"],
    "vĩnh long": ["vĩnh long", "bến tre", "trà vinh"],
    "đồng tháp": ["đồng tháp", "tiền giang"],
    "cà mau": ["cà mau", "bạc liêu"],
    "an giang": ["an giang", "kiên giang"],
}
PROVINCES_34 = list(PROVINCE_MERGE_2025)

# Quận/huyện/thị xã/thành phố thuộc tỉnh và địa danh hay gặp trong dữ liệu -> đơn vị mới.
# Tên mơ hồ (trùng ở nhiều tỉnh: "châu thành", "phong điền", "an lão", "tân châu", "an phú",
# "long hưng", "an khánh") cố ý KHÔNG đưa vào. "hoàng mai", "tân phú" gán cho nơi phổ biến hơn
# (Hà Nội, TP.HCM).
LOCALITY_TO_PROVINCE = {
    "hà nội": ["hà đông", "bắc từ liêm", "nam từ liêm", "từ liêm", "cầu giấy", "đống đa", "long biên",
               "đông anh", "thanh xuân", "gia lâm", "hoàng mai", "hai bà trưng", "ba đình", "chương mỹ",
               "tây hồ", "thường tín", "quốc oai", "đan phượng", "hoàn kiếm", "hoài đức", "mê linh",
               "thanh trì", "thạch thất", "thanh oai", "phú xuyên", "ba vì", "sơn tây", "sóc sơn",
               "mỹ đức", "ứng hòa", "phúc thọ", "hòa lạc", "xuân mai", "kim chung", "tây mỗ", "đại mỗ",
               "dương nội", "cự khối", "mỹ đình", "linh đàm", "đại kim", "vĩnh tuy", "tam trinh", "phú đô",
               "đức thượng", "văn khê", "giáp bát", "nhật tân", "phú thượng", "trương định",
               "phương canh", "quang minh", "lai xá", "văn quán", "hoàng cầu", "thượng đình", "royal city",
               "mễ trì", "đông la", "di trạch", "lạc thị", "ngọc liệp", "vân la", "hồng vân", "cổ loa",
               "trung kính", "vinhomes ocean park", "ocean park", "liên phương", "seraphin"],
    "hồ chí minh": ["thủ đức", "thành phố thủ đức", "thu duc", "thu duc city", "quận 1", "quận 2", "quận 3",
                    "quận 4", "quận 5", "quận 6", "quận 7", "quận 8", "quận 9", "quận 10", "quận 11",
                    "quận 12", "district 1", "district 2", "district 3", "district 4", "district 5",
                    "district 7", "district 10", "bình thạnh", "nhà bè", "củ chi", "cu chi", "tân bình",
                    "hóc môn", "bình tân", "binh tân", "gò vấp", "tân phú", "phú nhuận", "bình chánh",
                    "cần giờ", "tân định", "bến nghé", "thảo điền", "linh xuân", "tân chánh hiệp", "tân tạo",
                    "bình thọ", "phú mỹ hưng", "tân thuận", "tân thới nhì", "tân sơn nhì", "bình lợi",
                    "phước thiện", "tân cảng",
                    "sala urban area", "lakeview city", "bình hòa", "ho chi minh",
                    # Bình Dương cũ
                    "dĩ an", "thuận an", "thủ dầu một", "bến cát", "tân uyên", "bắc tân uyên", "bàu bàng",
                    "dầu tiếng", "phú giáo", "đồng an", "vsip bình dương",
                    # Bà Rịa - Vũng Tàu cũ
                    "phú mỹ", "châu đức", "xuyên mộc", "long điền", "đất đỏ", "côn đảo", "hồ tràm",
                    "tóc tiên"],
    "hải phòng": ["hồng bàng", "lê chân", "ngô quyền", "hải an", "kiến an", "dương kinh", "đồ sơn",
                  "thủy nguyên", "an dương", "tiên lãng", "vĩnh bảo", "cát hải", "kiến thụy",
                  "cẩm giàng", "chí linh", "kinh môn", "kẻ sặt", "nam sách", "kim thành", "gia lộc",
                  "thanh hà", "tứ kỳ", "ninh giang", "thanh miện", "bình giang", "lai cách"],
    "bắc ninh": ["từ sơn", "quế võ", "yên phong", "tiên du", "gia bình", "lương tài", "thuận thành",
                 "khắc niệm", "nếnh", "việt yên", "lạng giang", "yên dũng", "hiệp hòa", "lục nam", "tân yên",
                 "đình trám", "quang châu", "vân trung", "vsip bắc ninh"],
    "hưng yên": ["mỹ hào", "yên mỹ", "văn giang", "văn lâm", "ân thi", "kim động", "khoái châu", "phù cừ",
                 "tiên lữ", "đông hưng", "vũ thư", "tiền hải", "hưng hà", "quỳnh phụ", "kiến xương",
                 "thái thụy", "tân quang", "như quỳnh", "phố nối", "nghĩa trụ", "ecopark"],
    "ninh bình": ["tam điệp", "hoa lư", "phủ lý", "duy tiên", "kim bảng", "nam trực", "ý yên", "giao thủy",
                  "hải hậu", "xuân trường", "thanh liêm", "lý nhân", "bình lục", "gia viễn", "nho quan",
                  "yên khánh", "kim sơn", "yên mô"],
    "phú thọ": ["việt trì", "vĩnh yên", "phúc yên", "bình xuyên", "tam đảo", "vĩnh tường", "yên lạc",
                "tam dương", "lập thạch", "sông lô", "lương sơn", "mai châu", "thanh thủy",
                "lâm thao", "đoan hùng"],
    "quảng ninh": ["hạ long", "cẩm phả", "móng cái", "uông bí", "đông triều", "quảng yên", "bãi cháy",
                   "ba chẽ", "vân đồn", "tiên yên", "đảo rều", "việt hưng"],
    "thanh hóa": ["bỉm sơn", "ngọc lặc", "nghi sơn", "sầm sơn", "thiệu hóa", "nông cống", "bá thước",
                  "tĩnh gia", "đông sơn", "hoằng hóa", "quảng xương"],
    "nghệ an": ["vinh", "thành phố vinh", "nghi lộc", "hưng nguyên", "nghĩa đàn", "quế phong", "cửa lò",
                "diễn châu", "quỳnh lưu", "thái hòa", "đô lương", "yên thành", "hưng tây", "ecopark vinh"],
    "hà tĩnh": ["kỳ anh", "hồng lĩnh", "hương khê", "cẩm xuyên", "thạch hà", "vũng áng"],
    "quảng trị": ["đồng hới", "đông hà", "ba đồn", "bố trạch", "lệ thủy"],
    "huế": ["hương trà", "hương thủy", "phú lộc", "phú vang", "quảng điền"],
    "đà nẵng": ["hải châu", "thanh khê", "sơn trà", "ngũ hành sơn", "liên chiểu", "cẩm lệ", "hòa vang",
                "bà nà", "bà nà hills", "tam kỳ", "hội an", "điện bàn", "núi thành", "thăng bình",
                "duy xuyên", "đông giang", "đại lộc", "chu lai", "hòa khánh"],
    "quảng ngãi": ["ngọc hồi", "dung quất", "bình sơn", "đức phổ", "dakchung", "đắk glei"],
    "gia lai": ["pleiku", "an khê", "krông pa", "quy nhơn", "an nhơn", "hoài nhơn", "bồng sơn", "phù cát",
                "tây sơn", "chư sê", "nhơn hội", "hoài tân"],
    "khánh hòa": ["nha trang", "cam ranh", "diên khánh", "vạn ninh", "khánh sơn", "ninh hòa",
                  "phan rang", "phan rang tháp chàm", "phan rang - tháp chàm", "ninh hải", "thuận bắc"],
    "lâm đồng": ["đà lạt", "bảo lộc", "đơn dương", "đức trọng", "lâm hà", "lạc dương", "đạ huoai", "di linh",
                 "phan thiết", "đức linh", "la gi", "hàm thuận", "tuy phong", "mũi né", "gia nghĩa"],
    "đắk lắk": ["buôn ma thuột", "buôn hồ", "cư kuin", "dray bhăng", "krông búk", "ea kar", "tuy hòa",
                "tây hòa", "sông cầu", "đông hòa"],
    "đồng nai": ["biên hòa", "long khánh", "long thành", "nhơn trạch", "trảng bom", "vĩnh cửu", "định quán",
                 "xuân lộc", "cẩm mỹ", "đồng xoài", "bù đốp", "chơn thành",
                 "bình long", "hớn quản", "lộc an", "long thọ", "tam phước", "amata", "sân bay long thành"],
    "tây ninh": ["tân an", "bến lức", "cần giuộc", "đức hòa", "thủ thừa", "cần đước", "trảng bàng",
                 "hòa thành", "gò dầu"],
    "cần thơ": ["cái răng", "ninh kiều", "bình thủy", "ô môn", "thốt nốt", "cờ đỏ", "trần đề", "vị thanh",
                "ngã bảy", "long mỹ"],
    "vĩnh long": ["long hồ", "bình minh"],
    "đồng tháp": ["sa đéc", "cao lãnh", "hồng ngự", "mỹ tho", "cai lậy", "cái bè", "chợ gạo", "gò công",
                  "tân phước", "tháp mười"],
    "cà mau": ["giá rai", "năm căn"],
    "an giang": ["rạch giá", "phú quốc", "hà tiên", "châu đốc", "long xuyên", "giồng riềng", "giống riềng",
                 "chợ mới", "an thới", "meyhome capital phú quốc"],
    "lào cai": ["sa pa", "sapa", "bắc hà", "nghĩa lộ", "văn bàn", "bảo thắng"],
    "thái nguyên": ["sông công", "phổ yên", "đại từ"],
    "sơn la": ["mộc châu"],
    "điện biên": ["điện biên phủ"],
}
# Địa điểm nước ngoài (không ánh xạ tỉnh) và "toàn quốc".
FOREIGN_LOCATIONS = {
    "san francisco", "new york", "seattle", "nhật bản", "đức", "tokyo", "mozambique", "wa", "mountain view",
    "ca", "ny", "london", "singapore", "berlin", "lào", "sekong", "nọng hét", "xiêng khoảng", "saitama",
    "nước ngoài", "mỹ", "hàn quốc", "trung quốc", "đài loan", "campuchia", "philippines", "anh", "úc",
    "công trình thủy điện namneun1",
}
NATIONWIDE = {"toàn quốc", "việt nam", "nhiều nơi", "nhiều tỉnh"}


def _loc_key(s):
    s = strip_accents(unicodedata.normalize("NFC", s).lower())
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return _WS.sub(" ", s).strip()


def _build_loc_index():
    idx = {}

    def add(name, prov):
        k = _loc_key(name)
        if k in idx and idx[k] != prov:
            raise ValueError(f"xung đột khoá địa danh: {name!r} -> {idx[k]} / {prov}")
        idx[k] = prov

    for new, olds in PROVINCE_MERGE_2025.items():
        add(new, new)
        for o in olds:
            add(o, new)
    for prov, names in LOCALITY_TO_PROVINCE.items():
        assert prov in PROVINCE_MERGE_2025, prov
        for n in names:
            add(n, prov)
    return idx


LOC_INDEX = _build_loc_index()
_FOREIGN_KEYS = {_loc_key(x) for x in FOREIGN_LOCATIONS}
_NATION_KEYS = {_loc_key(x) for x in NATIONWIDE}
# tên >= 2 âm tiết, dùng cho so khớp chuỗi con (dài trước)
_SUBSTR_KEYS = sorted([k for k in LOC_INDEX if " " in k], key=len, reverse=True)
_SUBSTR_RE = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in _SUBSTR_KEYS) + r")\b")
_FOREIGN_SUB_RE = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in sorted(_FOREIGN_KEYS, key=len, reverse=True) if " " in k or len(k) > 3) + r")\b")

_LOC_SPLIT = re.compile(r"\s*(?:,|;|\||&|\(|\)|:|\s[-–]\s|\bvà\b|\bhoặc\b|\band\b)\s*")
_ADMIN_PREFIX = re.compile(
    r"^(?:thành phố|tp\.?|t\.p\.?|tỉnh|huyện|thị xã|tx\.?|thị trấn|tt\.?|quận(?=\s+\D)|phường|p\.|xã|"
    r"khu công nghiệp|kcn|cụm công nghiệp|cụm cn|khu đô thị|khu đô thi|kđt|khu chế xuất|thôn|ấp)\s*")
_NOISE_TOKEN = re.compile(r"^(?:\d+[\s\-+]*\d*|\d+ nơi khác|phường|quận|ấp|xã|\{\{.*)$")


def map_provinces(location, detail=False):
    """Chuỗi địa điểm thô -> list tỉnh/thành mới (duy nhất, theo thứ tự xuất hiện).

    detail=True trả về dict {provinces, unmapped, foreign, nationwide, noise} để thống kê.
    Cách làm: tách theo , ; & ( ) : " - " "và" "hoặc"; bỏ tiền tố hành chính (tp, tỉnh, huyện,
    quận <chữ>, phường, kcn...); tra bảng (so khớp không dấu); nếu không thấy thì tìm tên
    >= 2 âm tiết xuất hiện trong token (vd "khu đô thị ... phú quốc" -> an giang).
    """
    raw = norm_text(location, lower=True)
    raw = re.sub(r"[\[\]'\"{}]", " ", raw)
    provs, unmapped, noise = [], [], []
    foreign = nationwide = False
    for tok in _LOC_SPLIT.split(raw):
        tok = tok.strip(" .-–")
        if not tok:
            continue
        t2 = _ADMIN_PREFIX.sub("", tok).strip(" .-–")
        if not t2 or _NOISE_TOKEN.match(t2):
            noise.append(tok)
            continue
        k = _loc_key(t2)
        k_full = _loc_key(tok)
        prov = LOC_INDEX.get(k) or LOC_INDEX.get(k_full)
        if prov is None:
            if k in _FOREIGN_KEYS or k_full in _FOREIGN_KEYS or _FOREIGN_SUB_RE.search(k_full):
                foreign = True
                continue
            if k in _NATION_KEYS:
                nationwide = True
                continue
            m = _SUBSTR_RE.search(k_full)
            if m:
                prov = LOC_INDEX[m.group(0)]
        if prov is None:
            if not k:
                noise.append(tok)
            else:
                unmapped.append(tok)
            continue
        if prov not in provs:
            provs.append(prov)
    if detail:
        return {"provinces": provs, "unmapped": unmapped, "foreign": foreign,
                "nationwide": nationwide, "noise": noise}
    return provs


# ---------------------------------------------------------------------------
# Bậc học tối thiểu
# ---------------------------------------------------------------------------
# Mỗi bậc một regex (áp dụng trên văn bản chữ thường, NFC). Lấy bậc THẤP NHẤT được nhắc tới
# (ngữ nghĩa "X trở lên" / "từ X trở lên" -> X là mức tối thiểu; "cao đẳng, đại học" -> cao đẳng).
# Ngoại lệ:
#  - nhắc tới trong mệnh đề "ưu tiên ..." không phải yêu cầu tối thiểu: bị bỏ qua; nếu CHỈ có
#    các đề cập dạng ưu tiên thì kết quả là "khong_yeu_cau" (source = "preferred_only");
#  - "lao động phổ thông", "thi đại học/ôn thi/luyện thi" bị bỏ trước khi so khớp;
#  - thcs/thpt trong mệnh đề nói về việc dạy học ("giáo viên", "dạy", "học sinh", "gia sư") bị bỏ;
#  - "sau đại học"/"trên đại học" -> thạc sĩ;
#  - "cấp 2/3" trong mệnh đề về chứng chỉ hành nghề/hạng bị bỏ; mệnh đề "là điểm cộng/lợi thế"
#    được xử lý như "ưu tiên";
#  - "kỹ sư", "bác sĩ" chỉ tính khi nằm trong cột qualifications (trong mô tả dễ là chức danh);
#  - "sơ cấp" (nghề) không được ánh xạ.
#  - Không thấy gì -> "khong_yeu_cau" (enum gộp "không yêu cầu / không rõ").
EDU_PATTERNS = [
    ("khong_yeu_cau", re.compile(r"không (?:yêu cầu|cần|đòi hỏi)\s*(?:về\s*)?(?:bằng cấp|trình độ|học vấn|bằng)"
                                 r"|không yêu cầu (?:tốt nghiệp)|biết đọc,? biết viết")),
    ("thcs", re.compile(r"\bthcs\b|trung học cơ sở|\bcấp (?:2|ii)\b|\blớp 9\b|\b9/12\b")),
    ("thpt", re.compile(r"\bthpt\b|trung học phổ thông|tốt nghiệp phổ thông|phổ thông trung học|\bptth\b"
                        r"|\bcấp (?:3|iii)\b|\blớp 12\b|\b12/12\b|bổ túc|high school|\bged\b")),
    ("trung_cap", re.compile(r"trung cấp|trung học chuyên nghiệp|\bthcn\b")),
    ("cao_dang", re.compile(r"cao đẳng|\bcđ\b|associate degree")),
    ("dai_hoc", re.compile(r"đại học|\bđh\b|cử nhân|bachelor|university degree|college degree|undergraduate"
                           r"|bằng kỹ sư|tốt nghiệp kỹ sư|tốt nghiệp bác sĩ|bằng bác sĩ")),
    ("thac_si", re.compile(r"thạc s[ĩỹ]|cao học|\bths\b|master'?s?\s+degree|master of (?:science|arts|business|engineering)"
                          r"|\bmba\b|\bm\.?sc\b")),
    ("tien_si", re.compile(r"tiến s[ĩỹ]|\bph\.?d\b|doctorate")),
]
_EDU_QUAL_ONLY = [("dai_hoc", re.compile(r"\bkỹ sư\b|\bkĩ sư\b|\bbác sĩ\b|\bdược sĩ đại học\b"))]
_EDU_REMOVE = re.compile(r"lao động phổ thông|(?:ôn |luyện |)thi (?:đại học|cao đẳng|thpt|vào lớp 10|tốt nghiệp)"
                         r"|tuyển sinh đại học")
_EDU_POSTGRAD = re.compile(r"sau đại học|trên đại học")
_TEACHING = re.compile(r"giáo viên|giảng dạy|\bdạy\b|học sinh|gia sư|ôn luyện|kèm cặp|\bkèm\b")
_CLAUSE_SPLIT = re.compile(r"[\n;.!?•]|\s-\s")
# "cấp 2/3" trong ngữ cảnh chứng chỉ hành nghề ("chứng chỉ ... hạng/cấp II") không phải bậc học
_CERT_CTX = re.compile(r"chứng chỉ|hành nghề|giấy phép|\bhạng\b|bậc thợ")
# mệnh đề nêu điều kiện cộng điểm -> coi như "ưu tiên" (không phải yêu cầu tối thiểu)
_PLUS_CTX = re.compile(r"điểm cộng|là (?:một )?lợi thế|is a plus|nice to have|\bpreferred\b")


def _edu_mentions(text, qual_only_patterns=False):
    found = []  # (level, preferred)
    for clause in _CLAUSE_SPLIT.split(text):
        c = clause.strip()
        if not c:
            continue
        c = _EDU_REMOVE.sub(" ", c)
        c = _EDU_POSTGRAD.sub(" thạc sĩ ", c)
        teaching = bool(_TEACHING.search(c))
        pats = EDU_PATTERNS + (_EDU_QUAL_ONLY if qual_only_patterns else [])
        for lv, pat in pats:
            for m in pat.finditer(c):
                if lv in ("thcs", "thpt") and (teaching or (m.group(0).startswith("cấp") and _CERT_CTX.search(c))):
                    continue
                pref = "ưu tiên" in c[:m.start()] or bool(_PLUS_CTX.search(c))
                found.append((lv, pref))
    return found


def infer_education_level(qualifications, requirements_text="", return_detail=False):
    """Suy ra bậc học tối thiểu (một giá trị trong EDU_LEVELS) từ qualifications + requirements_text."""
    quals = qualifications if isinstance(qualifications, (list, tuple)) else parse_list(qualifications)
    q_text = "\n".join(norm_text(x, lower=True) for x in quals)
    r_text = norm_multiline(requirements_text).lower()
    found = _edu_mentions(q_text, qual_only_patterns=True) + _edu_mentions(r_text)
    req = [lv for lv, pref in found if not pref]
    level = min(req, key=EDU_RANK.get) if req else "khong_yeu_cau"
    if return_detail:
        src = "required" if req else ("preferred_only" if found else "none")
        return level, {"mentions": sorted(set(found)), "source": src}
    return level


# ---------------------------------------------------------------------------
# ID
# ---------------------------------------------------------------------------
def make_jd_id(job_title, description):
    """vj_ + 10 ký tự đầu md5(title + '\\n' + description), mỗi phần đã NFC + gộp khoảng trắng."""
    key = norm_ws(unicodedata.normalize("NFC", str(job_title))) + "\n" + norm_ws(unicodedata.normalize("NFC", str(description)))
    return "vj_" + hashlib.md5(key.encode("utf-8")).hexdigest()[:10]


def desc_group_key(description):
    """Khoá cụm gần-trùng: mô tả NFC, chữ thường, bỏ ký tự không phải chữ/số, gộp khoảng trắng."""
    s = unicodedata.normalize("NFC", str(description or "")).lower()
    s = re.sub(r"[^\w]+", " ", s)
    s = _WS.sub(" ", s).strip()
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:12]
