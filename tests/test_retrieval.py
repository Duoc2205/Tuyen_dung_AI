import numpy as np

from tdai.industry import IndustryKNN
from tdai.retrieval import BM25Index, hybrid, rrf, tokenize


def test_tokenize_keeps_tech_symbols_and_bigrams():
    t = tokenize("Lập trình C++, C# và Node.js")
    assert {"c++", "c#", "node.js", "lập_trình"} <= set(t)
    assert "và" not in t


def test_bm25_ranks_relevant_doc_first():
    docs = ["tuyển lập trình viên java spring boot", "nhân viên kế toán tổng hợp", "giáo viên tiếng anh"]
    idx = BM25Index(docs, ["a", "b", "c"])
    assert idx.search("kinh nghiệm java spring", k=1)[0][0] == "a"
    s = idx.score("kế toán", ["c", "b"])
    assert s[1] > s[0]


def test_hybrid_and_rrf():
    bm, sem = np.array([10.0, 0.0, 5.0]), np.array([0.2, 0.9, 0.5])
    h = hybrid(bm, sem, alpha=0.5)
    assert h.argmax() in (0, 2) and np.all((h >= 0) & (h <= 1))
    assert rrf(bm, sem).shape == (3,)


def test_industry_knn_votes_by_similarity():
    V = np.array([[1, 0], [0.9, 0.1], [0, 1]], dtype=float)
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    knn = IndustryKNN(k=3).fit(V, ["it", "it", "ketoan"], ["j1", "j2", "j3"])
    p = knn.predict([[1.0, 0.05]], with_neighbors=2)[0]
    assert p["top"][0]["category"] == "it" and p["neighbors"][0]["jd_id"] in ("j1", "j2")
