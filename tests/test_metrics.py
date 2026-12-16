import pandas as pd
import pytest

from tdai.metrics import field_f1, ranking_report, span_f1


def test_ranking_perfect_order():
    df = pd.DataFrame({"q": [1, 1, 1, 2, 2], "label": [3, 1, 0, 2, 0], "pred": [0.9, 0.5, 0.1, 0.8, 0.2]})
    r = ranking_report(df, "q")
    assert r["ndcg@3"] == pytest.approx(1.0)
    assert r["mrr"] == 1.0 and r["spearman"] == pytest.approx(1.0)


def test_ranking_reversed_order_is_worse():
    df = pd.DataFrame({"q": [1, 1, 1], "label": [3, 1, 0], "pred": [0.1, 0.5, 0.9]})
    r = ranking_report(df, "q")
    assert r["ndcg@3"] < 1 and r["mrr"] == pytest.approx(1 / 3, abs=1e-3) and r["spearman"] == pytest.approx(-1.0)


def test_span_f1():
    gold = [{(0, 5, "NAME"), (10, 20, "SKILL")}]
    pred = [{(0, 5, "NAME"), (11, 20, "SKILL")}]
    r = span_f1(gold, pred)
    assert r["micro_f1"] == 0.5 and r["per_label"] == {"NAME": 1.0, "SKILL": 0.0}


def test_field_f1_case_insensitive():
    assert field_f1([["Python", "SQL"]], [["python", "java"]])["f1"] == 0.5


def test_precision_at_k_and_topk():
    from tdai.metrics import topk_accuracy
    df = pd.DataFrame({"q": [1, 1, 1], "label": [0, 3, 2], "pred": [0.9, 0.5, 0.1]})
    r = ranking_report(df, "q", ks=(1, 3))
    assert r["p@1"] == 0.0 and r["p@3"] == pytest.approx(2 / 3, abs=1e-3)
    assert topk_accuracy(["a", "b"], [["a", "c"], ["c", "d", "b"]]) == {"top1": 0.5, "top3": 1.0, "n": 2}


def test_paired_compare_and_holm():
    import pandas as pd
    from tdai.metrics import holm, mean_ci, paired_compare
    a = pd.Series([0.5, 0.6, 0.7, 0.4, 0.5, 0.6, 0.55], index=list("abcdefg"))
    r = paired_compare(a, a + 0.1)
    assert r["mean_diff"] == 0.1 and r["ci95"] == [0.1, 0.1] and r["wilcoxon_p"] < 0.05
    assert paired_compare(a, a)["wilcoxon_p"] is None          # không có chênh lệch nào
    assert holm({"x": 0.01, "y": 0.04, "z": None}) == {"x": 0.02, "y": 0.04}
    m, lo, hi = mean_ci(a)
    assert lo <= m <= hi
