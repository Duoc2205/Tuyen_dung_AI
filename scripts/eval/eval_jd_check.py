"""Mức phổ biến của câu chữ có thể phân biệt đối xử trong tin VietJobs (tdai.jd_check) -> reports/jd_check.json.

Số liệu mô tả cho báo cáo (vì sao cần chức năng "kiểm tra tin trước khi đăng"): tỷ lệ tin bị cảnh báo theo từng loại
và theo nhóm ngành, kèm vài trích dẫn mẫu mỗi loại để người kiểm tra độ chính xác của quy tắc.
Lưu ý: quy tắc được dò trên chính dữ liệu này (mô tả, không phải đánh giá tổng quát hóa); độ chính xác của cảnh báo
xem trên mẫu data/review/jd_check_sample.csv (không commit), cột ok (1 đúng / 0 nhầm) + ly_do; nhãn hiện có do AI
(Claude) chấm — báo cáo ghi rõ nguồn nhãn (LABEL_SOURCE).

  python -X utf8 scripts/eval/eval_jd_check.py            # quét toàn bộ tin + lấy mẫu (không ghi đè mẫu đã chấm)
  python -X utf8 scripts/eval/eval_jd_check.py --review   # sau khi chấm bằng label_jd_check.py: độ chính xác theo loại
"""
import argparse
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from tdai.jd_check import RULES, check_bias

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data/review/jd_check_sample.csv"
REPORT = ROOT / "reports/jd_check.json"


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    """Khoảng tin cậy 95% Wilson cho tỷ lệ k/n (đúng hơn xấp xỉ chuẩn khi n nhỏ hoặc tỷ lệ gần 0/1)."""
    if not n:
        return [0.0, 0.0]
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


LABEL_SOURCE = ("AI (Claude) chấm đúng/sai từng cảnh báo theo tiêu chí của label_jd_check.py, căn cứ BLLĐ 2019 "
                "Điều 3 khoản 8 — báo cáo ghi rõ là nhãn AI")


def add_review(rep: dict) -> bool:
    """Precision của cảnh báo (cột ok: 1 đúng, 0 nhầm) trên mẫu 30 cảnh báo/loại (seed 42) -> rep["label_review"]."""
    for k in ("human_review", "ai_review", "human_ai_agreement", "label_review"):
        rep.pop(k, None)
    s = pd.read_csv(SAMPLE, dtype=str, keep_default_na=False)
    s = s[s["ok"].isin(["0", "1"])] if "ok" in s else s.iloc[:0]
    if s.empty:
        return False
    ok = s["ok"].astype(int)
    labels = {r["key"]: r["label"] for r in RULES}
    by_rule = {k: {"label": labels.get(k, k), "n": int(len(g)), "correct": int(g.astype(int).sum()),
                   "precision": round(float(g.astype(int).mean()), 4), "ci95": wilson(int(g.astype(int).sum()), len(g))}
               for k, g in s.groupby("key")["ok"]}
    errors = s[s["ok"] == "0"]
    rep["label_review"] = {
        "label_source": LABEL_SOURCE, "n": int(len(s)), "correct": int(ok.sum()),
        "precision": round(float(ok.mean()), 4), "ci95": wilson(int(ok.sum()), len(s)), "by_rule": by_rule,
        # tỷ lệ tin THẬT SỰ có câu chữ phân biệt ≈ tỷ lệ bị cảnh báo x precision của loại đó
        "estimated_true_rate": {k: round(rep["by_rule"][k]["rate"] * v["precision"], 4)
                                for k, v in by_rule.items() if k in rep.get("by_rule", {})},
        "errors": [{"key": r["key"], "match": r["match"], "ly_do": r.get("ly_do", "")} for _, r in errors.iterrows()],
    }
    return True


def print_review(rep: dict):
    if "label_review" not in rep:
        print("Chưa có cảnh báo nào được chấm (cột ok trống) — chạy label_jd_check.py để chấm.")
        return
    o = rep["label_review"]
    print(f"{o['n']} cảnh báo, đúng {o['correct']} -> precision {o['precision']:.1%} (KTC95% {o['ci95'][0]:.1%}–{o['ci95'][1]:.1%})")
    for v in o["by_rule"].values():
        print(f"  {v['label']:<22} {v['correct']:>3}/{v['n']:<3} {v['precision']:.1%}  (KTC95% {v['ci95'][0]:.1%}–{v['ci95'][1]:.1%})")


def review_only():
    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    add_review(rep)
    REPORT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print_review(rep)
    print("->", REPORT)


def main():
    t0 = time.time()
    d = pd.read_parquet(ROOT / "data/processed/vietjobs/jobs_clean.parquet",
                        columns=["jd_id", "job_title", "category", "requirements_text", "description"])
    text = (d["job_title"].fillna("") + "\n" + d["requirements_text"].fillna("") + "\n" + d["description"].fillna(""))
    per_rule, per_cat, cat_total, any_hit = Counter(), defaultdict(Counter), Counter(d["category"]), 0
    sample = []
    for jd_id, cat, t in zip(d["jd_id"], d["category"], text):
        ws = check_bias(t)
        ks = {w["key"] for w in ws}
        any_hit += bool(ks)
        for k in ks:
            per_rule[k] += 1
            per_cat[cat][k] += 1
        for w in ws:
            sample.append({"jd_id": jd_id, "key": w["key"], "match": w["match"], "quote": w["quote"][:300]})
    n = len(d)
    # 30 cảnh báo ngẫu nhiên (seed 42) mỗi loại để người chấm đúng/sai; 3 cái đầu làm ví dụ trong báo cáo
    s = pd.DataFrame(sample)
    s = s.sample(frac=1, random_state=42).groupby("key").head(30).sort_values("key", kind="stable") if len(s) else s
    examples = {k: g["quote"].str.slice(0, 200).head(3).tolist() for k, g in s.groupby("key")} if len(s) else {}
    rep = {
        "jobs": n, "flagged_any": any_hit, "flagged_any_rate": round(any_hit / n, 4),
        "by_rule": {r["key"]: {"label": r["label"], "severity": r["severity"], "jobs": per_rule[r["key"]],
                               "rate": round(per_rule[r["key"]] / n, 4)} for r in RULES},
        "by_category": {c: {"jobs": cat_total[c], **{k: round(v / cat_total[c], 4) for k, v in per_cat[c].items()}}
                        for c in sorted(cat_total, key=lambda c: -cat_total[c])},
        "examples": examples,
        "note": "Quy tắc dò trên chính VietJobs; độ chính xác cảnh báo cần người xem mẫu data/review/jd_check_sample.csv.",
        "seconds": round(time.time() - t0, 1),
    }
    out = SAMPLE
    out.parent.mkdir(parents=True, exist_ok=True)
    old = pd.read_csv(out, dtype=str, keep_default_na=False) if out.exists() else pd.DataFrame()
    labeled = "ok" in old and old["ok"].isin(["0", "1"]).any()
    if labeled:  # giữ nhãn đã chấm (mẫu cố định seed 42 nên không cần lấy lại)
        add_review(rep)
        print("Mẫu đã có nhãn — giữ nguyên, không ghi đè.")
    else:
        s.assign(ok="", ly_do="").to_csv(out, index=False, encoding="utf-8-sig")  # cột ok (1 đúng / 0 nhầm) để chấm
    REPORT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{n} tin, bị cảnh báo {any_hit} ({any_hit / n:.1%})")
    for k, v in rep["by_rule"].items():
        print(f"  {v['label']:<22} {v['jobs']:>6}  {v['rate']:.2%}")
    print("->", REPORT, "| mẫu cho người chấm:", out)
    if labeled:
        print_review(rep)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", action="store_true", help="chỉ tính độ chính xác từ mẫu đã chấm (không quét lại tin)")
    review_only() if ap.parse_args().review else main()
