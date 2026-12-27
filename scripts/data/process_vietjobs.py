"""Làm sạch bộ JD VietJobs -> data/processed/vietjobs/ (theo docs/data_schema.md, mục 1).

Cách dùng (từ gốc repo):
  .venv/Scripts/python.exe -X utf8 scripts/data/process_vietjobs.py
  (tuỳ chọn) --input data/jd/VietJobs.csv --out-dir data/processed/vietjobs --seed 42

Các bước:
  1. Đọc CSV (48.092 dòng), chuẩn hoá NFC/khoảng trắng, che PII ([EMAIL] [URL] [PHONE]).
  2. Gộp trùng theo jd_id = md5(job_title + description). Bản trùng có thể mang nhãn ngành
     khác nhau -> categories_all, nhãn chính = đa số (hoà: ưu tiên nhãn khác 'nhóm_nghề_khác',
     rồi nhãn phổ biến hơn trong toàn bộ dữ liệu), label_conflict.
     Các cột khác lấy từ dòng gốc đầu tiên mang nhãn chính.
  3. Chuẩn hoá lương / kinh nghiệm / địa điểm (34 tỉnh sau sáp nhập 2025) / bậc học / kỹ năng
     bằng các hàm trong scripts/data/vj_normalize.py.
  4. Chia train/val/test 80/10/10 phân tầng theo nhãn chính, theo cụm mô tả gần-trùng
     (desc_group_id: các JD có mô tả chuẩn hoá giống nhau luôn cùng split). Seed 42.
Đầu ra: jobs_clean.parquet, jobs_clean_sample.csv (200 dòng), skills_by_category.csv,
        province_map.csv, vietjobs_stats.json.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

import vj_normalize as vn
from vj_normalize import (EDU_LEVELS, norm_text, norm_multiline, parse_list, norm_skills,
                          parse_experience_months, parse_salary, map_provinces,
                          infer_education_level, make_jd_id, desc_group_key, mask_pii)

OTHER_CAT = "nhóm_nghề_khác"
SPLITS = [("train", 0.8), ("val", 0.1), ("test", 0.1)]
LIST_COLS = ["categories_all", "provinces", "contract_type", "qualifications", "technical_skills",
             "soft_skills", "languages_required", "benefits"]


def pick_primary(cats, global_freq):
    """Nhãn chính: đa số; hoà -> nhãn khác OTHER_CAT; rồi nhãn phổ biến toàn cục; rồi theo tên."""
    c = Counter(cats)
    return sorted(c, key=lambda k: (-c[k], k == OTHER_CAT, -global_freq.get(k, 0), k))[0]


def assign_splits(groups, seed):
    """groups: DataFrame [desc_group_id, strat, size]. Trả về dict group -> split.

    Mỗi tầng: hoán vị ngẫu nhiên (seed), sắp ổn định theo kích thước giảm dần, gán tham lam vào
    split thiếu hụt nhiều nhất so với mục tiêu 80/10/10 (tính theo số bản ghi)."""
    rng = np.random.default_rng(seed)
    out = {}
    for strat in sorted(groups["strat"].unique()):
        g = groups[groups["strat"] == strat].sort_values("desc_group_id").reset_index(drop=True)
        g = g.iloc[rng.permutation(len(g))]
        g = g.sort_values("size", ascending=False, kind="stable")
        total = g["size"].sum()
        assigned = {name: 0 for name, _ in SPLITS}
        for gid, size in zip(g["desc_group_id"], g["size"]):
            deficits = [(frac * total - assigned[name], -i, name) for i, (name, frac) in enumerate(SPLITS)]
            name = max(deficits)[2]
            out[gid] = name
            assigned[name] += size
    return out


def masked(text, pii_counter):
    t, c = mask_pii(text)
    pii_counter.update({k: v for k, v in c.items() if v})
    return t


def describe_num(s):
    s = pd.Series(s).dropna().astype(float)
    if s.empty:
        return {}
    q = s.quantile([0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 1]).round(2)
    return {"count": int(s.size), "mean": round(float(s.mean()), 2),
            **{f"q{int(k * 100):02d}": float(v) for k, v in q.items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default="data/jd/VietJobs.csv")
    ap.add_argument("--out-dir", default="data/processed/vietjobs")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--sample-size", type=int, default=200)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stats = {"input": args.input, "seed": args.seed}

    df = pd.read_csv(args.input, dtype=str, keep_default_na=True)
    df = df.reset_index().rename(columns={"index": "row_idx"})
    stats["input_rows"] = int(len(df))
    stats["input_columns"] = [c for c in df.columns if c != "row_idx"]
    stats["missing_per_column"] = {c: int(df[c].isna().sum()) for c in stats["input_columns"]}
    stats["exact_duplicate_rows"] = int(df.drop(columns="row_idx").duplicated().sum())

    # ---- 1. khoá trùng + nhãn -------------------------------------------------
    df["category"] = df["category"].map(lambda x: norm_text(x))
    df["jd_id"] = [make_jd_id(t, d) for t, d in zip(df["job_title"].fillna(""), df["description"].fillna(""))]
    global_freq = df["category"].value_counts().to_dict()
    stats["category_rows_raw"] = {k: int(v) for k, v in global_freq.items()}

    # nhóm bằng dict Python (nhanh hơn nhiều so với groupby trên cột chuỗi Arrow)
    grp_rows = defaultdict(list)
    for ridx, jid, cat in zip(df["row_idx"].tolist(), df["jd_id"].tolist(), df["category"].tolist()):
        grp_rows[jid].append((ridx, cat))
    records_meta = []
    conflict_pairs = Counter()
    cmp_cols = ["location", "salary", "experience_required", "qualifications", "technical_skills",
                "soft_skills", "benefits", "requirements_text", "contract_type", "working_hours"]
    for jd_id, g in grp_rows.items():
        cats = [c for _, c in g]
        primary = pick_primary(cats, global_freq)
        cnt = Counter(cats)
        cats_all = [primary] + sorted([c for c in cnt if c != primary],
                                      key=lambda k: (-cnt[k], -global_freq.get(k, 0), k))
        rep_row = next(ridx for ridx, c in g if c == primary)
        if len(cats_all) > 1:
            conflict_pairs[" | ".join(sorted(cats_all))] += 1
        records_meta.append({"jd_id": jd_id, "rep_row": int(rep_row), "category": primary,
                             "categories_all": cats_all, "label_conflict": len(cats_all) > 1,
                             "n_duplicates": int(len(g)),
                             "majority_tie": sum(1 for v in cnt.values() if v == cnt[primary]) > 1})
    meta = pd.DataFrame(records_meta).sort_values("rep_row").reset_index(drop=True)
    multi = df[df.groupby("jd_id")["jd_id"].transform("size") > 1]
    nun = multi[["jd_id"] + cmp_cols].fillna("").groupby("jd_id").nunique()
    disagree = {c: int((nun[c] > 1).sum()) for c in cmp_cols}
    stats["dedup"] = {
        "records": int(len(meta)),
        "rows_merged_away": int(len(df) - len(meta)),
        "records_with_duplicates": int((meta["n_duplicates"] > 1).sum()),
        "n_duplicates_distribution": {str(k): int(v) for k, v in meta["n_duplicates"].value_counts().sort_index().items()},
        "label_conflict_records": int(meta["label_conflict"].sum()),
        "label_conflict_rate": round(float(meta["label_conflict"].mean()), 4),
        "majority_tie_records": int(meta["majority_tie"].sum()),
        "label_conflict_top_pairs": dict(conflict_pairs.most_common(25)),
        "field_disagreement_within_dup_groups": dict(disagree),
        "note": "các cột ngoài nhãn lấy từ dòng gốc đầu tiên mang nhãn chính",
    }
    # ---- 2. chuẩn hoá từng bản ghi --------------------------------------------
    raw = {int(rec["row_idx"]): rec for rec in df.to_dict("records")}
    pii = Counter()
    rows = []
    unmapped_tokens = Counter()
    loc_flags = Counter()
    edu_source = Counter()
    sal_flags = Counter()
    sal_avg_diff = 0
    exp_unparsed = 0
    raw_skill_uniques = set()
    for m in meta.itertuples(index=False):
        r = {k: (None if (isinstance(v, float) and v != v) else v) for k, v in raw[m.rep_row].items()}
        title = masked(norm_text(r["job_title"]), pii)
        desc = masked(norm_multiline(r["description"]), pii)
        req = masked(norm_multiline(r["requirements_text"]), pii)
        quals = [masked(x, pii) for x in parse_list(r["qualifications"])]
        benefits = [masked(x, pii) for x in parse_list(r["benefits"])]
        tech_raw = [masked(x, pii) for x in parse_list(r["technical_skills"])]
        soft_raw = [masked(x, pii) for x in parse_list(r["soft_skills"])]
        raw_skill_uniques.update(norm_text(x, lower=True) for x in tech_raw)
        wh = norm_text(r["working_hours"])
        wh = masked(wh, pii) if wh else None

        loc = map_provinces(r["location"], detail=True)
        unmapped_tokens.update(loc["unmapped"])
        if loc["unmapped"]:
            loc_flags["rows_with_unmapped_token"] += 1
        if loc["provinces"]:
            loc_flags["rows_with_province"] += 1
        if loc["foreign"]:
            loc_flags["rows_foreign"] += 1
        if loc["nationwide"]:
            loc_flags["rows_nationwide"] += 1
        if len(loc["provinces"]) > 1:
            loc_flags["rows_multi_province"] += 1
        if not loc["unmapped"] and (loc["provinces"] or loc["foreign"] or loc["nationwide"]):
            loc_flags["rows_fully_mapped"] += 1

        sal = parse_salary(r["salary"], r["salary_avg"])
        for f in sal["flags"]:
            sal_flags[f] += 1
        if sal["negotiable"]:
            sal_flags["negotiable"] += 1
        if sal["avg"] is not None:
            try:
                orig_avg = float(str(r["salary_avg"]).split()[0])
                if abs(orig_avg - sal["avg"]) > 1.0:
                    sal_avg_diff += 1
            except ValueError:
                pass

        exp = parse_experience_months(r["experience_required"])
        if exp is None:
            exp_unparsed += 1
        edu, edu_d = infer_education_level(quals, req, return_detail=True)
        edu_source[edu_d["source"]] += 1

        langs_raw = norm_text(r["languages_required"], lower=True)
        langs = []
        for l in langs_raw.split(","):
            l = l.strip()
            if l and l != "unk" and l not in langs:
                langs.append(l)
        contract = []
        for c in norm_text(r["contract_type"]).split(","):
            c = c.strip()
            if c and c not in contract:
                contract.append(c)

        rows.append({
            "jd_id": m.jd_id,
            "job_title": title,
            "category": m.category,
            "categories_all": m.categories_all,
            "label_conflict": bool(m.label_conflict),
            "n_duplicates": int(m.n_duplicates),
            "location_raw": norm_text(r["location"]),
            "provinces": loc["provinces"],
            "country": norm_text(r["country"]),
            "contract_type": contract,
            "salary_negotiable": bool(sal["negotiable"]),
            "salary_min_mil": sal["min"],
            "salary_max_mil": sal["max"],
            "salary_avg_mil": sal["avg"],
            "salary_flag": ",".join(sal["flags"]) if sal["flags"] else None,
            "experience_months": exp,
            "education_level_min": edu,
            "qualifications": quals,
            "technical_skills": norm_skills(tech_raw),
            "soft_skills": norm_skills(soft_raw),
            "languages_required": langs,
            "benefits": benefits,
            "working_hours": wh,
            "description": desc,
            "requirements_text": req,
            "desc_group_id": desc_group_key(r["description"]),
        })
    out = pd.DataFrame(rows)
    assert out["jd_id"].is_unique

    # ---- 3. chia split theo cụm mô tả -----------------------------------------
    gcat = (out.groupby("desc_group_id")["category"]
            .agg(lambda s: pick_primary(s.tolist(), global_freq)))
    gsize = out.groupby("desc_group_id").size()
    groups = pd.DataFrame({"desc_group_id": gsize.index, "size": gsize.values,
                           "strat": gcat.reindex(gsize.index).values})
    split_of = assign_splits(groups, args.seed)
    out["split"] = out["desc_group_id"].map(split_of)
    assert out["split"].notna().all()
    assert out.groupby("desc_group_id")["split"].nunique().max() == 1

    # ---- 4. ghi file ------------------------------------------------------------
    col_order = ["jd_id", "job_title", "category", "categories_all", "label_conflict", "n_duplicates",
                 "location_raw", "provinces", "country", "contract_type", "salary_negotiable",
                 "salary_min_mil", "salary_max_mil", "salary_avg_mil", "salary_flag", "experience_months",
                 "education_level_min", "qualifications", "technical_skills", "soft_skills",
                 "languages_required", "benefits", "working_hours", "description", "requirements_text",
                 "split", "desc_group_id"]
    out = out[col_order]
    ls = pa.list_(pa.string())
    schema = pa.schema([
        ("jd_id", pa.string()), ("job_title", pa.string()), ("category", pa.string()),
        ("categories_all", ls), ("label_conflict", pa.bool_()), ("n_duplicates", pa.int32()),
        ("location_raw", pa.string()), ("provinces", ls), ("country", pa.string()), ("contract_type", ls),
        ("salary_negotiable", pa.bool_()), ("salary_min_mil", pa.float64()), ("salary_max_mil", pa.float64()),
        ("salary_avg_mil", pa.float64()), ("salary_flag", pa.string()), ("experience_months", pa.int32()),
        ("education_level_min", pa.string()), ("qualifications", ls), ("technical_skills", ls),
        ("soft_skills", ls), ("languages_required", ls), ("benefits", ls), ("working_hours", pa.string()),
        ("description", pa.string()), ("requirements_text", pa.string()), ("split", pa.string()),
        ("desc_group_id", pa.string()),
    ])
    table = pa.Table.from_pandas(out, schema=schema, preserve_index=False)
    pq.write_table(table, out_dir / "jobs_clean.parquet")

    sample = out.sample(n=min(args.sample_size, len(out)), random_state=args.seed).sort_index().copy()
    for c in LIST_COLS:
        sample[c] = sample[c].map(lambda v: json.dumps(list(v), ensure_ascii=False))
    sample.to_csv(out_dir / "jobs_clean_sample.csv", index=False, encoding="utf-8")

    # bảng tần suất kỹ năng theo ngành (nhãn chính), đếm số JD (sau gộp trùng)
    sk = out[["category", "technical_skills", "split"]].explode("technical_skills").dropna(subset=["technical_skills"])
    sk_all = sk.groupby(["technical_skills", "category"]).size().rename("count")
    sk_tr = sk[sk["split"] == "train"].groupby(["technical_skills", "category"]).size().rename("count_train")
    skills = pd.concat([sk_all, sk_tr], axis=1).fillna(0).astype(int).reset_index()
    skills = skills.rename(columns={"technical_skills": "skill"})
    skills = skills.sort_values(["category", "count", "skill"], ascending=[True, False, True])
    skills.to_csv(out_dir / "skills_by_category.csv", index=False, encoding="utf-8")

    # bảng ánh xạ địa danh -> tỉnh/thành 2025
    pm = []
    for new, olds in vn.PROVINCE_MERGE_2025.items():
        pm.append({"name": new, "kind": "province_2025", "province_2025": new})
        for o in olds:
            if o != new:
                pm.append({"name": o, "kind": "old_province_or_alias", "province_2025": new})
    for prov, names in vn.LOCALITY_TO_PROVINCE.items():
        for n in names:
            pm.append({"name": n, "kind": "locality", "province_2025": prov})
    pd.DataFrame(pm).to_csv(out_dir / "province_map.csv", index=False, encoding="utf-8")

    # ---- 5. thống kê ----------------------------------------------------------
    n = len(out)
    stats["output_records"] = int(n)
    stats["splits"] = {s: int(v) for s, v in out["split"].value_counts().items()}
    stats["category_records"] = {k: int(v) for k, v in out["category"].value_counts().items()}
    stats["category_by_split"] = {s: {k: int(v) for k, v in g["category"].value_counts().items()}
                                  for s, g in out.groupby("split")}
    stats["near_duplicate_groups"] = {
        "groups": int(len(groups)),
        "groups_with_multiple_records": int((groups["size"] > 1).sum()),
        "records_in_multi_record_groups": int(groups.loc[groups["size"] > 1, "size"].sum()),
        "max_group_size": int(groups["size"].max()),
        "groups_spanning_splits": 0,
        "groups_with_mixed_primary_category": int(out.groupby("desc_group_id")["category"].nunique().gt(1).sum()),
    }
    stats["salary"] = {
        "negotiable": int(out["salary_negotiable"].sum()),
        "flags": dict(sal_flags),
        "flag_meaning": {"up_to": "salary '0.0 - Y': min=null, max=Y, avg=null",
                         "min_gt_max": "salary 'X - 0.0' hoặc X>Y: khoảng không hợp lệ (giữ min, max=null nếu 0)",
                         "high_outlier": f"max > {vn.SALARY_HIGH_MIL} triệu/tháng (giữ giá trị)",
                         "low_outlier": f"min < {vn.SALARY_LOW_MIL} triệu/tháng (giữ giá trị; có thể lương giờ/ngày)"},
        "avg_differs_from_source_salary_avg_gt_1mil": int(sal_avg_diff),
        "salary_min_mil": describe_num(out["salary_min_mil"]),
        "salary_max_mil": describe_num(out["salary_max_mil"]),
        "salary_avg_mil": describe_num(out["salary_avg_mil"]),
    }
    stats["experience_months"] = {"unparsed": int(exp_unparsed),
                                  "distribution": {str(k): int(v) for k, v in out["experience_months"].value_counts().sort_index().items()}}
    stats["education_level_min"] = {
        "distribution": {lv: int((out["education_level_min"] == lv).sum()) for lv in EDU_LEVELS},
        "evidence_source": dict(edu_source),
        "note": "none = không tìm thấy đề cập -> khong_yeu_cau; preferred_only = chỉ có đề cập dạng 'ưu tiên'/'là điểm cộng' -> khong_yeu_cau",
    }
    stats["location"] = {
        "raw_unique_values": int(df["location"].nunique()),
        "rows_fully_mapped": int(loc_flags["rows_fully_mapped"]),
        "rows_fully_mapped_pct": round(100 * loc_flags["rows_fully_mapped"] / n, 2),
        "rows_with_province": int(loc_flags["rows_with_province"]),
        "rows_with_province_pct": round(100 * loc_flags["rows_with_province"] / n, 2),
        "rows_with_unmapped_token": int(loc_flags["rows_with_unmapped_token"]),
        "rows_foreign": int(loc_flags["rows_foreign"]),
        "rows_nationwide": int(loc_flags["rows_nationwide"]),
        "rows_multi_province": int(loc_flags["rows_multi_province"]),
        "rows_no_province_no_flag": int(((out["provinces"].map(len) == 0)).sum() - loc_flags["rows_foreign"] - loc_flags["rows_nationwide"]),
        "province_distribution": {k: int(v) for k, v in out["provinces"].explode().value_counts().items()},
        "unmapped_tokens": dict(unmapped_tokens.most_common()),
        "definition": "fully mapped = mọi token địa danh (trừ nhiễu như số, 'phường 13') được nhận ra là tỉnh/địa phương VN, nước ngoài hoặc toàn quốc",
    }
    stats["country"] = {k: int(v) for k, v in out["country"].value_counts().items()}
    stats["contract_type"] = {k: int(v) for k, v in out["contract_type"].explode().value_counts().items()}
    stats["languages_required"] = {k: int(v) for k, v in out["languages_required"].explode().value_counts().items()}
    tech_counts = out["technical_skills"].explode().value_counts()
    stats["skills"] = {
        "technical_raw_unique_lowercased": int(len(raw_skill_uniques)),
        "technical_normalized_unique": int(tech_counts.size),
        "soft_normalized_unique": int(out["soft_skills"].explode().nunique()),
        "technical_per_record_mean": round(float(out["technical_skills"].map(len).mean()), 2),
        "records_without_technical_skills": int((out["technical_skills"].map(len) == 0).sum()),
        "skills_by_category_rows": int(len(skills)),
        "top_technical": {k: int(v) for k, v in tech_counts.head(50).items()},
    }
    stats["pii_masked"] = dict(pii)
    stats["list_lengths_mean"] = {c: round(float(out[c].map(len).mean()), 3) for c in LIST_COLS}
    stats["outputs"] = {
        "jobs_clean.parquet": int(n), "jobs_clean_sample.csv": int(len(sample)),
        "skills_by_category.csv": int(len(skills)), "province_map.csv": int(len(pm)),
    }
    with open(out_dir / "vietjobs_stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print(f"input={len(df)} records={n} splits={stats['splits']}")
    print(f"label_conflict={stats['dedup']['label_conflict_records']} "
          f"location fully mapped={stats['location']['rows_fully_mapped_pct']}% "
          f"with province={stats['location']['rows_with_province_pct']}%")
    print(f"edu={stats['education_level_min']['distribution']}")
    print(f"pii masked={dict(pii)} -> {out_dir}")


if __name__ == "__main__":
    main()
