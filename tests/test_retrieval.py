import numpy as np

from tdai.industry import IndustryKNN, align, en_shift, is_english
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


def test_only_english_cv_is_shifted():
    """Dời tâm chỉ áp cho CV tiếng Anh (kể cả khi có tên trường tiếng Việt); vector sau khi dời vẫn chuẩn hóa."""
    en = "Software engineer with five years of experience in Java, Spring Boot and Docker, building REST services for retail clients in Vietnam and Singapore, writing unit tests and mentoring two junior developers. Education: Đại học Đại Nam, Hanoi."
    vi = "Lập trình viên Java, Spring Boot, Docker, REST API, PostgreSQL. Kinh nghiệm: 2 năm phát triển phần mềm."
    assert is_english(en) and not is_english(vi) and not is_english("")
    v = np.zeros(len(en_shift()), dtype=np.float32)
    v[0] = 1
    assert (align(v, vi) == v).all()
    w = align(v, en)
    assert abs(np.linalg.norm(w) - 1) < 1e-5 and not np.allclose(w, v)
