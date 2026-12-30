"""Nạp tin tuyển dụng VietJobs vào CSDL để demo.

  .venv/Scripts/python.exe -X utf8 backend/scripts/seed_vietjobs.py [--split test|train|all] [--limit 0] [--embed]

--split: mặc định test (tin mô hình chưa từng học); all = cả train để gợi ý việc làm đa dạng hơn.
Tin train trong CSDL KHÔNG ảnh hưởng số liệu thực nghiệm (scripts/eval đọc thẳng file parquet).
Chạy lại an toàn (bỏ qua tin đã có theo source_id; tin đã có mà chưa có hình thức làm việc thì điền từ cột contract_type). --embed: gán embedding cho tin chưa có vector —
lấy lại từ cache thực nghiệm data/cache/emb/<model>/jd.npz (cùng mô hình, cùng cách dựng văn bản),
tin nào không có trong cache mới mã hóa lại.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import select, update

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import SessionLocal, init_db  # noqa: E402
from app.main import seed  # noqa: E402
from app.models import Job  # noqa: E402
from tdai.data import PROC  # noqa: E402
from tdai.taxonomy import subcategory, work_type_vietjobs  # noqa: E402


def _f(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)


def fill_from_cache(db) -> int:
    """Gán vector đã mã hóa lúc chạy thực nghiệm cho tin VietJobs chưa có embedding.

    Chỉ dùng khi văn bản dựng embedding trùng khớp (tiêu đề không bị cắt ở 255 ký tự) để kết quả
    giống hệt mã hóa lại."""
    from tdai.embed import CACHE
    from app.config import settings
    f = CACHE / settings.embed_model.replace("/", "__") / "jd.npz"
    if not f.exists():
        return 0
    z = np.load(f, allow_pickle=True)
    vec = dict(zip(z["ids"].tolist(), z["vecs"]))
    n = 0
    jobs = db.scalars(select(Job).where(Job.source == "vietjobs", Job.embedding.is_(None))).all()
    for j in jobs:
        v = vec.get(j.source_id)
        if v is not None and len(j.title) < 255:
            j.embedding = v.tolist()
            n += 1
            if n % 2000 == 0:
                db.commit()
    db.commit()
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="0 = tất cả")
    ap.add_argument("--split", choices=["test", "train", "all"], default="test")
    ap.add_argument("--embed", action="store_true")
    a = ap.parse_args()
    init_db()
    seed()
    df = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet")
    if a.split != "all":
        df = df[df.split == a.split]
    df = df.sort_values("jd_id")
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
                       source="vietjobs", source_id=r.jd_id, is_open="{{" not in r.job_title,  # tiêu đề còn mã mẫu của trang gốc -> không hiển thị
                       work_type=work_type_vietjobs(r.contract_type),
                       subcategory=subcategory(r.category, r.job_title, list(r.technical_skills))))
            new += 1
        db.commit()
        missing = set(db.scalars(select(Job.source_id).where(Job.source == "vietjobs", Job.work_type.is_(None))))
        if missing:
            by_id = dict(zip(df.jd_id, df.contract_type))
            ids = dict(db.execute(select(Job.source_id, Job.id).where(Job.source_id.in_(missing))).all())
            rows = [{"id": ids[sid], "work_type": work_type_vietjobs(by_id[sid])} for sid in missing if sid in by_id]
            if rows:
                db.execute(update(Job), rows)
                db.commit()
            print(f"Điền hình thức làm việc cho {len(rows)} tin đã có")
        print(f"Đã nạp {new} tin mới (tổng VietJobs trong CSDL: {len(have) + new})")
        if a.embed:
            from app.services.embedding import embed_missing_jobs
            print("Lấy embedding từ cache thực nghiệm:", fill_from_cache(db), "tin")
            print("Đã tính embedding cho", embed_missing_jobs(db), "tin")


if __name__ == "__main__":
    main()
