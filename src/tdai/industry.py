"""Gợi ý nhóm ngành cho CV dựa trên độ tương đồng với các JD đã biết (đúng mô tả trong đề cương).

kNN: lấy k JD gần CV nhất (cosine trên embedding đã chuẩn hóa), mỗi JD bỏ phiếu cho ngành của nó với trọng số
sim^p; điểm ngành chuẩn hóa về tổng 1. Kết quả kèm JD láng giềng làm bằng chứng giải thích.
prior (alpha): chia phiếu của ngành c cho (số JD của c / số JD trung bình)^alpha — bù lệch cỡ nhóm (VietJobs: nhóm
lớn nhất ~40 lần nhóm nhỏ nhất, kNN thuần dễ nghiêng về nhóm đông). alpha = 0 là kNN gốc.
Tham số chọn bằng scripts/eval/tune_industry.py trên tập val -> reports/industry_tuning.json.

CV tiếng Anh so với JD tiếng Việt: mô hình đa ngữ vẫn đặt hai ngôn ngữ ở hai vùng lệch nhau, nên trước khi tìm láng giềng
vector CV được dời một phần khoảng cách giữa hai tâm: q' = chuẩn hóa(q + a * (tâm JD - tâm CV tiếng Anh)). Hai tâm lấy từ tập
train, không dùng nhãn ngành; a chọn trên val (scripts/eval/tune_industry_en.py -> reports/industry_en.json, en_shift.npy).
"""
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

# Cấu hình dùng trong hệ thống: tốt nhất trên val trong nhóm "chỉ embedding" (chạy được trực tiếp với pgvector)
# — scripts/eval/tune_industry.py -> reports/industry_tuning.json; kết quả test: reports/industry.json.
TUNED = {"k": 50, "power": 16.0, "prior": 0.75}
BASELINE = {"k": 30, "power": 4.0, "prior": 0.0}
SHIFT_FILE = Path(__file__).with_name("en_shift.npy")  # a * (tâm JD - tâm CV tiếng Anh)
VI_RX = re.compile(r"[ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.I)  # chữ chỉ tiếng Việt có (không â ê ô của tiếng Pháp)


def is_english(text: str) -> bool:
    """CV không phải tiếng Việt: chữ riêng của tiếng Việt < 3% số chữ cái (CV tiếng Việt trong dữ liệu train/val: >= 8,9%;
    CV tiếng Anh: 0%, chừa chỗ cho tên trường, địa danh có dấu)."""
    letters = sum(c.isalpha() for c in text)
    return letters > 0 and len(VI_RX.findall(text)) < 0.03 * letters


def shift(vecs, delta):
    q = np.asarray(vecs, dtype=np.float32) + delta
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


@lru_cache(maxsize=1)
def en_shift():
    return np.load(SHIFT_FILE)


def align(vec, text: str):
    """Vector CV dùng để gợi ý nhóm ngành: CV tiếng Anh thì dời về phía JD tiếng Việt, CV tiếng Việt giữ nguyên."""
    return shift(vec, en_shift()) if is_english(text) else np.asarray(vec, dtype=np.float32)


class IndustryKNN:
    def __init__(self, k=30, power=4.0, prior=0.0):
        self.k, self.power, self.prior = k, power, prior

    def fit(self, jd_vecs, jd_categories, jd_ids=None, class_counts=None):
        """class_counts: số JD mỗi ngành trên toàn bộ tập đã biết (khi chỉ fit trên k láng giềng, vd. backend);
        mặc định đếm từ jd_categories."""
        self.V = np.asarray(jd_vecs, dtype=np.float32)
        self.cats = np.asarray(jd_categories)
        self.ids = np.asarray(jd_ids) if jd_ids is not None else np.arange(len(self.cats))
        self.labels = sorted(set(self.cats))
        if class_counts is None:
            u, n = np.unique(self.cats, return_counts=True)
            class_counts = dict(zip(u.tolist(), n.tolist()))
        mean = np.mean(list(class_counts.values())) if class_counts else 1.0
        self.class_w = {c: (n / mean) ** -self.prior if self.prior else 1.0 for c, n in class_counts.items()}
        return self

    def predict(self, cv_vecs, top=3, with_neighbors=0):
        """cv_vecs: (n, d). Trả list (mỗi CV) các dict {category, score} giảm dần;
        with_neighbors>0 -> kèm danh sách JD gần nhất làm bằng chứng."""
        Q = np.atleast_2d(np.asarray(cv_vecs, dtype=np.float32))
        return self.predict_sims(Q @ self.V.T, top, with_neighbors)

    def predict_sims(self, S, top=3, with_neighbors=0):
        """Như predict nhưng nhận sẵn ma trận tương đồng CV x JD (vd. cosine embedding + tương đồng từ khóa)."""
        S = np.atleast_2d(S)
        k = min(self.k, S.shape[1])
        out = []
        for s in S:
            nn = np.argpartition(-s, k - 1)[:k]
            w = np.clip(s[nn], 0, None) ** self.power
            score = {}
            for c, wi in zip(self.cats[nn], w):
                score[c] = score.get(c, 0.0) + float(wi) * self.class_w.get(c, 1.0)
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
