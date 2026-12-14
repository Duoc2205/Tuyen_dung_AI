"""Tìm kiếm từ khóa BM25 cho CV -> JD, và kết hợp (hybrid) với điểm ngữ nghĩa.

Tách từ (tokenize):
  "syllable"    âm tiết + bigram âm tiết (nhanh; bigram xấp xỉ từ ghép tiếng Việt: "công nghệ")
  "underthesea" tách từ tiếng Việt bằng underthesea (chậm ~0,1 s/đoạn; dùng để so sánh)
Ký hiệu kỹ thuật (c++, c#, node.js, asp.net) được giữ nguyên làm một token.
"""
import re

import numpy as np
from rank_bm25 import BM25Okapi

TOKEN = re.compile(r"[\w+#.]*[\w+#]")
STOP = set("và của các có cho với được trong là một những từ theo về tại này để khi đã sẽ hoặc như trên "
           "các the and of to in for with on a an or is are be".split())


def tokenize(text, mode="syllable"):
    text = (text or "").lower()
    if mode == "underthesea":
        from underthesea import word_tokenize
        toks = [t.replace(" ", "_") for t in word_tokenize(text) if TOKEN.fullmatch(t.replace(" ", "_")) or "_" in t or " " in t]
        return [t for t in toks if t not in STOP]
    toks = [t for t in TOKEN.findall(text) if t not in STOP]
    return toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]


class BM25Index:
    """Chỉ mục BM25 trên tập JD (dựng một lần trên toàn bộ JD cần chấm; idf chỉ dùng văn bản, không dùng nhãn)."""

    def __init__(self, docs, ids, mode="syllable", k1=1.5, b=0.75):
        self.mode = mode
        self.ids = list(ids)
        self.pos = {d: i for i, d in enumerate(self.ids)}
        self.bm = BM25Okapi([tokenize(d, mode) for d in docs], k1=k1, b=b)

    def score(self, query, doc_ids):
        """Điểm BM25 của query với các JD chỉ định (giữ thứ tự doc_ids)."""
        q = tokenize(query, self.mode)
        idx = [self.pos[d] for d in doc_ids]
        return np.asarray(self.bm.get_batch_scores(q, idx), dtype=float)

    def search(self, query, k=20):
        s = self.bm.get_scores(tokenize(query, self.mode))
        top = np.argsort(-s)[:k]
        return [(self.ids[i], float(s[i])) for i in top]


def minmax(x):
    x = np.asarray(x, float)
    lo, hi = x.min(), x.max()
    return np.zeros_like(x) if hi - lo < 1e-12 else (x - lo) / (hi - lo)


def hybrid(bm25, sem, alpha=0.5):
    """Kết hợp tuyến tính sau khi chuẩn hóa min-max trong cùng một danh sách xếp hạng."""
    return alpha * minmax(bm25) + (1 - alpha) * minmax(sem)


def rrf(*score_lists, k=60):
    """Reciprocal Rank Fusion: không cần chuẩn hóa thang điểm."""
    out = np.zeros(len(score_lists[0]))
    for s in score_lists:
        ranks = np.argsort(np.argsort(-np.asarray(s, float)))
        out += 1.0 / (k + ranks + 1)
    return out
