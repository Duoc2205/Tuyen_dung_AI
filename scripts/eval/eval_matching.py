"""Thực nghiệm so khớp CV–JD (chương 4.3) -> reports/matching.json.

  python -X utf8 scripts/eval/eval_matching.py [--model intfloat/multilingual-e5-small] [--alpha 0.5]

Phương pháp (cùng dữ liệu, cùng thước đo nDCG@k, P@k, MRR, Spearman):
  keyword   lọc theo từ khóa: tỉ lệ kỹ năng JD xuất hiện trong CV (mốc đề cương yêu cầu phải vượt)
  tfidf     cosine TF-IDF từ + ký tự
  bm25      BM25 (âm tiết + bigram)
  st        Sentence Transformers (cosine embedding)
  hybrid    alpha*BM25 + (1-alpha)*ST, chuẩn hóa min-max trong từng danh sách
  proposed  thuật toán xếp hạng học trên đặc trưng (kỹ năng, học vấn, kinh nghiệm, TF-IDF, BM25, ST)
            — HistGradientBoosting học trên synthetic_vi train (tiếng Việt) / bitfest train (tiếng Anh)
"""
import argparse
import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from tdai.baseline import LearnedMatcher, features
from tdai.data import ROOT, eval_frame, load_jds
from tdai.embed import DEFAULT_MODEL, Encoder, cv_struct_text
from tdai.metrics import holm, mean_ci, paired_compare, per_group_ndcg, ranking_report
from tdai.retrieval import BM25Index, hybrid

rows = []


def add(dataset, model, rep):
    rows.append({"dataset": dataset, "model": model, **rep})
    keep = {k: v for k, v in rep.items() if k not in ("n_pairs", "n_groups")}
    print(f"{dataset:<20} {model:<9} " + "  ".join(f"{k}={v}" for k, v in keep.items()), flush=True)


def bm25_scores(df, index, cv_query):
    out = pd.Series(0.0, index=df.index)
    for cid, g in df.groupby("cv_id"):
        out[g.index] = index.score(cv_query[cid], g["jd_id"].tolist())
    return out


def group_norm(s, groups):
    """Chia cho max trong nhóm (danh sách xếp hạng) -> BM25 so sánh được giữa các truy vấn."""
    mx = s.groupby(groups).transform("max").replace(0, 1)
    return s / mx


def build(df, src, enc, index, vecs=(None, None), group="cv_id"):
    from tdai.data import load_cvs
    X, vw, vc = features(df, *vecs)
    E = enc.pair_features(df, src)
    cvs = load_cvs(src).set_index("cv_id")
    q = {c: cv_struct_text(cvs.loc[c].to_dict()) for c in df["cv_id"].unique()}
    X = X.join(E)
    X["bm25"] = bm25_scores(df, index, q)
    X["bm25_n"] = group_norm(X["bm25"], df[group]) if group else X["bm25"] / max(X["bm25"].max(), 1)
    return X, (vw, vc)


def predictions(X, df, group, model, alpha):
    if group:
        hyb = pd.concat([pd.Series(hybrid(g["bm25"], g["emb_cos"], alpha), index=g.index)
                         for _, g in X.assign(_g=df[group]).groupby("_g")])
    else:
        hyb = pd.Series(hybrid(X["bm25"], X["emb_cos"], alpha), index=X.index)
    return {"keyword": X["skill_cov"], "tfidf": X["tfidf_word"], "bm25": X["bm25"], "st": X["emb_cos"],
            "hybrid": hyb.loc[X.index], "proposed": model.predict(X)}


SIG = {}  # dataset -> kiểm định ý nghĩa (nDCG@3 theo truy vấn)


def significance(name, df, preds, group, k=3):
    """Khoảng tin cậy 95% (bootstrap theo truy vấn) cho nDCG@k từng phương pháp + so sánh có ghép cặp với
    lọc từ khóa và BM25 (Wilcoxon, hiệu chỉnh Holm trong cùng bộ dữ liệu)."""
    per = {m: per_group_ndcg(df.assign(pred=np.asarray(p, dtype=float)), group, k) for m, p in preds.items()}
    out = {"metric": f"ndcg@{k}", "n_queries": int(len(per["keyword"])),
           "ci95": {m: mean_ci(v) for m, v in per.items()}, "vs": {}}
    for base in ("keyword", "bm25"):
        for m in per:
            if m != base:
                out["vs"][f"{m}_vs_{base}"] = paired_compare(per[base], per[m])
    adj = holm({k2: v["wilcoxon_p"] for k2, v in out["vs"].items()})
    for k2, v in out["vs"].items():
        v["p_holm"] = adj.get(k2)
    SIG[name] = out


def report(name, df, preds, group, tag):
    if group is not None:
        significance(name, df, preds, group)
    for m, p in preds.items():
        d = df.assign(pred=np.asarray(p, dtype=float))
        if group is None:
            mask = (d["split"] != "train").to_numpy() if m == "proposed" else np.ones(len(d), bool)
            rep = {"spearman_global": round(spearmanr(d["label"][mask], d["pred"][mask])[0], 4), "n_pairs": int(mask.sum())}
        else:
            rep = ranking_report(d, group, ks=(1, 3, 5))
            if tag == "en":
                rep["spearman_score"] = ranking_report(d.assign(label=d["score"]), group)["spearman"]
        add(name, m, rep)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--alpha", type=float, default=0.5)
    a = ap.parse_args()
    enc = Encoder(a.model)
    jds = load_jds()

    # ---- tiếng Việt: chỉ mục BM25 trên toàn bộ JD VietJobs ----
    vj = jds[jds.jd_id.str.startswith("vj_")]
    idx_vi = BM25Index(vj["text"].tolist(), vj["jd_id"].tolist())
    tr = eval_frame("synthetic_vi", "train")
    Xtr, vecs = build(tr, "synthetic_vi", enc, idx_vi)
    model = LearnedMatcher().fit(Xtr, tr["label"])
    for name, df, group, src in [("synthetic_vi/test", eval_frame("synthetic_vi", "test"), "cv_id", "synthetic_vi"),
                                 ("synthetic_vi/manual", eval_frame("synthetic_vi_manual_labels", None), None, "synthetic_vi"),
                                 ("real_vi", eval_frame("real_vi"), "cv_id", "real_vi")]:
        X, _ = build(df, src, enc, idx_vi, vecs, group)
        report(name, df, predictions(X, df, group, model, a.alpha), group, "vi")
    imp = dict(zip(Xtr.columns, np.round(_perm_importance(model, Xtr, tr["label"]), 4)))
    print("feature importance (vi):", imp)

    # ---- tiếng Anh: Bitfest (xếp CV cho từng JD) ----
    bf = jds[~jds.jd_id.str.startswith("vj_")]
    idx_en = BM25Index(bf["text"].tolist(), bf["jd_id"].tolist())
    btr, bte = eval_frame("bitfest", "train"), eval_frame("bitfest", "test")
    bte["label"] = np.digitize(bte["score"], [0.5, 0.65, 0.8])
    Xb, bvecs = build(btr, "bitfest", enc, idx_en, group="jd_id")
    bmodel = LearnedMatcher().fit(Xb, btr["score"])
    Xt, _ = build(bte, "bitfest", enc, idx_en, bvecs, group="jd_id")
    report("bitfest/test", bte, predictions(Xt, bte, "jd_id", bmodel, a.alpha), "jd_id", "en")

    out = ROOT / "reports" / "matching.json"
    out.write_text(json.dumps({"model": a.model, "alpha": a.alpha, "feature_importance_vi": imp, "results": rows,
                               "significance": SIG},
                              ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    print("->", out)


def _perm_importance(model, X, y, n=3000, seed=42):
    """Mức giảm Spearman khi xáo trộn từng đặc trưng (trên mẫu train) — để giải thích mô hình trong báo cáo."""
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(X), min(n, len(X)), replace=False)
    Xs, ys = X.iloc[idx].copy(), np.asarray(y)[idx]
    base = spearmanr(ys, model.predict(Xs))[0]
    out = []
    for c in X.columns:
        Xp = Xs.copy()
        Xp[c] = rng.permutation(Xp[c].to_numpy())
        out.append(base - spearmanr(ys, model.predict(Xp))[0])
    return out


if __name__ == "__main__":
    main()
