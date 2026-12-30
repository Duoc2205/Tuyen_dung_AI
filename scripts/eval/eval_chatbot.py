"""Đánh giá chatbot chế độ cơ bản (không LLM) -> reports/chatbot.json.

  python -X utf8 scripts/eval/eval_chatbot.py [--n-cv 40] [--no-grounding] [--tune-only] [--out reports/chatbot.json]

1. Nhận dạng ý định: 200 câu hỏi có nhãn (scripts/eval/chatbot_questions.jsonl — bộ N7, docs/data.md mục 6; đa dạng
   cách hỏi: có/không dấu, viết tắt, lỗi gõ, tiếng Anh, câu ngoài phạm vi), 8 ý định × 25 câu.
   Chia dev/test 50/50 phân tầng theo ý định (seed 42). Luật từ khóa chỉnh trên dev; mô hình (chat_intent) học trên dev + N9
   (backend/app/data/chat_intents.jsonl, đã bỏ câu trùng / gần trùng test: Jaccard từ >= 0,8); test chỉ để báo cáo.
   Chọn C, ngưỡng và cách ghép luật – mô hình bằng kiểm tra chéo 5 phần x 5 lần, chấm trên N9 (luật chưa từng thấy N9).
   Đo accuracy, macro-F1, P/R/F1 từng ý định; độ chính xác chọn đúng việc được nhắc ("việc thứ 2"...).
2. Độ trung thực (grounding): chạy chatbot trên CV tổng hợp tập test qua đúng luồng hệ thống
   (ẩn danh -> trích xuất -> embedding -> gợi ý việc làm/nhóm ngành từ CSDL), mỗi CV hỏi cả 200 câu, rồi
   kiểm mọi con số %, "cần ở n/N việc", tên việc, kỹ năng trong câu trả lời có trong kết quả thuật toán
   (backend/app/services/chat_check.py). Cần CSDL đang chạy (docker compose up -d db) đã nạp tin.
"""
import argparse
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import pandas as pd  # noqa: E402

from app.services import chat_intent, chat_rules  # noqa: E402
from app.services.chat_check import check  # noqa: E402
from tdai.metrics import mean_ci, paired_compare  # noqa: E402

QFILE = ROOT / "scripts" / "eval" / "chatbot_questions.jsonl"
# câu hỏi có điều kiện hình thức / nguồn tin, kèm câu hỏi tiếp về một việc trong danh sách vừa hiện
FILTER_QS = [("Có việc freelance nào hợp với tôi không?", "Vì sao việc 1 phù hợp?"),
             ("Tìm việc trên trang khác cho tôi", "Vì sao việc 2 phù hợp?"),
             ("Có việc bán thời gian nào không?", "Vì sao việc 1 được gợi ý?")]
INTENTS = ["greet", "jobs", "explain", "missing", "improve", "category", "profile", "unknown"]


def load_questions():
    qs = [json.loads(l) for l in QFILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    rng = random.Random(42)
    by = defaultdict(list)
    for i, q in enumerate(qs):
        by[q["intent"]].append(i)
    for idx in by.values():  # phân tầng: mỗi ý định một nửa dev, một nửa test
        rng.shuffle(idx)
        for k, i in enumerate(idx):
            qs[i]["split"] = "dev" if k < len(idx) // 2 else "test"
    return qs


def intent_report(qs, detect):
    y = [q["intent"] for q in qs]
    p = [detect(q["q"]) for q in qs]
    per = {}
    for c in INTENTS:
        tp = sum(a == c and b == c for a, b in zip(y, p))
        fp = sum(a != c and b == c for a, b in zip(y, p))
        fn = sum(a == c and b != c for a, b in zip(y, p))
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        per[c] = {"p": round(pr, 4), "r": round(rc, 4), "f1": round(2 * pr * rc / (pr + rc) if pr + rc else 0.0, 4), "n": y.count(c)}
    correct = [int(a == b) for a, b in zip(y, p)]
    acc, lo, hi = mean_ci(correct)
    # chọn đúng việc được nhắc (chỉ câu có số thứ tự việc)
    jobs = [{"id": 1000 + i, "title": f"Vị trí mẫu {chr(65 + i)}"} for i in range(5)]
    refs = [q for q in qs if "job" in q]
    job_ok = sum(chat_rules._pick_job(q["q"], jobs)["id"] == 1000 + q["job"] - 1 for q in refs)
    return {
        "n": len(qs), "accuracy": round(acc, 4), "accuracy_ci95": [round(lo, 4), round(hi, 4)],
        "macro_f1": round(sum(v["f1"] for v in per.values()) / len(per), 4), "per_intent": per,
        "confusion": dict(Counter(f"{a}->{b}" for a, b in zip(y, p) if a != b).most_common()),
        "job_ref_accuracy": round(job_ok / len(refs), 4) if refs else None, "job_ref_n": len(refs),
        "errors": [{"q": q["q"], "gold": a, "pred": b} for q, a, b in zip(qs, y, p) if a != b],
    }


def tune() -> dict:
    """So các cách nhận dạng ý định bằng kiểm tra chéo trên N9 (dev luôn nằm trong phần học); không đụng tới test."""
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import f1_score
    from sklearn.model_selection import StratifiedKFold
    rows = chat_intent.load_train()
    X = chat_intent.encoder().encode([r["q"] for r in rows], "cv")
    y, n9 = np.array([r["intent"] for r in rows]), np.array([r["set"] == "N9" for r in rows])
    Xn, yn, Xd, yd = X[n9], y[n9], X[~n9], y[~n9]
    texts = [r["q"] for r in rows if r["set"] == "N9"]
    rule = np.array([chat_rules.detect_intent(q) for q in texts])
    hit = np.array([chat_rules.any_match(q) for q in texts])
    block = np.array([chat_rules.is_score_change(q) for q in texts])
    acc = defaultdict(list)
    for c in (10, 30, 100, 300):
        for seed in range(5):
            pred, prob = np.empty(len(yn), object), np.zeros(len(yn))
            for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(Xn, yn):
                m = LogisticRegression(C=c, max_iter=3000).fit(np.vstack([Xn[tr], Xd]), np.r_[yn[tr], yd])
                p = m.predict_proba(Xn[te])
                pred[te], prob[te] = m.classes_[p.argmax(1)], p.max(1)
            opts = {("model", c, 0.0): pred, ("rules_then_model", c, 0.0): np.where(hit, rule, pred)}
            opts |= {("model_then_rules", c, t): np.where(prob >= t, pred, rule) for t in (0.3, 0.4, 0.5, 0.6)}
            for k, v in opts.items():
                v = np.where(block, "unknown", v)
                acc[k].append((float(np.mean(v == yn)), float(f1_score(yn, v, average="macro"))))
    rank = sorted(({"method": k[0], "C": k[1], "min_prob": k[2], "accuracy": round(float(np.mean([a for a, _ in v])), 4),
                    "macro_f1": round(float(np.mean([f for _, f in v])), 4)} for k, v in acc.items()), key=lambda r: -r["accuracy"])
    best = {m: next(r for r in rank if r["method"] == m) for m in ("model_then_rules", "model", "rules_then_model")}
    return {"n": len(yn), "n_train": len(rows), "rules": {"accuracy": round(float(np.mean(rule == yn)), 4),
                                                         "macro_f1": round(float(f1_score(yn, rule, average="macro")), 4)},
            "best": best, "top5": rank[:5],
            "deployed_matches": rank[0]["method"] == "model_then_rules" and (rank[0]["C"], rank[0]["min_prob"]) == (chat_intent.C, chat_intent.MIN_PROB)}


def grounding(qs, n_cv):
    """Chạy chatbot trên CV tổng hợp tập test với dữ liệu thật từ CSDL; kiểm từng khẳng định."""
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import Category
    from app.services.chat import context_data
    from app.services.cv_pipeline import _get_parser
    from app.services.embedding import embed_cv
    from app.services.recommend import suggest_categories
    from tdai.anonymize import anonymize_cv
    from tdai.data import load_cvs

    cvs = load_cvs("synthetic_vi")
    cvs = cvs[cvs.split == "test"].sample(n=n_cv, random_state=42)
    parser = _get_parser()
    out = {"answers": 0, "claims": 0, "unsupported": 0, "answers_with_claims": 0, "answers_fully_grounded": 0,
           "by_intent": defaultdict(lambda: {"answers": 0, "claims": 0, "unsupported": 0}), "examples": [],
           "filtered": {"answers": 0, "claims": 0, "unsupported": 0, "lists": 0, "lists_with_jobs": 0, "external_jobs": 0,
                        "external_named": 0, "followup_same_list": 0}}
    t0 = time.perf_counter()
    with SessionLocal() as db:
        names = {c.slug: c.name for c in db.scalars(select(Category))}
        cname = lambda s: names.get(s, s)  # noqa: E731
        for r in cvs.itertuples():
            anon, _ = anonymize_cv(r.raw_text)
            parsed = parser.parse(anon)
            parsed.pop("experience_ranges", None)
            emb = embed_cv(parsed, anon[:300])
            cv = SimpleNamespace(parsed=parsed, embedding=emb, category_suggestions=suggest_categories(db, emb, text=anon))
            data = context_data(db, cv)
            for q in qs:
                intent = chat_intent.detect(q["q"])
                ans = chat_rules.answer(q["q"], data, cname, intent)
                res = check(ans, data, cname)
                b = out["by_intent"][intent]
                b["answers"] += 1
                b["claims"] += res["claims"]
                b["unsupported"] += len(res["unsupported"])
                out["answers"] += 1
                out["claims"] += res["claims"]
                out["unsupported"] += len(res["unsupported"])
                if res["claims"]:
                    out["answers_with_claims"] += 1
                    out["answers_fully_grounded"] += not res["unsupported"]
                if res["unsupported"] and len(out["examples"]) < 20:
                    out["examples"].append({"cv_id": r.cv_id, "q": q["q"], "unsupported": res["unsupported"]})
            f, t1 = out["filtered"], time.perf_counter()  # đo riêng, không tính vào "seconds"
            for q, follow in FILTER_QS:
                where = chat_rules.job_filter(q, detect=chat_intent.detect)
                data = context_data(db, cv, where=where)
                first = chat_rules.answer(q, data, cname, chat_intent.detect(q))
                f["lists"] += 1
                f["lists_with_jobs"] += bool(data["recommended_jobs"])
                f["external_jobs"] += sum(bool(j["external_source"]) for j in data["recommended_jobs"])
                f["external_named"] += first.count("(tin từ ")
                f["followup_same_list"] += chat_rules.job_filter(follow, [q], chat_intent.detect) == where
                for ans in (first, chat_rules.answer(follow, data, cname, chat_intent.detect(follow))):
                    res = check(ans, data, cname)
                    f["answers"] += 1
                    f["claims"] += res["claims"]
                    f["unsupported"] += len(res["unsupported"])
                    if res["unsupported"] and len(out["examples"]) < 20:
                        out["examples"].append({"cv_id": r.cv_id, "q": q, "unsupported": res["unsupported"]})
            t0 += time.perf_counter() - t1
    out["by_intent"] = dict(out["by_intent"])
    out["claim_support_rate"] = round(1 - out["unsupported"] / out["claims"], 4) if out["claims"] else None
    out["fully_grounded_rate"] = round(out["answers_fully_grounded"] / out["answers_with_claims"], 4) if out["answers_with_claims"] else None
    out["n_cv"] = n_cv
    out["seconds"] = round(time.perf_counter() - t0, 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-cv", type=int, default=40)
    ap.add_argument("--no-grounding", action="store_true")
    ap.add_argument("--tune-only", action="store_true", help="chỉ kiểm tra chéo trên tập huấn luyện, không chấm test")
    ap.add_argument("--out", default="reports/chatbot.json")
    a = ap.parse_args()
    cv = tune()
    print("[kiểm tra chéo trên N9] luật", cv["rules"], *cv["top5"], f"khớp cấu hình hệ thống: {cv['deployed_matches']}", sep="\n  ")
    if a.tune_only:
        return
    qs = load_questions()
    rep = {"questions": str(QFILE.relative_to(ROOT)), "label_source": "llm_generated",
           "split_sizes": dict(Counter(q["split"] for q in qs))}
    rep["intent_cv"] = cv
    test = [q for q in qs if q["split"] == "test"]
    m = chat_intent._model()
    only_model = lambda q: str(m.predict(chat_intent.encoder().encode([q], "cv"))[0])  # noqa: E731
    methods = {"rules": chat_rules.detect_intent, "model": only_model, "system": chat_intent.detect}
    for k, fn in methods.items():
        rep[f"intent_test_{k}"] = r = intent_report(test, fn)
        print(f"[test] {k}: accuracy {r['accuracy']} {r['accuracy_ci95']} macro-F1 {r['macro_f1']} chọn việc {r['job_ref_accuracy']}")
    ok = {k: [int(fn(q["q"]) == q["intent"]) for q in test] for k, fn in methods.items()}
    rep["system_vs_rules"] = paired_compare(pd.Series(ok["rules"]), pd.Series(ok["system"]))  # hệ thống − luật
    print("[test] hệ thống so với luật:", rep["system_vs_rules"])
    if not a.no_grounding:
        rep["grounding"] = grounding(qs, a.n_cv)
        g = rep["grounding"]
        print(f"[grounding] {g['answers']} câu trả lời, {g['claims']} khẳng định, không có trong dữ liệu: {g['unsupported']}"
              f" -> tỷ lệ có căn cứ {g['claim_support_rate']}, câu trả lời hoàn toàn có căn cứ {g['fully_grounded_rate']}")
        print("[theo điều kiện]", g["filtered"])
    out = ROOT / a.out
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", out)


if __name__ == "__main__":
    main()
