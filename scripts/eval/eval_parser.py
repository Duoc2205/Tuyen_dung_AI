"""Chấm CV parser -> reports/parser.json.

  python -X utf8 scripts/eval/eval_parser.py          # baseline vs cải tiến -> reports/parser.json
  python -X utf8 scripts/eval/eval_parser.py --tune   # dò ngưỡng độ đặc hiệu trên train+val -> reports/parser_tuning.json

Tập chấm:
  synthetic/pdf, synthetic/docx : 600 CV sinh đã render (gold = file .json cạnh file) — mốc thời gian 2025-10.
      Lưu ý: kỹ năng của CV sinh lấy từ cùng từ điển VietJobs nên F1 kỹ năng ở đây là cận trên.
      Chia theo split của CV: train+val dùng để hiệu chỉnh ngưỡng, test chỉ để báo cáo.
  synthetic/text_test           : 351 CV test dạng văn bản (raw_text) — tập test lớn hơn cho kỹ năng.
  real_vi                       : 14 CV thật đã ẩn danh (gold = annotations, real_vi.jsonl) — mốc 2026-12.
"baseline" = parser cũ (CVParser(skill_filter=False)); "improved" = gộp cách viết + lọc độ đặc hiệu
(tdai.parser.skill_specificity) + nhận viết tắt đứng riêng trong mục Kỹ năng.
"""
import argparse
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
from tdai.parser import SPEC_STRONG, SPEC_WEAK, CVParser  # noqa: E402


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


def load_sets():
    docs = PROC / "synthetic_vi" / "docs"
    cvs = load_cvs("synthetic_vi")
    split = dict(zip(cvs.cv_id, cvs.split))
    golds = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(docs.glob("*.json"))}
    sets = {}
    for ext in ["pdf", "docx"]:
        rows = [(g, read_any(docs / f"{k}.{ext}")[0], split.get(g.get("cv_id", k))) for k, g in golds.items()]
        sets[f"synthetic/{ext}"] = [(g, t) for g, t, sp in rows]
        sets[f"synthetic/{ext}/tune"] = [(g, t) for g, t, sp in rows if sp in ("train", "val")]
        sets[f"synthetic/{ext}/test"] = [(g, t) for g, t, sp in rows if sp == "test"]
    test = cvs[cvs.split == "test"].to_dict("records")
    sets["synthetic/text_test"] = [(r, r["raw_text"]) for r in test]
    sets["real_vi"] = [(r, r["raw_text"]) for r in load_cvs("real_vi").to_dict("records")]
    return sets


def run(rows, parser):
    return score([g for g, _ in rows], [parser.parse(t) for _, t in rows])


def tune(sets):
    rows = sets["synthetic/pdf/tune"] + sets["synthetic/docx/tune"]
    grid = []
    for ss in [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3]:
        for sw in [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01]:
            p = CVParser(ref=(2025, 10), spec_strong=ss, spec_weak=sw)
            preds = [p.parse(t) for _, t in rows]
            f = field_f1([g["technical_skills"] for g, _ in rows], [x["technical_skills"] for x in preds])
            grid.append({"spec_strong": ss, "spec_weak": sw, **f})
            print(grid[-1], flush=True)
    # spec_weak = 1.01 tắt hẳn vùng ngoài mục Kỹ năng: tốt nhất trên CV sinh (gold chỉ lấy từ danh sách kỹ năng)
    # nhưng CV không có mục Kỹ năng sẽ ra rỗng -> ràng buộc thiết kế: vẫn phải quét vùng khác (spec_weak <= 0.9)
    best_any = max(grid, key=lambda r: r["f1"])
    best = max((r for r in grid if r["spec_weak"] <= 0.9), key=lambda r: r["f1"])
    print("best (rang buoc)", best, "| khong rang buoc", best_any)
    (ROOT / "reports" / "parser_tuning.json").write_text(json.dumps(
        {"tune_set": "synthetic pdf+docx, split train+val", "n": len(rows), "constraint": "spec_weak <= 0.9",
         "best": best, "best_unconstrained": best_any, "grid": grid},
        ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tune", action="store_true")
    args = ap.parse_args()
    sets = load_sets()
    if args.tune:
        return tune(sets)
    rep = {"thresholds": {"spec_strong": SPEC_STRONG, "spec_weak": SPEC_WEAK}}
    for name, rows in sets.items():
        if name.endswith("/tune"):
            continue
        ref = (2026, 12) if name == "real_vi" else (2025, 10)
        rep[name] = run(rows, CVParser(ref=ref))
        rep[name]["baseline_tech_skills"] = run(rows, CVParser(ref=ref, skill_filter=False))["tech_skills"]
        print(name, "improved", rep[name]["tech_skills"], "baseline", rep[name]["baseline_tech_skills"], flush=True)
    (ROOT / "reports" / "parser.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
