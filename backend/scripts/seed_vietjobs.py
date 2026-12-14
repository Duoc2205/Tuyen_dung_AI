"""Nạp tin tuyển dụng VietJobs (split test — mô hình chưa từng học) vào CSDL để demo.

  .venv/Scripts/python.exe -X utf8 backend/scripts/seed_vietjobs.py [--limit 0] [--embed]

Chạy lại an toàn (bỏ qua tin đã có theo source_id). --embed: tính embedding cho tin chưa có vector
(dùng lại cache data/cache/emb nếu đã mã hóa khi chạy thực nghiệm).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import SessionLocal, init_db  # noqa: E402
from app.main import seed  # noqa: E402
from app.models import Job  # noqa: E402
from tdai.data import PROC  # noqa: E402


def _f(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="0 = tất cả")
    ap.add_argument("--embed", action="store_true")
    a = ap.parse_args()
    init_db()
    seed()
    df = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet")
    df = df[df.split == "test"].sort_values("jd_id")
    if a.limit:
        df = df.head(a.limit)
    with SessionLocal() as db:
        have = set(db.scalars(select(Job.source_id).where(Job.source == "vietjobs")))
        new = 0
        for r in df.itertuples():
            if r.jd_id in have:
                continue
            db.add(Job(title=r.job_title[:255], category=r.category, description=r.description or "",
                       requirements=r.requirements_text or "", skills=list(r.technical_skills),
                       edu_min=r.education_level_min or "khong_yeu_cau", exp_months=int(r.experience_months or 0),
                       location=", ".join(r.provinces)[:255] if r.provinces is not None and len(r.provinces) else None,
                       salary_min=_f(r.salary_min_mil), salary_max=_f(r.salary_max_mil),
                       source="vietjobs", source_id=r.jd_id, is_open=True))
            new += 1
        db.commit()
        print(f"Đã nạp {new} tin mới (tổng VietJobs trong CSDL: {len(have) + new})")
        if a.embed:
            from app.services.embedding import embed_missing_jobs
            print("Đã tính embedding cho", embed_missing_jobs(db), "tin")


if __name__ == "__main__":
    main()
