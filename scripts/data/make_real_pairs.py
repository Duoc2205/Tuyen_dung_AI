"""Tạo cặp ứng viên CV thật × JD VietJobs (split test) để gán nhãn -> tập đánh giá matching tiếng Việt thật.

  python scripts/data/make_real_pairs.py          # ghi data/processed/real_cv/pairs_to_label.csv
Mỗi CV: 8 JD IT giống nhất (TF-IDF) + 4 JD IT ngẫu nhiên + 3 JD ngành khác ngẫu nhiên = 15 cặp.
Nhãn được điền vào data/processed/real_cv/pair_labels.csv (pair_id,label,note), rồi build_real_cv.py ghép thành pairs/real_vi.csv.
"""
import json
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SEED = 42
IT = "công_nghệ_thông_tin_kỹ_thuật_số"


def cv_doc(r):
    return " ".join([r["title"]] * 3 + r["technical_skills"] * 2 + [e["title"] for e in r["experience"]])


def jd_doc(j):
    return " ".join([j.job_title] * 3 + list(j.technical_skills) * 2 + [j.requirements_text])


def main():
    rng = np.random.default_rng(SEED)
    cvs = [json.loads(l) for l in open("data/processed/cv/real_vi.jsonl", encoding="utf-8")]
    jobs = pd.read_parquet("data/processed/vietjobs/jobs_clean.parquet")
    jobs = jobs[jobs.split == "test"].reset_index(drop=True)
    it = jobs[jobs.category == IT].reset_index(drop=True)
    other = jobs[jobs.category != IT].reset_index(drop=True)
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True).fit([jd_doc(j) for j in jobs.itertuples()])
    S = cosine_similarity(vec.transform([cv_doc(c) for c in cvs]), vec.transform([jd_doc(j) for j in it.itertuples()]))
    rows = []
    for i, c in enumerate(cvs):
        top = list(np.argsort(-S[i])[:8])
        rest = [k for k in range(len(it)) if k not in top]
        rnd = list(rng.choice(rest, 4, replace=False))
        for k, kind in [(k, "it_top") for k in top] + [(k, "it_random") for k in rnd]:
            j = it.iloc[k]
            rows.append((c["cv_id"], j, kind))
        for k in rng.choice(len(other), 3, replace=False):
            rows.append((c["cv_id"], other.iloc[k], "other_cat"))
    out = pd.DataFrame([{"pair_id": f"{cid}__{j.jd_id}", "cv_id": cid, "jd_id": j.jd_id, "candidate": kind,
                         "jd_title": j.job_title, "jd_category": j.category, "jd_edu_min": j.education_level_min,
                         "jd_exp_months": j.experience_months, "jd_skills": ", ".join(j.technical_skills),
                         "jd_requirements": " ".join(str(j.requirements_text).split())[:400]} for cid, j, kind in rows])
    out.to_csv("data/processed/real_cv/pairs_to_label.csv", index=False, encoding="utf-8-sig")
    print(len(out), "cặp")


if __name__ == "__main__":
    main()
