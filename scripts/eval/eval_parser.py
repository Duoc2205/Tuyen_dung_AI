"""Chấm CV parser -> reports/parser.json.

  python -X utf8 scripts/eval/eval_parser.py

Tập chấm:
  synthetic/pdf, synthetic/docx : 600 CV sinh đã render (gold = file .json cạnh file) — mốc thời gian 2025-10.
      Lưu ý: kỹ năng của CV sinh lấy từ cùng từ điển VietJobs nên F1 kỹ năng ở đây là cận trên.
  real_vi                       : 14 CV thật đã ẩn danh (gold = annotations, real_vi.jsonl) — mốc 2026-12.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "data"))
from tdai.readers import read_any  # noqa: E402
from tdai.data import PROC, load_cvs  # noqa: E402
from tdai.metrics import field_f1  # noqa: E402
from tdai.parser import CVParser  # noqa: E402


def tok_f1(a, b):
    a, b = set(re.findall(r"\w+", (a or "").lower())), set(re.findall(r"\w+", (b or "").lower()))
    if not a or not b:
        return 0.0
    i = len(a & b)
    return 2 * i / (len(a) + len(b))


def score(golds, preds):
    g_exp = np.array([g["total_experience_months"] or 0 for g in golds], float)
    p_exp = np.array([p["total_experience_months"] for p in preds], float)
    return {
        "n": len(golds),
        "title_tokF1": round(float(np.mean([tok_f1(g["title"], p["title"]) for g, p in zip(golds, preds)])), 4),
        "tech_skills": field_f1([g["technical_skills"] for g in golds], [p["technical_skills"] for p in preds]),
        "soft_skills": field_f1([g["soft_skills"] for g in golds], [p["soft_skills"] for p in preds]),
        "languages": field_f1([[re.split(r"\s*[(–-]", l)[0] for l in g.get("languages") or []] for g in golds],
                              [p["languages"] for p in preds]),
        "edu_acc": round(float(np.mean([g["education_level"] == p["education_level"] for g, p in zip(golds, preds)])), 4),
        "exp_MAE_months": round(float(np.abs(g_exp - p_exp).mean()), 2),
        "exp_within_6m": round(float((np.abs(g_exp - p_exp) <= 6).mean()), 4),
    }


def main():
    rep = {}
    docs = PROC / "synthetic_vi" / "docs"
    syn = CVParser(ref=(2025, 10))
    golds = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(docs.glob("*.json"))}
    for ext in ["pdf", "docx"]:
        preds = [syn.parse(read_any(docs / f"{k}.{ext}")[0]) for k in golds]
        rep[f"synthetic/{ext}"] = score(list(golds.values()), preds)
        print(f"synthetic/{ext}", rep[f"synthetic/{ext}"], flush=True)
    real = CVParser(ref=(2026, 12))
    cv = load_cvs("real_vi").to_dict("records")
    preds = [real.parse(r["raw_text"]) for r in cv]
    rep["real_vi"] = score(cv, preds)
    print("real_vi", rep["real_vi"])
    (ROOT / "reports" / "parser.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    # in vài ví dụ thật để soi lỗi
    for r, p in list(zip(cv, preds))[:14]:
        print(f"- {r['cv_id']} title gold={r['title']!r} pred={p['title']!r} | edu {r['education_level']}/{p['education_level']}"
              f" | exp {r['total_experience_months']}/{p['total_experience_months']} | sections={p['sections']}")


if __name__ == "__main__":
    main()
