"""Tạo phiếu để NGƯỜI kiểm tra lại nhãn CV–JD do AI gán (CLAUDE.md: nhãn llm_annotation phải có người kiểm tra).

  python -X utf8 scripts/eval/make_review_sheet.py [--real 60 --manual 40]
  -> data/review/review_sheet.csv   (mở bằng Excel; điền cột human_label 0–3, ghi chú nếu cần)
  -> data/review/review_key.csv     (nhãn AI — KHÔNG mở khi đang chấm để tránh bị ảnh hưởng)
Sau khi chấm: python -X utf8 scripts/eval/eval_human_review.py

Lấy mẫu phân tầng theo nhãn AI (seed 42) từ real_vi (CV thật) và synthetic_vi_manual_labels; thứ tự xáo trộn.
Thang nhãn: 0 = không phù hợp (khác ngành) · 1 = cùng lĩnh vực nhưng lệch vị trí/thiếu nhiều kỹ năng
            2 = phù hợp một phần (đáp ứng phần lớn yêu cầu) · 3 = rất phù hợp (đáp ứng gần đủ, nên mời phỏng vấn).
File nằm trong data/ (không commit) vì chứa nội dung CV thật đã ẩn danh.
"""
import argparse

import numpy as np
import pandas as pd

from tdai.data import ROOT, eval_frame

OUT = ROOT / "data" / "review"


def stratified(df, n, seed):
    """Lấy n cặp, chia đều theo nhãn AI (nhãn hiếm lấy hết)."""
    rng = np.random.default_rng(seed)
    groups = {k: g.index.to_numpy() for k, g in df.groupby("label")}
    quota = {k: 0 for k in groups}
    left = n
    while left > 0 and any(quota[k] < len(v) for k, v in groups.items()):
        for k, v in groups.items():
            if left and quota[k] < len(v):
                quota[k] += 1
                left -= 1
    idx = np.concatenate([rng.choice(v, quota[k], replace=False) for k, v in groups.items()])
    return df.loc[idx]


def fmt_list(x, n=25):
    return ", ".join(list(x)[:n])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", type=int, default=60)
    ap.add_argument("--manual", type=int, default=40)
    a = ap.parse_args()
    parts = [stratified(eval_frame("real_vi"), a.real, 42).assign(set="real_vi"),
             stratified(eval_frame("synthetic_vi_manual_labels", None), a.manual, 43).assign(set="synthetic_vi_manual")]
    s = pd.concat(parts).sample(frac=1, random_state=42).reset_index(drop=True)
    s["review_id"] = [f"r{i + 1:03d}" for i in range(len(s))]
    sheet = pd.DataFrame({
        "review_id": s["review_id"],
        "cv_ky_nang": s["cv_skills"].map(fmt_list),
        "cv_hoc_van": s["cv_edu"],
        "cv_kinh_nghiem_thang": s["cv_exp"],
        "cv_noi_dung": s["cv_text"].str.slice(0, 1500),
        "jd_chuc_danh": s["jd_title"],
        "jd_ky_nang": s["jd_skills"].map(fmt_list),
        "jd_hoc_van_toi_thieu": s["jd_edu"],
        "jd_kinh_nghiem_thang": s["jd_exp"],
        "jd_noi_dung": s["jd_text"].str.slice(0, 1200),
        "human_label": "",
        "ghi_chu": "",
    })
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "review_sheet.csv"
    if f.exists():
        raise SystemExit(f"{f} đã có (có thể đang chấm dở) — xóa hoặc đổi tên trước khi tạo lại.")
    sheet.to_csv(f, index=False, encoding="utf-8-sig")  # BOM để Excel đọc đúng tiếng Việt
    s[["review_id", "set", "pair_id", "cv_id", "jd_id", "label"]].rename(columns={"label": "ai_label"}) \
        .to_csv(OUT / "review_key.csv", index=False, encoding="utf-8-sig")
    print(f"{len(sheet)} cặp -> {f}\n(nhãn AI ở {OUT / 'review_key.csv'} — đừng mở khi đang chấm)")
    print(s.groupby(["set", "label"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
