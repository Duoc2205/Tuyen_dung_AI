"""Dò tham số kNN gợi ý nhóm ngành trên tập VAL (không dùng test) -> reports/industry_tuning.json.

Lưới: k láng giềng, lũy thừa trọng số sim^p, hiệu chỉnh cỡ nhóm (prior alpha), và trọng số beta của tương đồng
từ khóa TF-IDF cộng vào cosine embedding (beta = 0: chỉ embedding — dùng được trực tiếp trong backend với pgvector).
Mục tiêu: trung bình Top-1 trên synthetic_vi val và livecareer val (hai ngôn ngữ, trọng số bằng nhau); hòa thì Top-3.
Kết quả test của cấu hình chọn được tính trong scripts/eval/eval_industry.py.
"""
import itertools
import json

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from tdai.data import ROOT, cv_text, load_cvs, load_jds
from tdai.embed import Encoder, cv_struct_text, jd_struct_text
from tdai.industry import IndustryKNN
from tdai.metrics import topk_accuracy

GRID = {"k": [10, 20, 30, 50, 100], "power": [1, 4, 8, 16], "prior": [0, 0.25, 0.5, 0.75, 1.0], "beta": [0, 0.1, 0.2, 0.4]}
SOURCES = ["synthetic_vi", "livecareer"]


def jd_lex_text(r):
    return f"{r['title']} {' '.join(list(r['skills']))} {r['text']}"


def setup(split):
    """Ma trận tương đồng embedding + từ khóa của CV (split) với JD VietJobs train; nhãn thật; vector và văn bản CV."""
    enc = Encoder()
    jds = load_jds()
    tj = jds[(jds.split == "train") & jds.category.notna() & jds.jd_id.str.startswith("vj_")]
    J = enc._cached("jd", tj.jd_id.tolist(), lambda i: jd_struct_text(jds.loc[i]))
    V = np.stack([J[i] for i in tj.jd_id])
    tf = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=0.5, sublinear_tf=True, max_features=400_000)
    L = tf.fit_transform([jd_lex_text(r) for r in tj.to_dict("records")])
    data = {}
    for src in SOURCES + (["real_vi"] if split == "test" else []):
        cv = load_cvs(src)
        cv = cv[(cv.split == split) & cv.category_vj.notna()]
        E = enc._cached(f"cv_{src}", cv.cv_id.tolist(), lambda i: cv_struct_text(cv.set_index("cv_id").loc[i].to_dict()))
        Q = np.stack([E[i] for i in cv.cv_id])
        texts = [cv_text(r) for r in cv.to_dict("records")]
        S_emb = Q @ V.T
        S_lex = (tf.transform(texts) @ L.T).toarray().astype(np.float32)
        data[src] = (S_emb, S_lex, cv.category_vj.tolist(), Q, texts)
    return tj.category.to_numpy(), V, data


def evaluate(cats, V, data, k, power, prior, beta):
    knn = IndustryKNN(k=k, power=power, prior=prior).fit(V, cats)
    out = {}
    for src, (S_emb, S_lex, y, _, _) in data.items():
        pred = knn.predict_sims(S_emb + beta * S_lex)
        out[src] = topk_accuracy(y, [[x["category"] for x in p["top"]] for p in pred])
    return out


def main():
    cats, V, data = setup("val")
    rows = []
    for k, power, prior, beta in itertools.product(*GRID.values()):
        r = evaluate(cats, V, data, k, power, prior, beta)
        obj = np.mean([r[s]["top1"] for s in SOURCES])
        obj3 = np.mean([r[s]["top3"] for s in SOURCES])
        rows.append({"k": k, "power": power, "prior": prior, "beta": beta, "val_top1": round(float(obj), 4),
                     "val_top3": round(float(obj3), 4), **{f"{s}_top1": r[s]["top1"] for s in SOURCES}})
    rows.sort(key=lambda x: (-x["val_top1"], -x["val_top3"]))
    base = next(x for x in rows if (x["k"], x["power"], x["prior"], x["beta"]) == (30, 4, 0, 0))
    best_emb = next(x for x in rows if x["beta"] == 0)  # chỉ embedding: dùng được trong backend
    rep = {"objective": "trung bình Top-1 trên val của " + ", ".join(SOURCES), "grid": GRID, "baseline": base,
           "best": rows[0], "best_embedding_only": best_emb, "top10": rows[:10]}
    (ROOT / "reports" / "industry_tuning.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("gốc (k=30,p=4):", base)
    print("tốt nhất:", rows[0])
    print("tốt nhất chỉ embedding:", best_emb)


if __name__ == "__main__":
    main()
