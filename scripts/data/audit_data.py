"""Kiểm tra chất lượng dữ liệu đã xử lý (bổ sung cho validate_processed.py) -> reports/data_audit.json.

  python -X utf8 scripts/data/audit_data.py

Kiểm: rò rỉ train/test (JD trùng gần giống, CV trùng), lối tắt trong CV sinh (chép nguyên câu từ JD neo),
PII còn sót trong dữ liệu xử lý, bản ghi rỗng/quá ngắn, phân bố nhãn/ngành theo split.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from tdai.data import PROC, ROOT, cv_text, load_cvs, load_pairs  # noqa: E402

R = {}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9}(?!\d)")


def say(k, v):
    R[k] = v
    print(f"{k}: {v}", flush=True)


def near_dup(texts_a, texts_b, thr=0.9, mask=False):
    """Tỉ lệ văn bản ở b có láng giềng gần (cosine >= thr) ở a (mask=True: trả mảng bool)."""
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=300_000, sublinear_tf=True).fit(list(texts_a) + list(texts_b))
    A, B = v.transform(texts_a), v.transform(texts_b)
    nn = NearestNeighbors(n_neighbors=1, metric="cosine").fit(A)
    d, _ = nn.kneighbors(B)
    hit = 1 - d.ravel() >= thr
    return hit if mask else round(float(hit.mean()), 4)


def ngrams(t, n=8):
    w = re.findall(r"\w+", t.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def main():
    jobs = pd.read_parquet(PROC / "vietjobs" / "jobs_clean.parquet")
    jt = (jobs.job_title + ". " + jobs.requirements_text.fillna("") + " " + jobs.description.fillna("")).str.slice(0, 3000)
    tr, te = jobs.split == "train", jobs.split == "test"
    hit = near_dup(jt[tr], jt[te], mask=True)
    say("vietjobs.test_near_dup_of_train@0.9", round(float(hit.mean()), 4))
    # lưu danh sách để bước đánh giá có thể loại (tdai.data.load_jds -> cột near_dup_train)
    pd.DataFrame({"jd_id": jobs[te].jd_id[hit]}).to_csv(PROC / "vietjobs" / "test_near_dup_train.csv", index=False)
    say("vietjobs.test_near_dup_of_train@0.8", near_dup(jt[tr], jt[te], 0.8))
    say("vietjobs.category_counts_test", jobs[te].category.value_counts().to_dict())
    say("vietjobs.short_requirements(<50 chars)", int((jobs.requirements_text.fillna("").str.len() < 50).sum()))

    syn = load_cvs("synthetic_vi")
    syn["text"] = [cv_text(r) for r in syn.to_dict("records")]
    say("synthetic.test_near_dup_of_train@0.9", near_dup(syn[syn.split == "train"].text, syn[syn.split == "test"].text))
    # lối tắt: CV sinh có chép nguyên câu 8 từ từ JD neo không (so với JD cùng ngành bất kỳ)?
    jd_by_id = dict(zip(jobs.jd_id, jt))
    rng = np.random.default_rng(42)
    samp = syn.sample(300, random_state=42)
    anchor, rand = [], []
    for r in samp.itertuples():
        c = ngrams(r.text)
        same = jobs[(jobs.category == r.category_vj) & (jobs.jd_id != r.anchor_jd_id)].jd_id.to_numpy()
        for target, bag in [(r.anchor_jd_id, anchor), (rng.choice(same), rand)]:
            j = ngrams(jd_by_id.get(target, ""))
            bag.append(len(c & j) / max(len(c), 1))
    say("synthetic.8gram_overlap_with_anchor_jd(mean)", round(float(np.mean(anchor)), 4))
    say("synthetic.8gram_overlap_with_random_same_cat_jd(mean)", round(float(np.mean(rand)), 4))
    say("synthetic.text_len_words(p5,p50,p95)", np.percentile(syn.text.str.split().str.len(), [5, 50, 95]).round().tolist())

    lc = load_cvs("livecareer")
    lc["text"] = [cv_text(r) for r in lc.to_dict("records")]
    say("livecareer.test_near_dup_of_train@0.9", near_dup(lc[lc.split == "train"].text, lc[lc.split == "test"].text))
    say("livecareer.short_text(<100 words)", int((lc.text.str.split().str.len() < 100).sum()))
    say("livecareer.no_skills", int((lc.technical_skills.str.len() == 0).sum()))
    say("livecareer.class_min_max_train", [int(x) for x in lc[lc.split == "train"].category_src.value_counts().agg(["min", "max"])])

    bf = load_pairs("bitfest")
    say("bitfest.cv_in_multiple_splits", int(bf.groupby("cv_id").split.nunique().gt(1).sum()))

    # PII: toàn bộ văn bản CV thật + mọi CV có nguồn thật (LiveCareer đã che sẵn bởi tác giả)
    leaks = Counter()
    for src in ["real_vi", "bitfest", "livecareer"]:
        for t in (cv_text(r) for r in load_cvs(src).to_dict("records")):
            leaks[f"{src}.email"] += bool(EMAIL.search(t))
            leaks[f"{src}.phone"] += bool(PHONE.search(t))
    say("pii_docs_with_hits", dict(leaks))

    for name in ["synthetic_vi", "real_vi"]:
        p = load_pairs(name)
        say(f"pairs.{name}.label_by_split", {s: g.label.value_counts().sort_index().to_dict() for s, g in p.groupby("split")})

    out = ROOT / "reports" / "data_audit.json"
    out.write_text(json.dumps(R, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
