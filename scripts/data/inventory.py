"""Thống kê nhanh dữ liệu CV và JD. KHÔNG in ra thông tin cá nhân.

  python scripts/data/inventory.py --cv-dir data/raw_cv_vi --jd-csv external/VietJobs/data/VietJobs_sample.csv
Kết quả CV lưu ở inventory_cv.csv (dùng id băm thay vì tên file).
"""
import argparse, csv, hashlib, re, statistics as st
from pathlib import Path
from tdai.readers import read_any, SUPPORTED

VI_CHARS = set("ăâđêôơưàáạảãầấậẩẫằắặẳẵèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?!\d)")
URL = re.compile(r"https?://\S+|www\.\S+", re.I)
SECTIONS = {
    "education": r"học vấn|education|trình độ",
    "experience": r"kinh nghiệm|experience|work history",
    "skills": r"kỹ năng|skills|technical",
    "projects": r"dự án|projects?",
    "objective": r"mục tiêu|objective|summary|giới thiệu",
}


def guess_lang(text):
    letters = [c for c in text.lower() if c.isalpha()]
    if not letters:
        return "unknown"
    ratio = sum(c in VI_CHARS for c in letters) / len(letters)
    return "vi" if ratio > 0.03 else "en/other"


def inventory_cv(cv_dir):
    rows = []
    files = sorted(p for p in Path(cv_dir).rglob("*") if p.is_file())
    for f in files:
        ext = f.suffix.lower()
        if ext not in SUPPORTED:
            rows.append(dict(id=hashlib.md5(f.name.encode()).hexdigest()[:8], ext=ext, status="bỏ qua (định dạng chưa hỗ trợ)"))
            continue
        rid = hashlib.md5(f.name.encode()).hexdigest()[:8]
        try:
            text, pages = read_any(f)
        except Exception as e:
            rows.append(dict(id=rid, ext=ext, status=f"lỗi đọc: {type(e).__name__}")); continue
        low = text.lower()
        row = dict(id=rid, ext=ext, status="ok", pages=pages, chars=len(text), words=len(text.split()),
                   lang=guess_lang(text), possible_scan=len(text.strip()) < 100,
                   n_email=len(EMAIL.findall(text)), n_phone=len(PHONE.findall(text)), n_url=len(URL.findall(text)))
        for k, pat in SECTIONS.items():
            row["has_" + k] = bool(re.search(pat, low))
        rows.append(row)
    return rows


def summarize_cv(rows):
    ok = [r for r in rows if r.get("status") == "ok"]
    print(f"\n=== CV: {len(rows)} file, đọc được {len(ok)} ===")
    for ext in sorted({r['ext'] for r in rows}):
        print(f"  {ext or '(không đuôi)'}: {sum(r['ext']==ext for r in rows)}")
    bad = [r for r in rows if r.get("status") != "ok"]
    if bad:
        print(f"  Không đọc được / bỏ qua: {len(bad)}")
    if not ok:
        return
    print("  Ngôn ngữ:", {l: sum(r['lang'] == l for r in ok) for l in {r['lang'] for r in ok}})
    print(f"  Có thể là bản scan (ít chữ, cần OCR): {sum(r['possible_scan'] for r in ok)}")
    w = [r['words'] for r in ok]
    print(f"  Số từ mỗi CV: trung vị={st.median(w):.0f}, nhỏ nhất={min(w)}, lớn nhất={max(w)}")
    for k in SECTIONS:
        print(f"  Có mục '{k}': {sum(r['has_'+k] for r in ok)}/{len(ok)}")
    print(f"  CV còn chứa email/SĐT/URL (cần ẩn danh): {sum(r['n_email'] or r['n_phone'] or r['n_url'] for r in ok)}/{len(ok)}")


def inventory_jd(path):
    import pandas as pd
    df = pd.read_csv(path)
    print(f"\n=== JD: {path} ===")
    print(f"  Số dòng: {len(df)}, số cột: {df.shape[1]}")
    print("  Cột (kiểu, % thiếu):")
    for c in df.columns:
        print(f"    - {c}: {df[c].dtype}, thiếu {df[c].isna().mean()*100:.0f}%")
    text_cols = [c for c in df.columns if pd.api.types.is_string_dtype(df[c]) or df[c].dtype == object]
    for c in text_cols:
        lens = df[c].dropna().astype(str).str.split().str.len()
        if len(lens):
            print(f"  '{c}' số từ: trung vị={lens.median():.0f}, lớn nhất={lens.max()}")
    print("\n  Dòng đầu (cắt ngắn):")
    for c in df.columns:
        v = str(df.iloc[0][c]).replace("\n", " ")
        print(f"    {c}: {v[:120]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv-dir")
    ap.add_argument("--jd-csv")
    ap.add_argument("--out", default="inventory_cv.csv")
    a = ap.parse_args()
    if a.cv_dir:
        rows = inventory_cv(a.cv_dir)
        summarize_cv(rows)
        keys = sorted({k for r in rows for k in r})
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
        print("  Đã lưu chi tiết:", a.out)
    if a.jd_csv:
        inventory_jd(a.jd_csv)


if __name__ == "__main__":
    main()