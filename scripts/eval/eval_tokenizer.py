"""So sánh cách tách từ tiếng Việt cho BM25 (chương 4.3): âm tiết đơn vs âm tiết + bigram (đang dùng) vs tách từ underthesea.

  .venv/Scripts/python.exe -X utf8 scripts/eval/eval_tokenizer.py      # ~10 phút lần đầu (underthesea), có cache
-> reports/tokenizer.json

Chỉ mục BM25 dựng trên chính các JD xuất hiện trong tập đánh giá (synthetic_vi/test, manual, real_vi) cho CẢ BA cách tách,
để idf so sánh được và không phải tách từ 35 nghìn JD bằng underthesea. Không học gì -> không rò rỉ nhãn.
Đo thêm thời gian tách từ trung bình mỗi văn bản (ảnh hưởng thời gian phản hồi khi dùng thật).
"""
import json
import pickle
import time

import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi
from scipy.stats import spearmanr

from tdai.data import ROOT, eval_frame, load_cvs, load_jds
from tdai.embed import Encoder, cv_struct_text
from tdai.metrics import ranking_report
from tdai.retrieval import hybrid, tokenize

CACHE = ROOT / "data" / "cache" / "tok_underthesea.pkl"
SETS = [("synthetic_vi/test", "synthetic_vi", "test", "cv_id"),
        ("synthetic_vi/manual", "synthetic_vi_manual_labels", None, None),
        ("real_vi", "real_vi", None, "cv_id")]


def tokenizers(texts):
    """Trả về {mode: {text: tokens}}; underthesea có cache vì chậm."""
    cache = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}
    todo = [t for t in texts if t not in cache]
    t0 = time.time()
    for i, t in enumerate(todo, 1):
        cache[t] = tokenize(t, "underthesea")
        if i % 200 == 0:
            print(f"  underthesea {i}/{len(todo)}", flush=True)
            CACHE.write_bytes(pickle.dumps(cache))
    if todo:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(pickle.dumps(cache))
    sample = texts[:100]
    speed = {}
    for mode, fn in [("syllable_unigram", lambda s: [w for w in tokenize(s) if "_" not in w]),
                     ("syllable_bigram", tokenize), ("underthesea", lambda s: tokenize(s, "underthesea"))]:
        t = time.perf_counter()
        for s in sample:
            fn(s)
        speed[mode] = round((time.perf_counter() - t) / len(sample) * 1000, 2)
    syl = {t: tokenize(t) for t in texts}
    return ({"syllable_unigram": {t: [w for w in v if "_" not in w] for t, v in syl.items()},
             "syllable_bigram": syl,
             "underthesea": {t: cache[t] for t in texts}}, speed)


def main():
    jds = load_jds().set_index("jd_id")
    frames, queries = {}, {}
    for name, src, split, group in SETS:
        df = eval_frame(src, split)
        cvs = load_cvs("synthetic_vi" if src.startswith("synthetic") else src).set_index("cv_id")
        frames[name] = df
        queries[name] = {c: cv_struct_text(cvs.loc[c].to_dict()) for c in df["cv_id"].unique()}
    jd_ids = sorted(set().union(*(set(f["jd_id"]) for f in frames.values())))
    texts = [jds.loc[j, "text"] for j in jd_ids] + sorted({q for qs in queries.values() for q in qs.values()})
    print(f"{len(jd_ids)} JD + {len(texts) - len(jd_ids)} truy vấn CV", flush=True)
    toks, speed = tokenizers(texts)
    enc = Encoder()
    pos = {j: i for i, j in enumerate(jd_ids)}
    rows = []
    for mode, tk in toks.items():
        bm = BM25Okapi([tk[jds.loc[j, "text"]] for j in jd_ids])
        vocab = len({w for j in jd_ids for w in tk[jds.loc[j, "text"]]})
        for name, src, split, group in SETS:
            df = frames[name].copy()
            df["bm25"] = 0.0
            for cid, g in df.groupby("cv_id"):
                df.loc[g.index, "bm25"] = bm.get_batch_scores(tk[queries[name][cid]], [pos[j] for j in g["jd_id"]])
            df["emb_cos"] = enc.pair_features(df, "synthetic_vi" if src.startswith("synthetic") else src)["emb_cos"].to_numpy()
            if group:  # chuẩn hóa trong từng danh sách xếp hạng; tập manual chấm toàn cục -> chuẩn hóa trên cả tập
                df["hybrid"] = pd.concat([pd.Series(hybrid(g["bm25"], g["emb_cos"]), index=g.index)
                                          for _, g in df.groupby(group)]).loc[df.index]
            else:
                df["hybrid"] = hybrid(df["bm25"], df["emb_cos"])
            for method in ("bm25", "hybrid"):
                if group:
                    rep = ranking_report(df.assign(pred=df[method]), group, ks=(1, 3))
                    rep = {k: rep[k] for k in ("ndcg@3", "p@1", "mrr", "spearman") if k in rep}
                else:
                    rep = {"spearman_global": round(float(spearmanr(df["label"], df[method])[0]), 4)}
                rows.append({"tokenizer": mode, "dataset": name, "method": method, **rep})
                print(f"{mode:<17} {name:<20} {method:<7} {rep}", flush=True)
        rows.append({"tokenizer": mode, "vocab_jd": vocab, "ms_per_text": speed[mode]})
    out = ROOT / "reports" / "tokenizer.json"
    out.write_text(json.dumps({"n_jd": len(jd_ids), "results": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
