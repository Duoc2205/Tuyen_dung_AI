"""Nạp dữ liệu đã xử lý (data/processed) về dạng thống nhất cho mô hình."""
import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
EDU_LEVELS = ["khong_yeu_cau", "thcs", "thpt", "trung_cap", "cao_dang", "dai_hoc", "thac_si", "tien_si"]
EDU_RANK = {k: i for i, k in enumerate(EDU_LEVELS)}
EDU_VI = {"khong_yeu_cau": "không yêu cầu", "thcs": "THCS", "thpt": "THPT", "trung_cap": "trung cấp",
          "cao_dang": "cao đẳng", "dai_hoc": "đại học", "thac_si": "thạc sĩ", "tien_si": "tiến sĩ"}
CV_SOURCES = ["synthetic_vi", "livecareer", "bitfest", "real_vi"]
PAIR_SETS = ["synthetic_vi", "bitfest", "real_vi", "synthetic_vi_manual_labels"]


def load_cvs(source):
    """DataFrame CV theo schema docs/data_schema.md (cột list giữ nguyên)."""
    with open(PROC / "cv" / f"{source}.jsonl", encoding="utf-8") as f:
        return pd.DataFrame([json.loads(l) for l in f])


@lru_cache(maxsize=None)
def load_jds():
    """JD VietJobs + JD Bitfest, cột thống nhất: jd_id, title, category, skills, edu_min, exp_months, text, split,
    near_dup_train (JD test gần trùng JD train, cosine >= 0.9 -> nên loại khi chấm phân loại JD)."""
    vj = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet")
    bf = pd.read_parquet(PROC / "bitfest" / "jds.parquet")
    out = []
    for df, cat in [(vj, vj["category"]), (bf, None)]:
        out.append(pd.DataFrame({
            "jd_id": df["jd_id"], "title": df["job_title"],
            "category": cat if cat is not None else None,
            "skills": df["technical_skills"].map(lambda x: [s.lower() for s in x] if x is not None else []),
            "edu_min": df["education_level_min"].fillna("khong_yeu_cau"),
            "exp_months": df["experience_months"].fillna(0),
            "text": (df["job_title"].fillna("") + ". " + df["requirements_text"].fillna("") + " "
                     + df["description"].fillna("")),
            "split": df["split"],
        }))
    jds = pd.concat(out, ignore_index=True)
    nd = PROC / "vietjobs" / "test_near_dup_train.csv"  # sinh bởi scripts/data/audit_data.py
    jds["near_dup_train"] = jds["jd_id"].isin(pd.read_csv(nd)["jd_id"]) if nd.exists() else False
    return jds.set_index("jd_id", drop=False)


def load_pairs(name):
    """Cặp CV–JD. name thuộc PAIR_SETS. Cột chính: pair_id, cv_id, jd_id, label (0–3), score, split."""
    d = pd.read_csv(PROC / "pairs" / f"{name}.csv")
    if "score" not in d:
        d["score"] = d["label"]
    return d


def cv_text(r):
    """Văn bản CV dùng cho mô hình: raw_text nếu có, nếu không ghép từ trường cấu trúc."""
    if isinstance(r.get("raw_text"), str) and r["raw_text"].strip():
        return r["raw_text"]
    exp = " ".join(e.get("title") or "" for e in r.get("experience") or [])
    return " ".join([r.get("title") or "", r.get("summary") or "", ", ".join(r.get("technical_skills") or []), exp])


def eval_frame(pair_set, split="test"):
    """Ghép cặp với CV và JD -> DataFrame sẵn sàng tính đặc trưng. split=None để lấy hết."""
    p = load_pairs(pair_set)
    if split is not None:
        p = p[p["split"] == split]
    src = {"synthetic_vi_manual_labels": "synthetic_vi"}.get(pair_set, pair_set)
    cvs = load_cvs(src).set_index("cv_id")
    cvs = cvs.loc[cvs.index.intersection(p["cv_id"])]
    cv = pd.DataFrame({
        "cv_id": cvs.index,
        "cv_text": [cv_text(r) for r in cvs.to_dict("records")],
        "cv_skills": cvs["technical_skills"].map(lambda x: [s.lower() for s in x or []]).values,
        "cv_edu": cvs["education_level"].fillna("khong_yeu_cau").values,
        "cv_exp": cvs["total_experience_months"].fillna(0).values,
    })
    jd = load_jds()[["jd_id", "text", "skills", "edu_min", "exp_months", "title"]].rename(
        columns={"text": "jd_text", "skills": "jd_skills", "edu_min": "jd_edu", "exp_months": "jd_exp", "title": "jd_title"})
    return p.merge(cv, on="cv_id").merge(jd.reset_index(drop=True), on="jd_id")
