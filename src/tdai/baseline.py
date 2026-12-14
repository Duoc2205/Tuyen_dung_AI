"""Baseline matching: TF-IDF + trùng kỹ năng + luật học vấn/kinh nghiệm.

- rule_score: tổ hợp tuyến tính cố định, không cần huấn luyện.
- LearnedMatcher: HistGradientBoosting trên cùng đặc trưng, huấn luyện ở tập train.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer

from .data import EDU_RANK

FEATURES = ["tfidf_word", "tfidf_char", "skill_cov", "skill_jacc", "edu_ok", "edu_gap", "exp_ratio", "exp_gap"]


def _skill_hit(s, pool):
    return any(s == p or (len(s) > 3 and (s in p or p in s)) for p in pool)


def _row_cos(A, B):
    # A, B đã chuẩn hóa L2 bởi TfidfVectorizer -> cosine = tích vô hướng theo hàng
    return np.asarray(A.multiply(B).sum(axis=1)).ravel()


def features(df, vec_word=None, vec_char=None):
    """df từ data.eval_frame. Trả (X DataFrame, vec_word, vec_char); truyền lại vectorizer đã fit để tránh rò rỉ."""
    if vec_word is None:
        corpus = pd.concat([df["cv_text"], df["jd_text"]]).drop_duplicates()
        vec_word = TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=200_000, sublinear_tf=True).fit(corpus)
        vec_char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=200_000, sublinear_tf=True).fit(corpus)
    X = pd.DataFrame(index=df.index)
    for name, v in [("tfidf_word", vec_word), ("tfidf_char", vec_char)]:
        X[name] = _row_cos(v.transform(df["cv_text"]), v.transform(df["jd_text"]))
    cov, jac = [], []
    for cs, js in zip(df["cv_skills"], df["jd_skills"]):
        js = list(js); cs = list(cs)
        hit = sum(_skill_hit(s, cs) for s in js)
        cov.append(hit / len(js) if js else 0.5)
        u = len(set(cs) | set(js))
        jac.append(len(set(cs) & set(js)) / u if u else 0.0)
    X["skill_cov"], X["skill_jacc"] = cov, jac
    gap = df["cv_edu"].map(EDU_RANK).fillna(0) - df["jd_edu"].map(EDU_RANK).fillna(0)
    X["edu_ok"], X["edu_gap"] = (gap >= 0).astype(float), gap.clip(-3, 3)
    need = df["jd_exp"].astype(float)
    X["exp_ratio"] = np.where(need > 0, (df["cv_exp"] / need.clip(lower=1)).clip(upper=2) / 2, 1.0)
    X["exp_gap"] = ((df["cv_exp"] - need) / 12).clip(-5, 5)
    return X[FEATURES], vec_word, vec_char


def rule_score(X):
    return (0.35 * X["tfidf_word"] + 0.15 * X["tfidf_char"] + 0.3 * X["skill_cov"]
            + 0.1 * X["edu_ok"] + 0.1 * X["exp_ratio"].clip(upper=0.5) * 2)


class LearnedMatcher:
    def __init__(self, seed=42):
        self.m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, random_state=seed)

    def fit(self, X, y):
        self.m.fit(X, y)
        return self

    def predict(self, X):
        return self.m.predict(X)
