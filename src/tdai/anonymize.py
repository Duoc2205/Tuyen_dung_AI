"""Ẩn danh CV bằng quy tắc (regex). BÁN TỰ ĐỘNG: luôn kiểm tra lại bằng mắt.

Cách dùng:
  python -m tdai.anonymize --cv-dir data/raw_cv_vi --out-dir data/anon_cv --map data/private/id_map.csv
  (tùy chọn) --names data/private/names.txt   # mỗi dòng một họ tên cần che

Đầu ra: cv_0001.txt, cv_0002.txt ... (văn bản đã ẩn danh) và file ánh xạ id -> tên file gốc.
File ánh xạ và thư mục raw_cv KHÔNG được commit lên GitHub.
"""
import argparse, csv, re, unicodedata
from collections import Counter
from pathlib import Path
from .readers import SUPPORTED, read_any

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL = re.compile(r"(?:https?://|www\.)\S+|(?:linkedin|facebook|github|zalo|tiktok|instagram)\.[\w./-]+", re.I)
# số điện thoại VN: 0xxxxxxxxx, +84xxxxxxxxx, 84xxxxxxxxx (cho phép dấu cách, chấm, gạch)
PHONE = re.compile(r"(?<!\d)\(?(?:\+?84|0)\)?(?:[\s.\-]?\d){8,10}(?!\d)")  # cả "(+84) 900-000-016"
ID_NUM = re.compile(r"(?<!\d)\d{12}(?!\d)|(?<!\d)\d{9}(?!\d)")  # CCCD 12 số, CMND 9 số
DATE = r"\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{2,4}|\d{1,2}\s*tháng\s*\d{1,2}\s*,?\s*năm\s*\d{4}"  # cả "22 tháng 7 năm 2003"
# ngày sinh đầy đủ hoặc chỉ năm sinh ("Năm sinh: 2004", "Year of birth: 2004")
DOB = re.compile(r"((?:ngày\s*sinh|sinh\s*ngày|năm\s*sinh|sinh\s*năm|date\s*of\s*birth|year\s*of\s*birth|dob|birthday|born)\s*[:\-]?\s*)"
                 r"(?:" + DATE + r"|(?:19|20)\d{2}(?!\d))", re.I)
ADDR_LINE = re.compile(r"^(\s*(?:địa\s*chỉ|address|nơi\s*ở|chỗ\s*ở|quê\s*quán)\s*[:\-]\s*).+$", re.I | re.M)
# thuộc tính nhạy cảm không liên quan năng lực (kiểm định công bằng: scripts/eval/eval_fairness.py) — nhãn ở đầu dòng
# hoặc sau "|" (CV hai cột), tránh che câu trong nội dung như "Chăm sóc sức khỏe: ..."
SENSITIVE = re.compile(r"((?:^|(?<=\|))[ \t]*(?:giới\s*tính|gender|sex|tình\s*trạng\s*hôn\s*nhân|hôn\s*nhân|marital\s*status|"
                       r"dân\s*tộc|ethnicity|tôn\s*giáo|religion|chiều\s*cao|cân\s*nặng|height|weight|"
                       r"tình\s*trạng\s*sức\s*khỏe|tuổi|age)[ \t]*[:\-][ \t]*)[^|\n]+", re.I | re.M)
AGE = re.compile(r"(?<!\d)\d{2}\s*tuổi\b", re.I)  # "Nam, 24 tuổi"
NAME_LINE = re.compile(r"^(\s*(?:họ\s*(?:và)?\s*tên|full\s*name|name)\s*[:\-]\s*).+$", re.I | re.M)


# họ tên trong câu giới thiệu: "Tôi là Nguyễn Văn A", "Mình tên Lê Thị B", "My name is ..."
UP = "A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
INTRO_NAME = re.compile(r"((?i:(?:tôi|mình|em|tên tôi|tên mình|tên em)\s+(?:là|tên(?:\s+là)?)\s+|(?:my name is|i am|i'm)\s+))"
                        rf"([{UP}][\wÀ-ỹ]*(?:\s+[{UP}][\wÀ-ỹ]*){{1,4}})")  # chỉ phần mở đầu không phân biệt hoa thường
# tiêu đề mục viết hoa (THÔNG TIN CÁ NHÂN...) trông giống họ tên -> không che
SECTION_WORDS = re.compile(r"\b(thông tin|liên hệ|cá nhân|kinh nghiệm|học vấn|kỹ năng|kĩ năng|mục tiêu|chứng chỉ|dự án|"
                           r"giải thưởng|hoạt động|sở thích|người tham chiếu|tham khảo|giới thiệu|tóm tắt|"
                           r"contact|profile|summary|experience|education|skills|objective|projects|references)\b", re.I)


def _fold(ch: str) -> str:
    """Bỏ dấu một ký tự (giữ độ dài chuỗi để ánh xạ vị trí): 'Ễ' -> 'e', 'đ' -> 'd'."""
    base = unicodedata.normalize("NFD", ch)[0]
    return {"đ": "d", "Đ": "d"}.get(ch, base).lower()


def mask_known_name(text: str, name: str) -> tuple[str, int]:
    """Che họ tên đã biết, không phân biệt hoa thường và có/không dấu (tài khoản gõ "Huynh Minh Binh" vẫn che được
    "HUỲNH MINH BÌNH" trong CV và ngược lại)."""
    key = re.sub(r"\s+", " ", "".join(_fold(c) for c in name.strip()))
    if len(key) < 3:
        return text, 0
    folded = "".join(_fold(c) for c in text)
    pat = re.compile(r"(?<![\w])" + r"\s+".join(map(re.escape, key.split(" "))) + r"(?![\w])")
    out, last, n = [], 0, 0
    for m in pat.finditer(folded):
        out += [text[last:m.start()], "[NAME]"]
        last, n = m.end(), n + 1
    return "".join(out) + text[last:], n


def looks_like_name(line):
    words = line.strip().split()
    if not (2 <= len(words) <= 5):
        return False
    if any(ch.isdigit() or ch in "@/:|,().;!?&" for ch in line):
        return False
    return all(w[0].isalpha() and w[0].isupper() for w in words)  # họ tên: mọi từ viết hoa chữ đầu


def starts_with_surname(line):
    """Từ đầu là họ phổ biến của người Việt (so không phân biệt hoa thường, có/không dấu)."""
    w = line.strip().split()
    return bool(w) and "".join(_fold(c) for c in w[0]) in SURNAMES_FOLDED


# "Nguyễn Văn A - Java Developer", "NGUYỄN VĂN A | Kế toán"
NAME_DASH_TITLE = re.compile(r"^(\s*)([^\-–|:]+?)(\s+[\-–|]\s+.+)$")


# dòng chức danh viết hoa (DATA ANALYST, KỸ SƯ PHẦN MỀM) trông giống họ tên -> không che
JOB_WORDS = re.compile(r"\b(developer|engineer|analyst|intern|tester|designer|manager|lead|scientist|admin|"
                       r"specialist|consultant|assistant|nhân viên|kỹ sư|chuyên viên|thực tập|lập trình|"
                       r"trưởng|giám đốc|kế toán|giáo viên|trợ giảng|sinh viên)\b", re.I)


def anonymize(text, known_names=(), header_name=True):
    """header_name=False: bỏ heuristic "dòng đầu là họ tên" (dành cho tin nhắn chat, không phải CV)."""
    stats = Counter()

    def sub(pattern, repl, s, key, flags=0):
        s, n = pattern.subn(repl, s)
        stats[key] += n
        return s

    text = sub(EMAIL, "[EMAIL]", text, "email")
    text = sub(URL, "[URL]", text, "url")
    text = sub(DOB, r"\1[DOB]", text, "dob")
    text = sub(PHONE, "[PHONE]", text, "phone")
    text = sub(ID_NUM, "[ID]", text, "id")
    text = sub(ADDR_LINE, r"\1[ADDRESS]", text, "address")
    text = sub(SENSITIVE, r"\1[SENSITIVE]", text, "sensitive")
    text = sub(AGE, "[AGE]", text, "age")
    text = sub(NAME_LINE, r"\1[NAME]", text, "name")
    # họ tên đã biết trước (tên tài khoản / names.txt) — không phân biệt dấu
    owner_found = 0  # đã che được tên chủ CV (theo tên đã biết / câu giới thiệu) -> không đoán thêm
    for nm in sorted(set(known_names), key=len, reverse=True):
        if nm and nm.strip():
            text, n = mask_known_name(text, nm)
            stats["name"] += n
            owner_found += n
    def intro(m):  # "Tôi là Sinh Viên Năm Cuối" không phải họ tên
        if JOB_WORDS.search(m.group(2)):
            return m.group(0)
        nonlocal owner_found
        stats["name"] += 1
        owner_found += 1
        return m.group(1) + "[NAME]"
    text = INTRO_NAME.sub(intro, text)
    # heuristic: dòng đầu có dạng họ tên — chỉ khi phần đầu CV chưa có tên nào được che
    # (nếu không sẽ che nhầm dòng kế tiếp: chức danh, "THÔNG TIN CÁ NHÂN"...)
    lines = text.split("\n")
    if header_name and not owner_found:
        cand = []  # (ưu tiên, chỉ số dòng, thay thế): dòng bắt đầu bằng họ người Việt được ưu tiên hơn
        for i, ln in enumerate(lines[:6]):
            if not ln.strip() or "[" in ln or SECTION_WORDS.search(ln):
                continue
            m = NAME_DASH_TITLE.match(ln)
            if m and looks_like_name(m.group(2)) and starts_with_surname(m.group(2)):
                cand.append((0, i, m.group(1) + "[NAME]" + m.group(3)))
            elif looks_like_name(ln) and not JOB_WORDS.search(ln):
                cand.append((0 if starts_with_surname(ln) else 1, i, "[NAME]"))
        if cand:
            _, i, new = min(cand)
            lines[i] = new
            stats["name"] += 1
    return "\n".join(lines), stats


# Quy tắc bổ sung cho CV thật (chạy TRƯỚC anonymize)
# (?<!\w): "TS" không khớp đuôi "IELTS"; [ \t] thay \s: không vượt sang dòng sau (tránh che "THÔNG TIN CÁ NHÂN")
REF_NAME = re.compile(r"(?<!\w)((?:GVCN|GVHD|Mr\.?|Mrs\.?|Ms\.?|Th\.?S\.?|TS\.?|PGS\.?|MSc\.?|Dr\.?)[ \t]*:?[ \t]*)"
                      r"([A-ZĐÀ-Ỹ][\wÀ-ỹ]+(?:[ \t]+[A-ZĐÀ-Ỹ][\wÀ-ỹ]+){1,3})")
HOUSE = re.compile(r"\b(?:Số\s*nhà|Số|Ngõ|Ngách|Hẻm|Tổ|Kiệt)\s*\d+[A-Za-z]?\s*,?\s*", re.I)
STREET_NO = re.compile(r"(?<![\w/.:-])\d{1,4}\s+(?=(?:đường\s+)?[A-ZĐ][a-zà-ỹ]+\s+[A-ZĐ][a-zà-ỹ]+\s*,)")
STUDENT_ID = re.compile(r"(MSSV|Mã\s*sinh\s*viên|Student\s*ID)\s*:?\s*\d{6,12}", re.I)
BARE_DOB = re.compile(r"(?<!\d)(?:0?[1-9]|[12]\d|3[01])/(?:0?[1-9]|1[0-2])/(?:19[6-9]\d|200\d)(?!\d)")


SURNAME_ONLY = {"Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý",
                "Mạc", "Đinh", "Trịnh", "Đào", "Lương", "Mai", "Cao", "Tạ", "Lâm", "Kiều", "Chu", "Hà", "Tô", "Vương"}
SURNAMES_FOLDED = {"".join(_fold(c) for c in x) for x in SURNAME_ONLY}


def undouble(line):
    """'TThhảảoo VVii' -> 'Thảo Vi' (font nhân đôi ký tự khi trích PDF)."""
    s = line.strip()
    if len(s) >= 4 and len(s) % 2 == 0 and s[::2] == s[1::2]:
        return s[::2]
    words = s.split(" ")
    if len(words) > 1 and all(len(w) >= 2 and len(w) % 2 == 0 and w[::2] == w[1::2] for w in words if w):
        return " ".join(w[::2] for w in words)
    return line


def pre_anonymize(text):
    st = Counter()
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)  # ký tự điều khiển từ icon PDF
    # PDF Canva: dấu thanh rời / lặp ("Nguyễn ̃ Thị ̣Thúy"). Sau NFC, tiếng Việt đúng không còn dấu kết hợp nào.
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[̀-ͯ]", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    lines = [undouble(l) for l in text.split("\n")]
    for i in range(min(6, len(lines))):  # dòng chỉ có một họ (tên bị tách dòng do bố cục)
        if lines[i].strip() in SURNAME_ONLY:
            lines[i] = "[NAME]"; st["name_part"] += 1
    text = "\n".join(lines)
    for pat, repl, key in [(STUDENT_ID, r"\1: [ID]", "student_id"), (BARE_DOB, "[DOB]", "dob"),
                           (REF_NAME, r"\1[NAME]", "ref_name"), (HOUSE, "", "house_no"), (STREET_NO, "", "street_no")]:
        text, n = pat.subn(repl, text)
        st[key] += n
    return text, st



def anonymize_cv(text, known_names=()):
    """Ẩn danh đầy đủ một CV: chuẩn hóa + quy tắc CV thật + quy tắc chung. Trả (text, thống kê)."""
    text, st0 = pre_anonymize(text)
    text, st = anonymize(text, known_names)
    st.update(st0)
    return text, st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--map", required=True, help="file CSV lưu ánh xạ id -> tên file gốc (giữ riêng tư)")
    ap.add_argument("--names", help="file txt: mỗi dòng một họ tên cần che")
    a = ap.parse_args()

    names = []
    if a.names:
        names = Path(a.names).read_text(encoding="utf-8").splitlines()
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    Path(a.map).parent.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in Path(a.cv_dir).rglob("*") if p.suffix.lower() in SUPPORTED)
    total = Counter()
    with open(a.map, "w", newline="", encoding="utf-8") as fm:
        w = csv.writer(fm); w.writerow(["id", "original_file"])
        for i, f in enumerate(files, 1):
            cid = f"cv_{i:04d}"
            try:
                text, _ = read_any(f)
            except Exception as e:
                print(f"[LỖI] {f.name}: {type(e).__name__}"); continue
            clean, st = anonymize(text, names)
            (out / f"{cid}.txt").write_text(clean, encoding="utf-8")
            w.writerow([cid, f.name]); total.update(st)
            print(f"{cid}: " + ", ".join(f"{k}={v}" for k, v in st.items()))
    print("\nTỔNG:", dict(total))
    print("Việc cần làm tiếp: mở vài file trong", out, "để kiểm tra còn sót tên, địa chỉ, tên trường/công ty gây nhận diện.")


if __name__ == "__main__":
    main()
