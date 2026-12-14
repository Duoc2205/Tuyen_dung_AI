"""So sánh trích xuất CV: quy tắc (tdai.parser) vs LLM kèm trích dẫn (tdai.extract_llm) -> reports/extraction.json.

  python -X utf8 scripts/eval/eval_extraction.py --limit 50 --runs 2

Cần ANTHROPIC_API_KEY trong .env (TỐN PHÍ API). Kết quả LLM cache ở data/cache/llm_extract/<prompt_version>/,
chạy lại không gọi API. Mọi CV đều được ẩn danh (tdai.anonymize) trước khi gửi.

Tập chấm (giống eval_parser.py):
  synthetic/pdf : `--limit` CV sinh đầu tiên (gold = .json cạnh file), mốc thời gian 2025-10
  real_vi       : 14 CV thật đã ẩn danh (gold = annotations), mốc 2026-12
Chỉ số: P/R/F1 kỹ năng, ngoại ngữ; độ đúng học vấn; MAE tháng kinh nghiệm; tỷ lệ giá trị bị loại vì trích dẫn
không có trong CV; độ nhất quán giữa các lần chạy (Jaccard); thời gian xử lý mỗi CV.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).parent))
from eval_parser import score  # noqa: E402
from tdai.anonymize import anonymize_cv  # noqa: E402
from tdai.data import PROC, load_cvs  # noqa: E402
from tdai.extract_llm import PROMPT_VERSION, SCHEMA, SYSTEM, claude_caller, consistency, verify  # noqa: E402
from tdai.parser import CVParser  # noqa: E402
from tdai.readers import read_any  # noqa: E402

CACHE = ROOT / "data" / "cache" / "llm_extract" / PROMPT_VERSION


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip() and v.strip() and k.strip() not in os.environ:
                os.environ[k.strip()] = v.strip()


def llm_raw(call, key, text, run):
    """Gọi LLM (có cache). Trả (raw_json, giây)."""
    f = CACHE / f"{key}_run{run}.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        return d["raw"], d["seconds"]
    t = time.perf_counter()
    raw = call(SYSTEM, f"<cv>\n{text}\n</cv>", SCHEMA)
    sec = time.perf_counter() - t
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"raw": raw, "seconds": sec}, ensure_ascii=False), encoding="utf-8")
    return raw, sec


def evaluate(name, items, ref, call, runs):
    """items: [(key, text_anonymized, gold)]."""
    rule = CVParser(ref=ref)
    t = time.perf_counter()
    rule_preds = [rule.parse(x) for _, x, _ in items]
    rule_sec = (time.perf_counter() - t) / len(items)
    golds = [g for _, _, g in items]
    llm_runs, secs = [], []
    for r in range(runs):
        preds = []
        for k, x, _ in items:
            raw, s = llm_raw(call, k, x, r)
            preds.append(verify(raw, x, ref))
            secs.append(s)
        llm_runs.append(preds)
        print(f"  {name} run {r}: xong {len(preds)} CV", flush=True)
    p0 = llm_runs[0]
    n_kept = sum(len(v) for p in p0 for v in p["evidence"].values())
    n_drop = sum(len(p["dropped"]) for p in p0)
    rep = {
        "rule": {**score(golds, rule_preds), "sec_per_cv": round(rule_sec, 3)},
        "llm": {**score(golds, p0), "sec_per_cv": round(float(np.mean(secs)), 2),
                "evidence_drop_rate": round(n_drop / max(1, n_kept + n_drop), 4)},
    }
    if runs > 1:
        cons = [consistency(a, b) for a, b in zip(llm_runs[0], llm_runs[1])]
        rep["llm"]["consistency_run0_vs_run1"] = {k: round(float(np.mean([c[k] for c in cons])), 4) for k in cons[0]}
    print(name, json.dumps(rep, ensure_ascii=False), flush=True)
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=50, help="số CV synthetic (mỗi CV = 1 lần gọi API / lần chạy)")
    ap.add_argument("--runs", type=int, default=2, help="số lần chạy lại để đo độ nhất quán")
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="low")
    a = ap.parse_args()
    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY") and not any(CACHE.glob("*.json")):
        sys.exit("Chưa có ANTHROPIC_API_KEY trong .env và chưa có cache -> không chạy được phần LLM.")
    call = claude_caller(model=a.model, effort=a.effort)

    docs = PROC / "synthetic_vi" / "docs"
    syn = []
    for f in sorted(docs.glob("*.json"))[:a.limit]:
        text, _ = anonymize_cv(read_any(docs / f"{f.stem}.pdf")[0])
        syn.append((f"syn_{f.stem}", text, json.loads(f.read_text(encoding="utf-8"))))
    real = [(f"real_{r['cv_id']}", anonymize_cv(r["raw_text"])[0], r) for r in load_cvs("real_vi").to_dict("records")]

    rep = {"prompt_version": PROMPT_VERSION, "model": a.model, "effort": a.effort, "runs": a.runs,
           "synthetic/pdf": evaluate("synthetic/pdf", syn, (2025, 10), call, a.runs),
           "real_vi": evaluate("real_vi", real, (2026, 12), call, a.runs)}
    (ROOT / "reports" / "extraction.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("->", ROOT / "reports" / "extraction.json")


if __name__ == "__main__":
    main()
