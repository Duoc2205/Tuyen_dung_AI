"""Mức phổ biến của câu chữ có thể phân biệt đối xử trong tin VietJobs (tdai.jd_check) -> reports/jd_check.json.

Số liệu mô tả cho báo cáo (vì sao cần chức năng "kiểm tra tin trước khi đăng"): tỷ lệ tin bị cảnh báo theo từng loại
và theo nhóm ngành, kèm vài trích dẫn mẫu mỗi loại để người kiểm tra độ chính xác của quy tắc.
Lưu ý: quy tắc được dò trên chính dữ liệu này (mô tả, không phải đánh giá tổng quát hóa); độ chính xác của cảnh báo
cần người xem mẫu (data/review/jd_check_sample.csv, không commit) — không do AI tự chấm.
"""
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from tdai.jd_check import RULES, check_bias

ROOT = Path(__file__).resolve().parents[2]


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
    (ROOT / "reports/jd_check.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    out = ROOT / "data/review/jd_check_sample.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    s.assign(human_ok="").to_csv(out, index=False, encoding="utf-8-sig")  # cột human_ok để người chấm điền
    print(f"{n} tin, bị cảnh báo {any_hit} ({any_hit / n:.1%})")
    for k, v in rep["by_rule"].items():
        print(f"  {v['label']:<22} {v['jobs']:>6}  {v['rate']:.2%}")
    print("->", ROOT / "reports/jd_check.json", "| mẫu cho người chấm:", out)


if __name__ == "__main__":
    main()
