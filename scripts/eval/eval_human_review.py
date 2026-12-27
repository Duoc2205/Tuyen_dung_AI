"""So sánh nhãn NGƯỜI chấm (N4) với nhãn tự động (N3) và chấm lại các phương pháp trên nhãn người -> reports/human_review.json.

  python -X utf8 scripts/eval/eval_human_review.py

Đọc data/review/review_sheet.csv (cột human_label đã điền) + review_key.csv (make_review_sheet.py).
Chỉ số đồng thuận: khớp đúng, lệch ≤ 1 bậc, Cohen's kappa có trọng số bậc hai, Spearman.
Chấm lại trên các cặp đã có nhãn người: Spearman toàn cục giữa nhãn người và điểm của
lọc từ khóa / bộ chấm điểm của hệ thống (tdai.scoring, trọng số đang dùng) / nhãn N3.
"""
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score

from tdai import scoring
from tdai.data import ROOT, eval_frame
from tdai.embed import Encoder

DIR = ROOT / "data" / "review"


def agreement(h, a):
    h, a = np.asarray(h, int), np.asarray(a, int)
    return {"n": int(len(h)), "exact": round(float((h == a).mean()), 4), "within_1": round(float((abs(h - a) <= 1).mean()), 4),
            "kappa_quadratic": round(float(cohen_kappa_score(h, a, weights="quadratic", labels=[0, 1, 2, 3])), 4),
            "spearman": round(float(spearmanr(h, a)[0]), 4),
            "confusion_human_rows_ai_cols": pd.crosstab(pd.Series(h, name="human"), pd.Series(a, name="ai"))
            .reindex(index=range(4), columns=range(4), fill_value=0).values.tolist()}


def system_scores(df, src, enc):
    cos = enc.pair_features(df, src)["emb_cos"].to_numpy()
    out = []
    for (_, r), c in zip(df.iterrows(), cos):
        job = SimpleNamespace(skills=list(r["jd_skills"]), edu_min=r["jd_edu"], exp_months=r["jd_exp"])
        parsed = {"technical_skills": list(r["cv_skills"]), "education_level": r["cv_edu"], "total_experience_months": r["cv_exp"]}
        b = scoring.score_cv_job(parsed, job, semantic=float(c))
        out.append((b["total"], b["parts"]["skills"] if b["parts"]["skills"] is not None else 0.0))
    return np.array(out)


def main():
    sheet = pd.read_csv(DIR / "review_sheet.csv", encoding="utf-8-sig")
    key = pd.read_csv(DIR / "review_key.csv", encoding="utf-8-sig")
    d = sheet[["review_id", "human_label"]].merge(key, on="review_id")
    d["human_label"] = pd.to_numeric(d["human_label"], errors="coerce")
    bad = d["human_label"].notna() & ~d["human_label"].isin([0, 1, 2, 3])
    if bad.any():
        raise SystemExit(f"human_label phải là 0–3; sai ở: {d.loc[bad, 'review_id'].tolist()}")
    done = d.dropna(subset=["human_label"]).astype({"human_label": int})
    print(f"đã chấm {len(done)}/{len(d)} cặp")
    if done.empty:
        raise SystemExit("Chưa có nhãn người nào.")

    rep = {"n_reviewed": int(len(done)), "n_total": int(len(d)), "agreement": {"all": agreement(done.human_label, done.ai_label)}}
    for s, g in done.groupby("set"):
        rep["agreement"][s] = agreement(g.human_label, g.ai_label)

    enc = Encoder()
    rep["methods_vs_human_spearman"] = {}
    for s, src, frame in [("real_vi", "real_vi", eval_frame("real_vi")),
                          ("synthetic_vi_manual", "synthetic_vi", eval_frame("synthetic_vi_manual_labels", None))]:
        g = done[done.set == s]
        if len(g) < 5:
            continue
        f = frame.set_index("pair_id").loc[g.pair_id].reset_index()
        sc = system_scores(f, src, enc)
        h = g.human_label.to_numpy()
        rep["methods_vs_human_spearman"][s] = {
            "n": int(len(g)),
            "keyword": round(float(spearmanr(h, sc[:, 1])[0]), 4),
            "system_scoring": round(float(spearmanr(h, sc[:, 0])[0]), 4),
            "ai_label": round(float(spearmanr(h, g.ai_label)[0]), 4),
        }
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    (ROOT / "reports" / "human_review.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", ROOT / "reports" / "human_review.json")


if __name__ == "__main__":
    main()
