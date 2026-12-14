"""Gợi ý nhóm ngành cho CV dựa trên độ tương đồng với các JD đã biết (đúng mô tả trong đề cương).

kNN: lấy k JD gần CV nhất (cosine trên embedding đã chuẩn hóa), mỗi JD bỏ phiếu cho ngành của nó với trọng số
sim^p; điểm ngành chuẩn hóa về tổng 1. Kết quả kèm JD láng giềng làm bằng chứng giải thích.
"""
import numpy as np


class IndustryKNN:
    def __init__(self, k=30, power=4.0):
        self.k, self.power = k, power

    def fit(self, jd_vecs, jd_categories, jd_ids=None):
        self.V = np.asarray(jd_vecs, dtype=np.float32)
        self.cats = np.asarray(jd_categories)
        self.ids = np.asarray(jd_ids) if jd_ids is not None else np.arange(len(self.cats))
        self.labels = sorted(set(self.cats))
        return self

    def predict(self, cv_vecs, top=3, with_neighbors=0):
        """cv_vecs: (n, d). Trả list (mỗi CV) các dict {category, score} giảm dần;
        with_neighbors>0 -> kèm danh sách JD gần nhất làm bằng chứng."""
        Q = np.atleast_2d(np.asarray(cv_vecs, dtype=np.float32))
        S = Q @ self.V.T
        k = min(self.k, S.shape[1])
        out = []
        for s in S:
            nn = np.argpartition(-s, k - 1)[:k]
            w = np.clip(s[nn], 0, None) ** self.power
            score = {}
            for c, wi in zip(self.cats[nn], w):
                score[c] = score.get(c, 0.0) + float(wi)
            tot = sum(score.values()) or 1.0
            ranked = sorted(({"category": c, "score": round(v / tot, 4)} for c, v in score.items()),
                            key=lambda x: -x["score"])[:top]
            item = {"top": ranked}
            if with_neighbors:
                best = nn[np.argsort(-s[nn])][:with_neighbors]
                item["neighbors"] = [{"jd_id": str(self.ids[i]), "category": str(self.cats[i]), "sim": round(float(s[i]), 4)}
                                     for i in best]
            out.append(item)
        return out
