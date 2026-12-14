"""Embedding ngữ nghĩa cho CV/JD bằng sentence-transformers, có cache theo id trên đĩa.

Mặc định intfloat/multilingual-e5-small (đa ngữ, chạy được CPU). E5 cần tiền tố: CV = "query: ", JD = "passage: ".
Cache: data/cache/emb/<model>/<kind>.npz (ids + vecs, đã chuẩn hóa L2) -> cosine = tích vô hướng.
"""
from pathlib import Path

import numpy as np

from .data import ROOT, load_cvs, load_jds

DEFAULT_MODEL = "intfloat/multilingual-e5-small"
CACHE = ROOT / "data" / "cache" / "emb"


def _s(v):
    return v if isinstance(v, str) else ""


def _l(v):
    return list(v) if isinstance(v, (list, tuple, np.ndarray)) else []


def cv_struct_text(r):
    """Văn bản CV gọn cho embedding (bỏ phần trình bày, giữ thông tin cho matching). Chịu được NaN/None."""
    exp = "; ".join(_s(e.get("title")) for e in _l(r.get("experience"))[:6])
    edu = "; ".join(f"{_s(e.get('degree'))} {_s(e.get('major'))}".strip() for e in _l(r.get("education")))
    return (f"{_s(r.get('title'))}. Kỹ năng: {', '.join(_l(r.get('technical_skills'))[:30])}. "
            f"Kinh nghiệm: {exp}. Học vấn: {edu}. {_s(r.get('summary'))[:300]}")


def jd_struct_text(j):
    return f"{j['title']}. Kỹ năng: {', '.join(list(j['skills'])[:30])}. {j['text'][len(j['title']) + 2:][:1200]}"


class Encoder:
    def __init__(self, model=DEFAULT_MODEL, max_len=256, batch=32):
        from sentence_transformers import SentenceTransformer
        import torch
        self.name = model
        self.m = SentenceTransformer(model, device="cuda" if torch.cuda.is_available() else "cpu")
        self.m.max_seq_length = max_len
        self.batch = batch
        self.e5 = "e5" in model.lower()

    def encode(self, texts, kind):
        pre = ("query: " if kind == "cv" else "passage: ") if self.e5 else ""
        return self.m.encode([pre + t for t in texts], batch_size=self.batch, normalize_embeddings=True,
                             show_progress_bar=len(texts) > 500, convert_to_numpy=True).astype(np.float32)

    def _cached(self, kind, ids, text_fn):
        """Trả dict id -> vector; chỉ mã hóa id chưa có trong cache."""
        f = CACHE / self.name.replace("/", "__") / f"{kind}.npz"
        have = {}
        if f.exists():
            z = np.load(f, allow_pickle=True)
            have = dict(zip(z["ids"], z["vecs"]))
        todo = [i for i in dict.fromkeys(ids) if i not in have]
        if todo:
            vecs = self.encode([text_fn(i) for i in todo], "cv" if kind.startswith("cv") else "jd")
            have.update(zip(todo, vecs))
            f.parent.mkdir(parents=True, exist_ok=True)
            np.savez(f, ids=np.array(list(have), dtype=object), vecs=np.stack(list(have.values())))
        return have

    def pair_features(self, df, cv_source):
        """df có cv_id, jd_id. Trả DataFrame emb_cos (toàn văn) + emb_title (chức danh CV vs JD)."""
        import pandas as pd
        cvs = load_cvs(cv_source).set_index("cv_id")
        jds = load_jds()
        cv_ids, jd_ids = df["cv_id"].tolist(), df["jd_id"].tolist()
        C = self._cached(f"cv_{cv_source}", cv_ids, lambda i: cv_struct_text(cvs.loc[i].to_dict()))
        J = self._cached("jd", jd_ids, lambda i: jd_struct_text(jds.loc[i]))
        Ct = self._cached(f"cvtitle_{cv_source}", cv_ids, lambda i: str(cvs.loc[i, "title"] or ""))
        Jt = self._cached("jdtitle", jd_ids, lambda i: str(jds.loc[i, "title"] or ""))
        rowdot = lambda A, B, a, b: np.einsum("ij,ij->i", np.stack([A[x] for x in a]), np.stack([B[x] for x in b]))  # noqa: E731
        return pd.DataFrame({"emb_cos": rowdot(C, J, cv_ids, jd_ids), "emb_title": rowdot(Ct, Jt, cv_ids, jd_ids)},
                            index=df.index)
