"""Chấm baseline trên mọi tập đánh giá -> reports/baselines.json (+ in bảng).

  python scripts/eval/eval_baselines.py

Matching (rule = không học; gbdt = HistGradientBoosting trên đặc trưng baseline):
  synthetic_vi test  : nhóm theo CV (1 JD neo + 2 cùng ngành + 3 khác ngành)
  real_vi            : 14 CV thật × 15 JD, nhóm theo CV — gbdt học từ synthetic_vi train (chuyển giao)
  manual sample      : 300 cặp gán tay, mỗi CV 1 cặp -> chỉ Spearman toàn cục (gbdt chỉ tính trên cặp không thuộc train)
  bitfest test       : CV tiếng Anh × 28 JD, nhóm theo JD, gbdt học từ bitfest train
Phân loại ngành: TF-IDF + LinearSVC (synthetic_vi theo category_vj, livecareer theo category_src).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import hstack
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from tdai.baseline import LearnedMatcher, features, rule_score  # noqa: E402
from tdai.data import ROOT, cv_text, eval_frame, load_cvs  # noqa: E402
from tdai.metrics import classification_report, ranking_report  # noqa: E402

rows = []


def add(dataset, model, rep):
    rows.append({"dataset": dataset, "model": model, **rep})
    print(f"{dataset:<22} {model:<6} " + "  ".join(f"{k}={v}" for k, v in rep.items()), flush=True)


def matching():
    # --- tiếng Việt: học trên synthetic_vi train ---
    tr = eval_frame("synthetic_vi", "train")
    Xtr, vw, vc = features(tr)
    gb = LearnedMatcher().fit(Xtr, tr["label"])
    for name, df, group in [("synthetic_vi/test", eval_frame("synthetic_vi", "test"), "cv_id"),
                            ("real_vi", eval_frame("real_vi"), "cv_id")]:
        X, *_ = features(df, vw, vc)
        for model, pred in [("rule", rule_score(X)), ("gbdt", gb.predict(X))]:
            add(name, model, ranking_report(df.assign(pred=np.asarray(pred)), group))
    ms = eval_frame("synthetic_vi_manual_labels", None)
    X, *_ = features(ms, vw, vc)
    held = (ms["split"] != "train").to_numpy()
    for model, pred, mask in [("rule", rule_score(X).to_numpy(), np.ones(len(ms), bool)), ("gbdt", gb.predict(X), held)]:
        add("synthetic_vi/manual", model, {"spearman_global": round(spearmanr(ms["label"][mask], pred[mask])[0], 4),
                                           "n_pairs": int(mask.sum())})
    # --- tiếng Anh: Bitfest (score liên tục làm nhãn học, label 0–3 để chấm) ---
    btr, bte = eval_frame("bitfest", "train"), eval_frame("bitfest", "test")
    bte["label"] = np.digitize(bte["score"], [0.5, 0.65, 0.8])  # score 0–1 -> nhãn 0–3 cho nDCG/MRR
    Xb, bw, bc = features(btr)
    gbb = LearnedMatcher().fit(Xb, btr["score"])
    Xt, *_ = features(bte, bw, bc)
    for model, pred in [("rule", rule_score(Xt)), ("gbdt", gbb.predict(Xt))]:
        d = bte.assign(pred=np.asarray(pred))
        rep = ranking_report(d, "jd_id")
        rep["spearman_score"] = ranking_report(d.assign(label=d["score"]), "jd_id")["spearman"]
        add("bitfest/test", model, rep)


def classify():
    for src, ycol in [("synthetic_vi", "category_vj"), ("livecareer", "category_src")]:
        cv = load_cvs(src)
        cv = cv[cv[ycol].notna()]
        cv["text"] = [cv_text(r) for r in cv.to_dict("records")]
        tr, te = cv[cv.split == "train"], cv[cv.split == "test"]
        vw = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True).fit(tr.text)
        vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True, max_features=300_000).fit(tr.text)
        f = lambda t: hstack([vw.transform(t), vc.transform(t)]).tocsr()  # noqa: E731
        clf = LinearSVC(C=0.5, class_weight="balanced").fit(f(tr.text), tr[ycol])
        add(f"classify/{src}", "svm", classification_report(te[ycol], clf.predict(f(te.text))))


if __name__ == "__main__":
    matching()
    classify()
    out = ROOT / "reports" / "baselines.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", out)
