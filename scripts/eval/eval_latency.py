"""Đo thời gian phân tích CV theo từng bước (đề cương tiêu chí 5) -> reports/latency.json.

  python -X utf8 scripts/eval/eval_latency.py [--n 30]

Dùng CV tổng hợp (không dùng CV thật). Ba định dạng: PDF có lớp chữ, DOCX, ảnh scan PNG
(render trang PDF ở 200 dpi rồi OCR bằng Tesseract). Các bước giống backend/app/services/cv_pipeline.py:
đọc file -> ẩn danh -> trích xuất theo quy tắc -> embedding -> gợi ý nhóm ngành (kNN trên tin đã biết).
Không gồm trích xuất LLM (phụ thuộc mạng/khóa API; thời gian LLM đo riêng trong eval_extraction.py).
Máy đo: ghi trong báo cáo (CPU, không GPU).
"""
import argparse
import json
import platform
import tempfile
import time
from pathlib import Path

import numpy as np

from tdai.anonymize import anonymize_cv
from tdai.data import PROC, ROOT, load_jds
from tdai.embed import Encoder, cv_struct_text, jd_struct_text
from tdai.industry import IndustryKNN
from tdai.parser import CVParser
from tdai.readers import read_cv


def to_png(pdf, out_dir):
    import pypdfium2 as pdfium
    page = pdfium.PdfDocument(str(pdf))[0]
    path = Path(out_dir) / f"{pdf.stem}.png"
    page.render(scale=200 / 72).to_pil().save(path)
    return path


def stats(xs):
    xs = np.array(xs) * 1000
    return {"mean_ms": round(float(xs.mean()), 1), "p50_ms": round(float(np.median(xs)), 1),
            "p95_ms": round(float(np.percentile(xs, 95)), 1), "max_ms": round(float(xs.max()), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30, help="số CV mỗi định dạng")
    a = ap.parse_args()

    t = time.perf_counter()
    parser, enc = CVParser(ref=(2025, 10)), Encoder()
    enc.encode(["khởi động"], "cv")
    jds = load_jds()
    vj = jds[jds.jd_id.str.startswith("vj_") & (jds.split == "train")].set_index("jd_id")
    # vector tin đã có sẵn (trong hệ thống nằm ở pgvector) -> lấy từ cache, không tính vào thời gian xử lý CV
    J = enc._cached("jd", vj.index.tolist(), lambda i: jd_struct_text(vj.loc[i].to_dict() | {"jd_id": i}))
    knn = IndustryKNN().fit(np.stack([J[i] for i in vj.index]), vj["category"].tolist())
    warmup = time.perf_counter() - t
    print(f"khởi động (nạp mô hình, từ điển, {len(vj)} tin cho kNN): {warmup:.1f}s", flush=True)

    docs = sorted((PROC / "synthetic_vi" / "docs").glob("*.pdf"))[:a.n]
    rep = {"machine": {"cpu": platform.processor(), "python": platform.python_version(), "gpu": False},
           "warmup_s": round(warmup, 1), "n_per_format": len(docs), "formats": {}}
    with tempfile.TemporaryDirectory() as tmp:
        files = {"pdf": docs, "docx": [d.with_suffix(".docx") for d in docs], "png_ocr": [to_png(d, tmp) for d in docs]}
        for fmt, paths in files.items():
            st = {k: [] for k in ["read", "anonymize", "parse", "embed", "industry", "total"]}
            for p in paths:
                t0 = time.perf_counter()
                text, _ = read_cv(p)
                t1 = time.perf_counter()
                anon, _ = anonymize_cv(text)
                t2 = time.perf_counter()
                parsed = parser.parse(anon)
                t3 = time.perf_counter()
                vec = enc.encode([cv_struct_text({**parsed, "summary": anon[:300]})], "cv")
                t4 = time.perf_counter()
                knn.predict(vec, top=3)
                t5 = time.perf_counter()
                for k, v in zip(st, [t1 - t0, t2 - t1, t3 - t2, t4 - t3, t5 - t4, t5 - t0]):
                    st[k].append(v)
            rep["formats"][fmt] = {k: stats(v) for k, v in st.items()}
            print(fmt, json.dumps(rep["formats"][fmt]["total"]), flush=True)
    out = ROOT / "reports" / "latency.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
