"""Gợi ý nhóm ngành: Top-1 / Top-3 accuracy trên TEST -> reports/industry.json.

  python -X utf8 scripts/eval/eval_industry.py

Phương pháp (láng giềng = JD VietJobs split train; tham số chọn trên val bằng scripts/eval/tune_industry.py):
  knn_baseline : kNN embedding gốc (k=30, sim^4, không hiệu chỉnh)
  knn_tuned    : kNN embedding + hiệu chỉnh cỡ nhóm (tdai.industry.TUNED) — cấu hình chạy trong hệ thống
  knn_hybrid   : kNN trên cosine embedding + beta * tương đồng từ khóa TF-IDF (tốt nhất trên val nói chung)
  svm_tfidf    : TF-IDF + LinearSVC học trên CV synthetic train (phương pháp phân loại cơ sở, không phải kNN)
Tập chấm: synthetic_vi test (VI), livecareer test (EN, nhãn ánh xạ sang 16 ngành VietJobs), real_vi (VI, đều là IT).
So sánh cặp (cùng CV) knn_tuned vs knn_baseline: chênh lệch Top-1, khoảng tin cậy bootstrap, kiểm định McNemar chính xác.
"""
import json

import numpy as np
from scipy.sparse import hstack
from scipy.stats import binomtest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

from tdai.data import ROOT, cv_text, load_cvs
from tdai.industry import BASELINE, TUNED, IndustryKNN
from tdai.metrics import mean_ci, topk_accuracy
from tune_industry import setup


def mcnemar(a, b):
    """a, b: mảng 0/1 đúng/sai của hai phương pháp trên cùng CV -> p-value McNemar chính xác (hai phía)."""
    a, b = np.asarray(a), np.asarray(b)
    n01, n10 = int(((a == 0) & (b == 1)).sum()), int(((a == 1) & (b == 0)).sum())
    p = binomtest(n01, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0
    return {"b_only_correct": n01, "a_only_correct": n10, "p_exact": round(float(p), 6)}


def main():
    tuning = json.loads((ROOT / "reports" / "industry_tuning.json").read_text(encoding="utf-8"))
    hyb = tuning["best"]
    cats, V, data = setup("test")
    models = {"knn_baseline": (IndustryKNN(**BASELINE).fit(V, cats), 0.0),
              "knn_tuned": (IndustryKNN(**TUNED).fit(V, cats), 0.0),
              "knn_hybrid": (IndustryKNN(k=hyb["k"], power=hyb["power"], prior=hyb["prior"]).fit(V, cats), hyb["beta"])}

    syn = load_cvs("synthetic_vi")
    tr = syn[syn.split == "train"]
    tr_text = [cv_text(r) for r in tr.to_dict("records")]
    vw = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True).fit(tr_text)
    vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True, max_features=300_000).fit(tr_text)
    feat = lambda t: hstack([vw.transform(t), vc.transform(t)]).tocsr()  # noqa: E731
    svm = LinearSVC(C=0.5, class_weight="balanced").fit(feat(tr_text), tr.category_vj)

    rep = {"config": {"knn_baseline": BASELINE, "knn_tuned": TUNED, "knn_hybrid": {k: hyb[k] for k in ("k", "power", "prior", "beta")}}}
    for src, (S_emb, S_lex, y) in data.items():
        r, hit1 = {}, {}
        for name, (m, beta) in models.items():
            ranked = [[x["category"] for x in p["top"]] for p in m.predict_sims(S_emb + beta * S_lex)]
            r[name] = topk_accuracy(y, ranked)
            hit1[name] = [int(rk[0] == t) for rk, t in zip(ranked, y)]
            r[name]["top1_ci95"] = mean_ci(hit1[name])[1:]
        cv = load_cvs(src)
        cv = cv[(cv.split == "test") & cv.category_vj.notna()]
        dec = svm.decision_function(feat([cv_text(x) for x in cv.to_dict("records")]))
        r["svm_tfidf"] = topk_accuracy(y, [list(svm.classes_[np.argsort(-d)]) for d in dec])
        d = np.array(hit1["knn_tuned"]) - np.array(hit1["knn_baseline"])
        r["tuned_vs_baseline_top1"] = {"diff": round(float(d.mean()), 4), "ci95": mean_ci(d)[1:],
                                       "mcnemar": mcnemar(hit1["knn_baseline"], hit1["knn_tuned"])}
        rep[src] = r
        print(src, {k: (v["top1"], v["top3"]) for k, v in r.items() if "top1" in v}, r["tuned_vs_baseline_top1"], flush=True)
    (ROOT / "reports" / "industry.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
