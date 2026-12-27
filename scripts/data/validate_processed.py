"""Kiểm tra toàn bộ data/processed theo docs/data_schema.md. Thoát với mã 1 nếu có lỗi.

  python scripts/data/validate_processed.py
"""
import json, sys
from collections import Counter
from pathlib import Path
import pandas as pd
from vj_normalize import EDU_LEVELS

P = Path("data/processed")
SPLITS = {"train", "val", "test"}
errors, report = [], []


def err(msg):
    errors.append(msg)


def check_cvs(name):
    path = P / "cv" / f"{name}.jsonl"
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    ids = Counter(r["cv_id"] for r in rows)
    if dup := [k for k, v in ids.items() if v > 1]:
        err(f"{name}: cv_id trùng {dup[:3]}")
    allowed = SPLITS | ({"demo"} if name == "synthetic_vi" else set())
    for r in rows:
        for k in ["technical_skills", "soft_skills", "languages", "education", "experience", "certifications"]:
            if not isinstance(r.get(k), list):
                err(f"{name}/{r['cv_id']}: {k} không phải list"); break
        if r.get("education_level") not in EDU_LEVELS:
            err(f"{name}/{r['cv_id']}: education_level={r.get('education_level')}")
        if r.get("split") not in allowed:
            err(f"{name}/{r['cv_id']}: split={r.get('split')}")
        if r.get("file_path") and not Path(r["file_path"]).exists():
            err(f"{name}/{r['cv_id']}: thiếu file {r['file_path']}")
    report.append(f"cv/{name}: {len(rows)} CV, split={dict(Counter(r['split'] for r in rows))}, "
                  f"có file={sum(bool(r.get('file_path')) for r in rows)}")
    return {r["cv_id"]: r["split"] for r in rows}


def check_pairs(name, cv_split, jd_split, strict_col="split"):
    df = pd.read_csv(P / "pairs" / f"{name}.csv")
    if df.pair_id.duplicated().any():
        err(f"pairs/{name}: pair_id trùng")
    miss_cv = ~df.cv_id.isin(cv_split.keys()); miss_jd = ~df.jd_id.isin(jd_split.keys())
    if miss_cv.any(): err(f"pairs/{name}: {miss_cv.sum()} cv_id không tồn tại")
    if miss_jd.any(): err(f"pairs/{name}: {miss_jd.sum()} jd_id không tồn tại")
    bad = df[df.split != df.cv_id.map(cv_split)]
    if len(bad): err(f"pairs/{name}: {len(bad)} cặp có split khác split của CV")
    report.append(f"pairs/{name}: {len(df)} cặp, nhãn={df.label.value_counts().sort_index().to_dict() if df.label.notna().any() else 'score'}")
    return df


def main():
    jobs = pd.read_parquet(P / "vietjobs" / "jobs_clean.parquet")
    if jobs.jd_id.duplicated().any(): err("vietjobs: jd_id trùng")
    if not set(jobs.split) <= SPLITS: err(f"vietjobs: split lạ {set(jobs.split) - SPLITS}")
    if not set(jobs.education_level_min) <= set(EDU_LEVELS): err("vietjobs: education_level_min ngoài enum")
    if jobs.groupby("desc_group_id").split.nunique().max() > 1: err("vietjobs: một nhóm mô tả trùng nằm ở nhiều split")
    if jobs.categories_all.map(len).min() < 1: err("vietjobs: categories_all rỗng")
    report.append(f"vietjobs: {len(jobs)} JD, split={jobs.split.value_counts().to_dict()}")
    vj_split = dict(zip(jobs.jd_id, jobs.split))

    syn = check_cvs("synthetic_vi")
    pairs = check_pairs("synthetic_vi", syn, vj_split)
    # cặp train/val/test chỉ dùng JD cùng split; cặp demo dùng JD test
    exp_jd = pairs.split.replace({"demo": "test"})
    if (n := (pairs.jd_id.map(vj_split) != exp_jd).sum()):
        err(f"pairs/synthetic_vi: {n} cặp dùng JD khác split")

    if (P / "cv" / "real_vi.jsonl").exists():
        real = check_cvs("real_vi")
        if (P / "pairs" / "real_vi.csv").exists():
            rp = check_pairs("real_vi", real, vj_split)
            if (rp.jd_id.map(vj_split) != "test").any(): err("pairs/real_vi: có JD không thuộc test")
    check_cvs("livecareer")
    bf = check_cvs("bitfest")
    bf_jd = pd.read_parquet(P / "bitfest" / "jds.parquet")
    check_pairs("bitfest", bf, dict(zip(bf_jd.jd_id, bf_jd.split)))

    ner = [json.loads(l) for l in open(P / "ner" / "dataturks.jsonl", encoding="utf-8")]
    bad = sum(d["text"][s["start"]:s["end"]] != s["text"] for d in ner for s in d["spans"])
    if bad: err(f"ner: {bad} span lệch offset")
    report.append(f"ner/dataturks: {len(ner)} văn bản, {sum(len(d['spans']) for d in ner)} span")

    print("\n".join(report))
    print(f"\n{'LỖI' if errors else 'OK'}: {len(errors)} lỗi")
    for e in errors[:30]:
        print(" -", e)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
