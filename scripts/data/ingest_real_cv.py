"""Nạp CV thật xin được: đọc text (OCR nếu là bản scan) -> ẩn danh -> lưu văn bản đã ẩn danh.

  python scripts/data/ingest_real_cv.py [--cv-dir data/private/cv_raw] [--names data/private/names.txt]

Đầu ra
- data/processed/real_cv/text/real_XXXX.txt   văn bản ĐÃ ẩn danh (dùng cho các bước sau)
- data/private/real_cv_id_map.csv              ánh xạ real_XXXX -> file gốc (KHÔNG commit, không chia sẻ)
- data/processed/real_cv/ingest_stats.json
Ẩn danh bằng quy tắc nên LUÔN phải đọc lại bằng mắt; thêm họ tên còn sót vào --names rồi chạy lại.
"""
import argparse, csv, json, re, subprocess, tempfile, unicodedata
from collections import Counter
from pathlib import Path
from tdai.anonymize import anonymize, pre_anonymize
from tdai.readers import SUPPORTED, read_any, ocr_pdf
from inventory import guess_lang

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv-dir", default="data/private/cv_raw")
    ap.add_argument("--out-dir", default="data/processed/real_cv/text")
    ap.add_argument("--map", default="data/private/real_cv_id_map.csv")
    ap.add_argument("--names", help="file txt: mỗi dòng một họ tên cần che")
    a = ap.parse_args()
    names = Path(a.names).read_text(encoding="utf-8").splitlines() if a.names and Path(a.names).exists() else []
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in Path(a.cv_dir).iterdir() if p.suffix.lower() in SUPPORTED)
    rows, total = [], Counter()
    for i, f in enumerate(files, 1):
        cid = f"real_{i:04d}"
        text, pages = read_any(f)
        method = "text"
        if len(text.strip()) < 100 and f.suffix.lower() == ".pdf":
            text, method = ocr_pdf(f), "ocr"
        text, st0 = pre_anonymize(text)
        clean, st = anonymize(text, names)
        st.update(st0)
        (out / f"{cid}.txt").write_text(clean, encoding="utf-8")
        total.update(st)
        rows.append({"cv_id": cid, "original_file": f.name, "method": method, "pages": pages, "words": len(clean.split()),
                     "lang": "vi" if guess_lang(clean) == "vi" else "en", **{f"masked_{k}": v for k, v in st.items()}})
        print(cid, method, rows[-1]["lang"], rows[-1]["words"], "từ |", ", ".join(f"{k}={v}" for k, v in st.items()))
    with open(a.map, "w", newline="", encoding="utf-8") as fm:
        w = csv.writer(fm); w.writerow(["cv_id", "original_file"]); w.writerows([[r["cv_id"], r["original_file"]] for r in rows])
    stats = {"n": len(rows), "by_method": Counter(r["method"] for r in rows), "by_lang": Counter(r["lang"] for r in rows),
             "masked_total": total, "files": [{k: v for k, v in r.items() if k != "original_file"} for r in rows]}
    Path(a.out_dir).parent.joinpath("ingest_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
