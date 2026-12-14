"""Gợi ý nhóm ngành: Top-1 / Top-3 accuracy -> reports/industry.json.

  python -X utf8 scripts/eval/eval_industry.py

Phương pháp:
  knn_emb   : kNN trên embedding, láng giềng = JD VietJobs split train (đề xuất trong đề cương)
  svm_tfidf : TF-IDF + LinearSVC học trên CV synthetic train (phương pháp phân loại cơ sở)
Tập chấm: synthetic_vi test (VI), livecareer test (EN, nhãn đã ánh xạ sang 16 ngành VietJobs), real_vi (VI, đều là IT).
"""
import json

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

from tdai.data import ROOT, cv_text, load_cvs, load_jds
from tdai.embed import Encoder, cv_struct_text, jd_struct_text
from tdai.industry import IndustryKNN
from tdai.metrics import topk_accuracy


def main():
    enc = Encoder()
    jds = load_jds()
    train_jd = jds[(jds.split == "train") & jds.category.notna() & jds.jd_id.str.startswith("vj_")]
    J = enc._cached("jd", train_jd.jd_id.tolist(), lambda i: jd_struct_text(jds.loc[i]))
    knn = IndustryKNN().fit(np.stack([J[i] for i in train_jd.jd_id]), train_jd.category.to_numpy())

    syn = load_cvs("synthetic_vi")
    tr = syn[syn.split == "train"]
    tr_text = [cv_text(r) for r in tr.to_dict("records")]
    vw = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True).fit(tr_text)
    vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True, max_features=300_000).fit(tr_text)
    feat = lambda t: hstack([vw.transform(t), vc.transform(t)]).tocsr()  # noqa: E731
    svm = LinearSVC(C=0.5, class_weight="balanced").fit(feat(tr_text), tr.category_vj)

    rep = {}
    for src in ["synthetic_vi", "livecareer", "real_vi"]:
        cv = load_cvs(src)
        cv = cv[(cv.split == "test") & cv.category_vj.notna()]
        recs = cv.to_dict("records")
        y = cv.category_vj.tolist()
        V = enc._cached(f"cv_{src}", cv.cv_id.tolist(), lambda i: cv_struct_text(cv.set_index("cv_id").loc[i].to_dict()))
        pk = knn.predict(np.stack([V[i] for i in cv.cv_id]))
        dec = svm.decision_function(feat([cv_text(r) for r in recs]))
        ps = [list(svm.classes_[np.argsort(-d)]) for d in dec]
        rep[src] = {"knn_emb": topk_accuracy(y, [[x["category"] for x in p["top"]] for p in pk]),
                    "svm_tfidf": topk_accuracy(y, ps)}
        print(src, rep[src], flush=True)
    (ROOT / "reports" / "industry.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
