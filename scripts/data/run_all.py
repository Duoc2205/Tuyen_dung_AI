"""Dựng lại toàn bộ data/processed từ dữ liệu thô, đúng thứ tự. Chạy từ gốc repo:

  python scripts/data/run_all.py
"""
import subprocess, sys

STEPS = ["download_kaggle.py", "process_vietjobs.py", "synth_cv_vi.py", "render_cv_docs.py",
         "process_livecareer.py", "process_bitfest.py", "process_dataturks.py",
         "ingest_real_cv.py", "build_real_cv.py", "validate_processed.py"]
# ingest_real_cv.py cần CV thật trong data/private/cv_raw và (nên có) data/private/names.txt

for s in STEPS:
    print(f"\n=== {s} ===", flush=True)
    if subprocess.run([sys.executable, "-X", "utf8", f"scripts/data/{s}"]).returncode:
        sys.exit(f"Dừng: {s} lỗi")
