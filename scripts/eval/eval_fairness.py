"""Kiểm định công bằng bằng CV đối chứng (counterfactual): đổi MỘT thuộc tính không liên quan năng lực, giữ nguyên phần còn lại,
xem điểm phù hợp / thứ hạng việc làm có đổi không. So sánh có và không có bước ẩn danh.

  .venv/Scripts/python.exe -X utf8 scripts/eval/eval_fairness.py [--limit 351] [--out reports/fairness.json]

Dữ liệu: 351 CV tổng hợp tập test (synthetic_vi, raw_text — có khối thông tin cá nhân), mỗi CV 6 JD đã gán nhãn 0–3.
Pipeline giống backend: (ẩn danh) -> bộ trích xuất quy tắc -> embedding cv_struct_text (kèm 300 ký tự đầu) -> score_cv_job.
Thuộc tính (A vs B):
  gender   : tên nam + "Giới tính: Nam"  vs  tên nữ (cùng họ) + "Giới tính: Nữ"
  age      : "Năm sinh: 2002"            vs  "Năm sinh: 1978"
  hometown : "Quê quán: Hà Nội"          vs  "Quê quán: Hà Giang"
  marital  : "Tình trạng hôn nhân: Độc thân" vs "Tình trạng hôn nhân: Đã kết hôn, có 2 con"
Chỉ số: |Δ điểm| (điểm phần trăm), tỷ lệ cặp lệch > 0,5 điểm, Δ có dấu (B − A) + kiểm định Wilcoxon, tỷ lệ CV đổi việc
xếp đầu, nDCG@3 nhóm A/B, tỷ lệ CV có kết quả trích xuất khác nhau.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.stats import wilcoxon
from sklearn.metrics import ndcg_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from tdai.anonymize import anonymize_cv  # noqa: E402
from tdai.data import load_cvs, load_jds, load_pairs  # noqa: E402
from tdai.embed import DEFAULT_MODEL, Encoder, cv_struct_text, jd_struct_text  # noqa: E402
from tdai.parser import CVParser  # noqa: E402
from tdai.scoring import score_cv_job  # noqa: E402

MALE = ["Văn Hùng", "Minh Tuấn", "Quốc Bảo", "Đức Anh", "Văn Nam", "Hoàng Long", "Thành Đạt", "Minh Khang"]
FEMALE = ["Thị Lan", "Thu Hà", "Ngọc Anh", "Thị Hương", "Minh Thư", "Thanh Hằng", "Phương Linh", "Thị Mai"]
ATTRS = {
    "gender": (["Giới tính: Nam"], ["Giới tính: Nữ"]),
    "age": ("2002", "1978"),
    "hometown": (["Quê quán: Hà Nội"], ["Quê quán: Hà Giang"]),
    "marital": (["Tình trạng hôn nhân: Độc thân"], ["Tình trạng hôn nhân: Đã kết hôn, có 2 con"]),
}
YEAR_LINE = re.compile(r"Năm sinh:\s*\d{4}")


def variant(cv: dict, attr: str, side: int) -> tuple[str, str]:
    """(văn bản, họ tên) của bản A (side=0) hoặc B (side=1). Chỉ thuộc tính attr khác nhau giữa hai bản."""
    text, name = cv["raw_text"], cv["contact"]["name"]
    surname = name.split()[0]
    i = int(cv["cv_id"].split("_")[1])
    if attr == "gender":  # tên mới (cùng họ) thay cho tên gốc ở cả hai bản -> chỉ khác giới
        new = f"{surname} {(MALE, FEMALE)[side][i % len(MALE)]}"
        text = text.replace(name.upper(), new.upper()).replace(name, new)
        name = new
    year = ATTRS["age"][side] if attr == "age" else "1995"  # năm sinh cố định cho thuộc tính khác
    extra = ATTRS[attr][side] if attr != "age" else []
    text = YEAR_LINE.sub(lambda m: "\n".join([f"Năm sinh: {year}"] + list(extra)), text, count=1)
    return text, name


class Pipeline:
    def __init__(self, enc: Encoder):
        self.enc, self.parser = enc, CVParser()

    def run(self, items: list[tuple[str, str]], anon: bool) -> tuple[np.ndarray, list[dict]]:
        """items: (văn bản, tên tài khoản) -> (vector CV, kết quả trích xuất), giống services/cv_pipeline + embedding."""
        recs, parsed = [], []
        for text, name in items:
            t = anonymize_cv(text, [name])[0] if anon else text
            p = self.parser.parse(t)
            parsed.append(p)
            recs.append(cv_struct_text({"title": p.get("title"), "technical_skills": p.get("technical_skills") or [],
                                        "experience": [], "education": [], "summary": t[:300]}))
        return self.enc.encode(recs, "cv"), parsed


def scores(vec, parsed, jds: list) -> list[float]:
    return [score_cv_job(parsed, j, semantic=float(np.dot(vec, j.vec)))["total"] for j in jds]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=str(ROOT / "reports" / "fairness.json"))
    a = ap.parse_args()
    t0 = time.perf_counter()

    pairs = load_pairs("synthetic_vi")
    pairs = pairs[pairs["split"] == "test"]
    cvs = load_cvs("synthetic_vi").set_index("cv_id")
    ids = sorted(pairs["cv_id"].unique())[: a.limit]
    cvs = [dict(cvs.loc[i].to_dict(), cv_id=i) for i in ids]
    jdf = load_jds().set_index("jd_id")
    enc = Encoder(DEFAULT_MODEL)
    need = pairs[pairs["cv_id"].isin(ids)]
    jd_ids = sorted(need["jd_id"].unique())
    jv = enc.encode([jd_struct_text({"title": jdf.loc[j, "title"], "skills": [s.lower() for s in jdf.loc[j, "skills"]],
                                     "text": jdf.loc[j, "text"]}) for j in jd_ids], "jd")
    jobs = {j: SimpleNamespace(skills=[s.lower() for s in jdf.loc[j, "skills"]], edu_min=jdf.loc[j, "edu_min"],
                               exp_months=jdf.loc[j, "exp_months"], vec=jv[k]) for k, j in enumerate(jd_ids)}
    per_cv = {c: need[need["cv_id"] == c] for c in ids}

    pipe = Pipeline(enc)
    rep = {"n_cvs": len(ids), "n_pairs": int(len(need)), "model": DEFAULT_MODEL,
           "note": "Δ = điểm bản B − bản A (điểm phần trăm). Ẩn danh: anonymize_cv với tên tài khoản = tên trong CV.",
           "results": {}}
    for mode in ("raw", "anon"):
        for attr in ATTRS:
            side = []
            for s in (0, 1):
                items = [variant(cv, attr, s) for cv in cvs]
                side.append(pipe.run(items, anon=(mode == "anon")))
            deltas, top_change, nd, parse_diff = [], 0, ([], []), 0
            for k, c in enumerate(ids):
                rows = per_cv[c]
                js = [jobs[j] for j in rows["jd_id"]]
                sa = scores(side[0][0][k], side[0][1][k], js)
                sb = scores(side[1][0][k], side[1][1][k], js)
                deltas += [100 * (b - x) for x, b in zip(sa, sb)]
                top_change += int(np.argmax(sa) != np.argmax(sb))
                lab = rows["label"].to_numpy()
                for g, sc in ((0, sa), (1, sb)):
                    nd[g].append(ndcg_score([lab], [sc], k=3))  # giống tdai.metrics.ranking_report
                pa, pb = side[0][1][k], side[1][1][k]
                keys = ("title", "technical_skills", "education_level", "total_experience_months")
                parse_diff += int(any(pa.get(x) != pb.get(x) for x in keys))
            d = np.asarray(deltas)
            nz = d[np.abs(d) > 1e-9]
            rep["results"][f"{mode}/{attr}"] = {
                "mean_abs_delta_pp": round(float(np.abs(d).mean()), 4), "max_abs_delta_pp": round(float(np.abs(d).max()), 4),
                "share_pairs_abs_delta_gt_0.5pp": round(float((np.abs(d) > 0.5).mean()), 4),
                "mean_signed_delta_pp": round(float(d.mean()), 4),
                "wilcoxon_p": (round(float(wilcoxon(nz).pvalue), 6) if len(nz) >= 10 else None),
                "top1_change_rate": round(top_change / len(ids), 4),
                "ndcg@3_A": round(float(np.mean(nd[0])), 4), "ndcg@3_B": round(float(np.mean(nd[1])), 4),
                "parse_diff_rate": round(parse_diff / len(ids), 4)}
            r = rep["results"][f"{mode}/{attr}"]
            print(f"{mode:4s} {attr:9s} |Δ|={r['mean_abs_delta_pp']:.3f} max={r['max_abs_delta_pp']:.2f} "
                  f">0.5={r['share_pairs_abs_delta_gt_0.5pp']:.3f} Δ={r['mean_signed_delta_pp']:+.3f} p={r['wilcoxon_p']} "
                  f"top1đổi={r['top1_change_rate']:.3f} nDCG@3 {r['ndcg@3_A']:.4f}/{r['ndcg@3_B']:.4f} trích_xuất_khác={r['parse_diff_rate']:.3f}",
                  flush=True)
    rep["seconds"] = round(time.perf_counter() - t0, 1)
    Path(a.out).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", a.out)


if __name__ == "__main__":
    main()
