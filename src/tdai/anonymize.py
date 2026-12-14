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
PHONE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?!\d)")
ID_NUM = re.compile(r"(?<!\d)\d{12}(?!\d)|(?<!\d)\d{9}(?!\d)")  # CCCD 12 số, CMND 9 số
DATE = r"\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{2,4}"
# ngày sinh đầy đủ hoặc chỉ năm sinh ("Năm sinh: 2004", "Year of birth: 2004")
DOB = re.compile(r"((?:ngày\s*sinh|sinh\s*ngày|năm\s*sinh|date\s*of\s*birth|year\s*of\s*birth|dob|birthday|born)\s*[:\-]?\s*)"
                 r"(?:" + DATE + r"|(?:19|20)\d{2}(?!\d))", re.I)
ADDR_LINE = re.compile(r"^(\s*(?:địa\s*chỉ|address|nơi\s*ở|chỗ\s*ở|quê\s*quán)\s*[:\-]\s*).+$", re.I | re.M)
NAME_LINE = re.compile(r"^(\s*(?:họ\s*(?:và)?\s*tên|full\s*name|name)\s*[:\-]\s*).+$", re.I | re.M)


def looks_like_name(line):
    words = line.strip().split()
    if not (2 <= len(words) <= 5):
        return False
    if any(ch.isdigit() or ch in "@/:|,()" for ch in line):
        return False
    return all(w[0].isalpha() for w in words)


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
    text = sub(NAME_LINE, r"\1[NAME]", text, "name")
    # họ tên đã biết trước (khuyến nghị: nhập tên chủ CV vào names.txt)
    for nm in sorted(set(known_names), key=len, reverse=True):
        if nm.strip():
            pat = re.compile(re.escape(nm.strip()), re.I)
            text = sub(pat, "[NAME]", text, "name")
    # heuristic: dòng đầu tiên có dạng họ tên
    lines = text.split("\n")
    for i, ln in enumerate(lines[:6] if header_name else []):
        if ln.strip() and "[" not in ln and not JOB_WORDS.search(ln) and looks_like_name(ln):
            lines[i] = "[NAME]"
            stats["name"] += 1
            break
    return "\n".join(lines), stats


# Quy tắc bổ sung cho CV thật (chạy TRƯỚC anonymize)
REF_NAME = re.compile(r"((?:GVCN|GVHD|Mr\.?|Mrs\.?|Ms\.?|Th\.?S\.?|TS\.?|PGS\.?|MSc\.?|Dr\.?)\s*:?\s*)"
                      r"([A-ZĐÀ-Ỹ][\wÀ-ỹ]+(?:\s+[A-ZĐÀ-Ỹ][\wÀ-ỹ]+){1,3})")
HOUSE = re.compile(r"\b(?:Số\s*nhà|Số|Ngõ|Ngách|Hẻm|Tổ|Kiệt)\s*\d+[A-Za-z]?\s*,?\s*", re.I)
STREET_NO = re.compile(r"(?<![\w/.:-])\d{1,4}\s+(?=(?:đường\s+)?[A-ZĐ][a-zà-ỹ]+\s+[A-ZĐ][a-zà-ỹ]+\s*,)")
STUDENT_ID = re.compile(r"(MSSV|Mã\s*sinh\s*viên|Student\s*ID)\s*:?\s*\d{6,12}", re.I)
BARE_DOB = re.compile(r"(?<!\d)(?:0?[1-9]|[12]\d|3[01])/(?:0?[1-9]|1[0-2])/(?:19[6-9]\d|200\d)(?!\d)")


SURNAME_ONLY = {"Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý",
                "Mạc", "Đinh", "Trịnh", "Đào", "Lương", "Mai", "Cao", "Tạ", "Lâm", "Kiều", "Chu", "Hà", "Tô", "Vương"}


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