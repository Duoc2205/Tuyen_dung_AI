"""Thước đo cho matching (xếp hạng theo nhóm), phân loại và trích xuất thực thể."""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import accuracy_score, f1_score, ndcg_score


def ranking_report(df, group, y="label", pred="pred", ks=(3, 5)):
    """Trung bình theo nhóm (mỗi JD hoặc mỗi CV là một truy vấn).
    nDCG@k dùng nhãn 0–3 làm độ liên quan; "phù hợp" = nhãn >= 2 cho P@k và MRR; Spearman bỏ nhóm nhãn hằng."""
    res = {f"ndcg@{k}": [] for k in ks}
    res.update({f"p@{k}": [] for k in ks})
    res.update(mrr=[], spearman=[])
    for _, g in df.groupby(group):
        if len(g) < 2:
            continue
        t, s = g[y].to_numpy(float), g[pred].to_numpy(float)
        for k in ks:
            res[f"ndcg@{k}"].append(ndcg_score([t], [s], k=k))
        rel = t[np.argsort(-s, kind="stable")] >= 2
        for k in ks:
            res[f"p@{k}"].append(rel[:k].mean())
        res["mrr"].append(1 / (np.argmax(rel) + 1) if rel.any() else 0.0)
        if np.ptp(t) > 0 and np.ptp(s) > 0:
            res["spearman"].append(spearmanr(t, s)[0])
    out = {k: round(float(np.mean(v)), 4) if v else None for k, v in res.items()}
    out["n_groups"] = int(df[group].nunique())
    out["n_pairs"] = len(df)
    return out


def topk_accuracy(y_true, ranked_labels, ks=(1, 3)):
    """ranked_labels: mỗi phần tử là danh sách nhãn dự đoán xếp theo độ tin cậy giảm dần."""
    return {f"top{k}": round(float(np.mean([t in r[:k] for t, r in zip(y_true, ranked_labels)])), 4) for k in ks} | {"n": len(y_true)}


def classification_report(y_true, y_pred):
    return {"accuracy": round(accuracy_score(y_true, y_pred), 4),
            "macro_f1": round(f1_score(y_true, y_pred, average="macro"), 4),
            "weighted_f1": round(f1_score(y_true, y_pred, average="weighted"), 4), "n": len(y_true)}


def span_f1(gold, pred):
    """F1 thực thể khớp chính xác. gold/pred: list (theo văn bản) các tập {(start, end, label)}."""
    tp = fp = fn = 0
    per = {}
    for g, p in zip(gold, pred):
        g, p = set(map(tuple, g)), set(map(tuple, p))
        tp += len(g & p); fp += len(p - g); fn += len(g - p)
        for lab in {x[2] for x in g | p}:
            gl, pl = {x for x in g if x[2] == lab}, {x for x in p if x[2] == lab}
            c = per.setdefault(lab, [0, 0, 0])
            c[0] += len(gl & pl); c[1] += len(pl - gl); c[2] += len(gl - pl)

    def f(t, a, b):
        pr = t / (t + a) if t + a else 0.0
        rc = t / (t + b) if t + b else 0.0
        return round(2 * pr * rc / (pr + rc), 4) if pr + rc else 0.0
    return {"micro_f1": f(tp, fp, fn), "per_label": {k: f(*v) for k, v in sorted(per.items())}}


def field_f1(gold_lists, pred_lists):
    """F1 theo tập giá trị một trường (vd. technical_skills) giữa gold và kết quả parser, chuẩn hóa lowercase."""
    tp = fp = fn = 0
    for g, p in zip(gold_lists, pred_lists):
        g = {s.strip().lower() for s in g or []}
        p = {s.strip().lower() for s in p or []}
        tp += len(g & p); fp += len(p - g); fn += len(g - p)
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(pr, 4), "recall": round(rc, 4), "f1": round(2 * pr * rc / (pr + rc), 4) if pr + rc else 0.0}


def summarize(rows):
    """rows: list dict -> bảng in gọn."""
    return pd.DataFrame(rows).set_index(["dataset", "model"])


def per_group_ndcg(df, group, k=3, y="label", pred="pred"):
    """nDCG@k của từng nhóm (mỗi CV/JD là một truy vấn) — đầu vào cho kiểm định có ghép cặp."""
    out = {}
    for g, d in df.groupby(group):
        if len(d) >= 2:
            out[g] = ndcg_score([d[y].to_numpy(float)], [d[pred].to_numpy(float)], k=k)
    return pd.Series(out, dtype=float)


def paired_compare(a, b, n_boot=10000, seed=42):
    """So sánh hai phương pháp trên CÙNG các truy vấn (a, b: Series theo nhóm). Trả chênh lệch trung bình (b − a),
    khoảng tin cậy 95% bootstrap (lấy mẫu lại truy vấn) và p-value Wilcoxon (hai phía)."""
    from scipy.stats import wilcoxon
    idx = a.index.intersection(b.index)
    d = (b.loc[idx] - a.loc[idx]).to_numpy(float)
    rng = np.random.default_rng(seed)
    boots = d[rng.integers(0, len(d), size=(n_boot, len(d)))].mean(axis=1)
    nz = d[np.abs(d) > 1e-12]
    p = float(wilcoxon(nz).pvalue) if len(nz) >= 6 else None
    return {"n": int(len(d)), "mean_diff": round(float(d.mean()), 4),
            "ci95": [round(float(np.percentile(boots, 2.5)), 4), round(float(np.percentile(boots, 97.5)), 4)],
            "wilcoxon_p": None if p is None else round(p, 6)}


def mean_ci(s, n_boot=10000, seed=42):
    """Trung bình + khoảng tin cậy 95% bootstrap theo truy vấn."""
    x = np.asarray(s, float)
    rng = np.random.default_rng(seed)
    boots = x[rng.integers(0, len(x), size=(n_boot, len(x)))].mean(axis=1)
    return [round(float(x.mean()), 4), round(float(np.percentile(boots, 2.5)), 4), round(float(np.percentile(boots, 97.5)), 4)]


def holm(pvals):
    """Hiệu chỉnh Holm–Bonferroni cho nhiều phép so sánh: dict tên -> p (None bỏ qua) -> dict tên -> p đã hiệu chỉnh."""
    items = sorted(((k, v) for k, v in pvals.items() if v is not None), key=lambda x: x[1])
    m, out, run = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        out[k] = round(run, 6)
    return out
