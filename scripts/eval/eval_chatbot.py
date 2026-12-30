"""Đánh giá chatbot chế độ cơ bản (không LLM) -> reports/chatbot.json.

  python -X utf8 scripts/eval/eval_chatbot.py [--n-cv 40] [--no-grounding] [--out reports/chatbot.json]

1. Nhận dạng ý định: 200 câu hỏi có nhãn (scripts/eval/chatbot_questions.jsonl — bộ N7, docs/data.md mục 6; đa dạng
   cách hỏi: có/không dấu, viết tắt, lỗi gõ, tiếng Anh, câu ngoài phạm vi), 8 ý định × 25 câu.
   Chia dev/test 50/50 phân tầng theo ý định (seed 42). Chỉ xem lỗi trên dev để sửa luật; test để báo cáo.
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

from app.services import chat_rules  # noqa: E402
from app.services.chat_check import check  # noqa: E402
from tdai.metrics import mean_ci  # noqa: E402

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


def intent_report(qs):
    y = [q["intent"] for q in qs]
    p = [chat_rules.detect_intent(q["q"]) for q in qs]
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
            cv = SimpleNamespace(parsed=parsed, embedding=emb, category_suggestions=suggest_categories(db, emb))
            data = context_data(db, cv)
            for q in qs:
                ans = chat_rules.answer(q["q"], data, cname)
                res = check(ans, data, cname)
                intent = chat_rules.detect_intent(q["q"])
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
                where = chat_rules.job_filter(q)
                data = context_data(db, cv, where=where)
                first = chat_rules.answer(q, data, cname)
                f["lists"] += 1
                f["lists_with_jobs"] += bool(data["recommended_jobs"])
                f["external_jobs"] += sum(bool(j["external_source"]) for j in data["recommended_jobs"])
                f["external_named"] += first.count("(tin từ ")
                f["followup_same_list"] += chat_rules.job_filter(follow, [q]) == where
                for ans in (first, chat_rules.answer(follow, data, cname)):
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
    ap.add_argument("--out", default="reports/chatbot.json")
    a = ap.parse_args()
    qs = load_questions()
    rep = {"questions": str(QFILE.relative_to(ROOT)), "label_source": "llm_generated",
           "split_sizes": dict(Counter(q["split"] for q in qs))}
    for sp in ("dev", "test"):
        rep[f"intent_{sp}"] = intent_report([q for q in qs if q["split"] == sp])
        print(f"[{sp}] accuracy {rep[f'intent_{sp}']['accuracy']} macro-F1 {rep[f'intent_{sp}']['macro_f1']}"
              f" chọn việc {rep[f'intent_{sp}']['job_ref_accuracy']}")
    rep["intent_all"] = {k: v for k, v in intent_report(qs).items() if k != "errors"}
    for e in rep["intent_dev"]["errors"]:  # chỉ in lỗi dev (test giữ kín để báo cáo)
        print("  dev lỗi:", e)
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
