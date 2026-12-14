"""Hiệu chỉnh và đánh giá bộ chấm điểm CHẠY TRONG HỆ THỐNG (tdai.scoring.score_cv_job) -> reports/scoring.json.

  python -X utf8 scripts/eval/tune_scoring.py

Không fit gì trên test:
  1. Mốc co giãn cosine (SEM_LO, SEM_HI) = phân vị 5% / 95% của cosine CV–JD trên synthetic_vi TRAIN.
  2. Trọng số 4 thành phần (kỹ năng, ngữ nghĩa, học vấn, kinh nghiệm): dò lưới bước 0.05 trên đơn hình,
     chọn bộ cho nDCG@3 cao nhất trên synthetic_vi VAL.
  3. Báo cáo trên synthetic_vi/test, synthetic_vi/manual (Spearman toàn cục), real_vi: trọng số mặc định vs đã hiệu chỉnh,
     kèm "keyword" (lọc từ khóa) làm mốc.
CV dùng trường đã cấu trúc của bộ dữ liệu (giống eval_matching.py) — đánh giá riêng phần chấm điểm, không lẫn lỗi trích xuất.
"""
import itertools
import json
from types import SimpleNamespace

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import ndcg_score

from tdai import scoring
from tdai.data import ROOT, eval_frame
from tdai.embed import Encoder
from tdai.metrics import ranking_report

PARTS = ["skills", "semantic", "education", "experience"]
# bộ đặt tay ban đầu (trước hiệu chỉnh) — giữ cố định để so sánh tái lập được
HAND_WEIGHTS = {"skills": 0.4, "semantic": 0.3, "education": 0.15, "experience": 0.15}
HAND_SEM = (0.70, 0.92)


def parts_matrix(df, cos, lo, hi):
    """Ma trận thành phần (NaN = thiếu) tính bằng chính score_cv_job của hệ thống."""
    rows = []
    for (_, r), c in zip(df.iterrows(), cos):
        job = SimpleNamespace(skills=list(r["jd_skills"]), edu_min=r["jd_edu"], exp_months=r["jd_exp"])
        parsed = {"technical_skills": list(r["cv_skills"]), "education_level": r["cv_edu"],
                  "total_experience_months": r["cv_exp"]}
        p = scoring.score_cv_job(parsed, job, semantic=None)["parts"]
        p["semantic"] = scoring.semantic_part(float(c), lo, hi)
        rows.append([np.nan if p[k] is None else p[k] for k in PARTS])
    return np.array(rows, float)


def combine(P, w):
    """Giống công thức trong score_cv_job: trung bình có trọng số, bỏ thành phần NaN và chuẩn hóa lại."""
    w = np.array([w[k] for k in PARTS])
    mask = ~np.isnan(P)
    num = np.where(mask, P, 0) @ w
    den = mask @ w
    return np.divide(num, den, out=np.zeros(len(P)), where=den > 0)


def evaluate(df, P, w, group):
    d = df.assign(pred=combine(P, w))
    if group is None:
        return {"spearman_global": round(float(spearmanr(d["label"], d["pred"])[0]), 4)}
    rep = ranking_report(d, group, ks=(1, 3, 5))
    return {k: v for k, v in rep.items() if k not in ("n_pairs", "n_groups")}


def main():
    enc = Encoder()
    tr = eval_frame("synthetic_vi", "train")
    cos_tr = enc.pair_features(tr, "synthetic_vi")["emb_cos"].to_numpy()
    lo, hi = (round(float(x), 3) for x in np.percentile(cos_tr, [5, 95]))
    print(f"SEM_LO, SEM_HI (phân vị 5/95 trên train) = {lo}, {hi}")

    va = eval_frame("synthetic_vi", "val")
    Pva = parts_matrix(va, enc.pair_features(va, "synthetic_vi")["emb_cos"], lo, hi)
    # mọi CV trong val có cùng số cặp -> ma trận (nhóm x cặp), gọi ndcg_score một lần (giống ranking_report)
    order = va.sort_values(["cv_id", "pair_id"]).index
    pos = va.index.get_indexer(order)
    n_g = va["cv_id"].nunique()
    assert len(va) % n_g == 0, "val phải có cùng số cặp cho mỗi CV"
    T = va["label"].to_numpy(float)[pos].reshape(n_g, -1)
    grid = []
    steps = np.round(np.arange(0, 1.0001, 0.05), 2)
    for a, b, c in itertools.product(steps, steps, steps):
        d = round(1 - a - b - c, 2)
        if d < 0:
            continue
        w = dict(zip(PARTS, (float(a), float(b), float(c), float(d))))
        S = combine(Pva, w)[pos].reshape(n_g, -1)
        grid.append((round(float(ndcg_score(T, S, k=3)), 4), w))
    grid.sort(key=lambda x: -x[0])
    best = grid[0][1]
    print(f"tốt nhất trên val: nDCG@3={grid[0][0]} với {best}  (mặc định: "
          f"{ranking_report(va.assign(pred=combine(parts_matrix(va, enc.pair_features(va, 'synthetic_vi')['emb_cos'], *HAND_SEM), HAND_WEIGHTS)), 'cv_id', ks=(3,))['ndcg@3']})")

    res = {}
    for name, df, group, src in [("synthetic_vi/test", eval_frame("synthetic_vi", "test"), "cv_id", "synthetic_vi"),
                                 ("synthetic_vi/manual", eval_frame("synthetic_vi_manual_labels", None), None, "synthetic_vi"),
                                 ("real_vi", eval_frame("real_vi"), "cv_id", "real_vi")]:
        cos = enc.pair_features(df, src)["emb_cos"]
        P_def = parts_matrix(df, cos, *HAND_SEM)
        P_new = parts_matrix(df, cos, lo, hi)
        res[name] = {
            "keyword": evaluate(df, P_def, {"skills": 1, "semantic": 0, "education": 0, "experience": 0}, group),
            "system_default": evaluate(df, P_def, HAND_WEIGHTS, group),
            "system_tuned": evaluate(df, P_new, best, group),
        }
        for m, r in res[name].items():
            print(f"{name:<20} {m:<15} " + "  ".join(f"{k}={v}" for k, v in r.items()), flush=True)

    out = ROOT / "reports" / "scoring.json"
    out.write_text(json.dumps({"default": {"weights": HAND_WEIGHTS, "sem_range": list(HAND_SEM)},
                               "tuned": {"weights": best, "sem_range": [lo, hi], "val_ndcg@3": grid[0][0]},
                               "top5_val": [{"ndcg@3": s, **w} for s, w in grid[:5]], "results": res},
                              ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
