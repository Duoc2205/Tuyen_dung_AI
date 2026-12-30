"""Gợi ý nhóm ngành cho CV tiếng Anh: chọn cách nối vector CV tiếng Anh với JD tiếng Việt -> reports/industry_en.json
và src/tdai/en_shift.npy (dùng trong hệ thống). Không dùng tập test; kết quả test ở scripts/eval/eval_industry.py.

  python -X utf8 scripts/eval/tune_industry_en.py

Hai cách, đều giữ nguyên kNN trên JD đã biết (tdai.industry.TUNED):
  shift  : dời tâm q + a * (tâm JD - tâm CV tiếng Anh train) — không dùng nhãn; a = 0 là không dời.
  linear : ánh xạ tuyến tính (hồi quy ridge) từ CV tiếng Anh train tới tâm nhóm ngành của JD — học từ nhãn.
Ba phép đo (Top-1 / Top-3):
  val   : LiveCareer val (cùng nguồn với CV đã học).
  loo   : LiveCareer val, mỗi ngành gốc chấm bằng ánh xạ không học ngành đó — ngành chưa từng gặp.
  jobs  : tin tiếng Anh từ trang ngoài có nhãn N8 — nguồn độc lập.
Chọn: trung bình Top-1 của ba phép đo cao nhất. Quy tắc viết ban đầu (Top-1 val cao nhất trong các cấu hình không kém a = 0 ở
loo và jobs) chọn linear 10: hơn shift 0,5 đúng 3 CV val nhưng kém 16 CV ở ngành chưa gặp. Đổi quy tắc trước khi chấm test; cấu
hình theo quy tắc ban đầu lưu ở "first_rule" và cũng được chấm trên test (eval_industry.py, knn_linear) để đối chiếu.
"""
import json
import sys

import numpy as np

from tdai.data import ROOT, load_cvs, load_jds
from tdai.embed import Encoder, cv_struct_text, jd_struct_text
from tdai.industry import SHIFT_FILE, TUNED, IndustryKNN, shift
from tdai.metrics import topk_accuracy

sys.path.insert(0, str(ROOT / "scripts" / "eval"))
import eval_sources as ES  # noqa: E402

SHIFTS = [0, 0.25, 0.5, 0.75, 1.0]
LAMBDAS = [1, 3, 10, 30]


def fit_linear(X, y, V, cats, lam):
    """Ánh xạ học trên CV (X, nhãn y): đưa CV đã trừ tâm tới tâm nhóm ngành của JD; phạt lam kéo về "chỉ dời tâm" (a = 1)."""
    mj, mean, labels = V.mean(0), X.mean(0), sorted(set(cats))
    T = np.stack([V[cats == c].mean(0) for c in labels]) - mj
    A, B = X - mean, T[[labels.index(c) for c in y]]
    B = B * np.linalg.norm(A, axis=1).mean() / np.linalg.norm(B, axis=1).mean()
    W = np.eye(A.shape[1]) + np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ (B - A))

    def f(q):
        z = (mj + (q - mean) @ W).astype(np.float32)
        return z / np.linalg.norm(z, axis=1, keepdims=True)
    return f


def main():
    enc, jds = Encoder(), load_jds()
    tj = jds[(jds.split == "train") & jds.category.notna() & jds.jd_id.str.startswith("vj_")]
    J = enc._cached("jd", tj.jd_id.tolist(), lambda i: jd_struct_text(jds.loc[i]))
    V, cats = np.stack([J[i] for i in tj.jd_id]), tj.category.to_numpy()
    cv = load_cvs("livecareer")
    cv = cv[cv.category_vj.notna() & cv.split.isin(["train", "val"])]
    rec = cv.set_index("cv_id")
    E = enc._cached("cv_livecareer", cv.cv_id.tolist(), lambda i: cv_struct_text(rec.loc[i].to_dict()))
    X, y, occ = np.stack([E[i] for i in cv.cv_id]), cv.category_vj.to_numpy(), cv.category_src.to_numpy()
    tr, va = (cv.split == "train").to_numpy(), (cv.split == "val").to_numpy()

    meta, jl = ES.load_jobs()
    jl = [j for j in jl if j["n8"]]
    Z = enc._cached("jd_ngoai_" + meta["fetched_at"][:13], [j["source_id"] for j in jl],
                    lambda i, m={j["source_id"]: j for j in jl}: ES.job_text(m[i]))
    XJ, yj = np.stack([Z[j["source_id"]] for j in jl]), [j["n8"] for j in jl]

    knn = IndustryKNN(**TUNED).fit(V, cats)
    score = lambda q, t: topk_accuracy(list(t), [[x["category"] for x in p["top"]] for p in knn.predict(q)])  # noqa: E731
    mj, mu = V.mean(0), X[tr].mean(0)
    linear = lambda m, lam: fit_linear(X[m], y[m], V, cats, lam)  # noqa: E731

    def loo(lam):
        parts = [(int((va & (occ == o)).sum()), score(linear(tr & (occ != o), lam)(X[va & (occ == o)]), y[va & (occ == o)]))
                 for o in sorted(set(occ[va]))]
        n = sum(k for k, _ in parts)
        return {m: round(sum(k * r[m] for k, r in parts) / n, 4) for m in ("top1", "top3")}

    rows = []
    for a in SHIFTS:
        f = lambda q, a=a: shift(q, a * (mj - mu))  # noqa: E731
        v = score(f(X[va]), y[va])
        rows.append({"method": "shift", "param": a, "val": v, "loo": v, "jobs": score(f(XJ), yj)})  # không học nhãn: loo = val
    for lam in LAMBDAS:
        f = linear(tr, lam)
        rows.append({"method": "linear", "param": lam, "val": score(f(X[va]), y[va]), "loo": loo(lam), "jobs": score(f(XJ), yj)})
    base = rows[0]
    for r in rows:
        r["generalizes"] = all(r[s]["top1"] >= base[s]["top1"] for s in ("loo", "jobs"))
        r["mean_top1"] = round(sum(r[s]["top1"] for s in ("val", "loo", "jobs")) / 3, 4)
        print(r["method"], r["param"], {s: (r[s]["top1"], r[s]["top3"]) for s in ("val", "loo", "jobs")}, r["mean_top1"], r["generalizes"], flush=True)
    best = max(rows, key=lambda r: r["mean_top1"])
    first = max((r for r in rows if r["generalizes"]), key=lambda r: (r["val"]["top1"], r["val"]["top3"]))
    assert best["method"] == "shift", "ánh xạ tuyến tính thắng: hệ thống mới chỉ cài phép dời tâm"
    np.save(SHIFT_FILE, (best["param"] * (mj - mu)).astype(np.float32))
    # nhãn CV train không tham gia chọn a hay tính tâm -> dùng làm mẫu lớn để ước lượng mức tăng
    d = {n: score(q, y[tr]) for n, q in (("before", X[tr]), ("after", shift(X[tr], np.load(SHIFT_FILE))))}
    rep = {"n": {"train": int(tr.sum()), "val": int(va.sum()), "jobs": len(yj)}, "jobs_fetched_at": meta["fetched_at"],
           "rows": rows, "best": {k: best[k] for k in ("method", "param")}, "first_rule": {k: first[k] for k in ("method", "param")}, "livecareer_train": d}
    (ROOT / "reports" / "industry_en.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("chọn:", rep["best"], "| quy tắc ban đầu:", rep["first_rule"], "| LiveCareer train (nhãn không dùng):", d)


if __name__ == "__main__":
    main()
