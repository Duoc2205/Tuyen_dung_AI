"""Chấm điểm CV–JD có giải thích (thuật toán, không dùng LLM).

Bản hiện tại dùng đặc trưng cấu trúc: độ phủ kỹ năng, học vấn, kinh nghiệm.
Bước sau ghép thêm tương đồng ngữ nghĩa (BM25 + Sentence Transformers) theo tdai.matcher.
"""
from tdai.data import EDU_RANK
from tdai.baseline import _skill_hit

WEIGHTS = {"skills": 0.4, "semantic": 0.3, "education": 0.15, "experience": 0.15}
# cosine của multilingual-e5 tập trung trong ~[0.70, 0.92] -> co giãn về [0, 1] (hiệu chỉnh từ reports/matching.json)
SEM_LO, SEM_HI = 0.70, 0.92


def semantic_part(cos: float | None) -> float | None:
    if cos is None:
        return None
    return float(min(max((cos - SEM_LO) / (SEM_HI - SEM_LO), 0.0), 1.0))


def score_cv_job(parsed: dict, job, semantic: float | None = None) -> dict:
    """semantic: cosine embedding CV–JD (None nếu chưa có vector -> bỏ thành phần đó, chuẩn hóa lại trọng số)."""
    cv_skills = [s.lower() for s in parsed.get("technical_skills") or []]
    jd_skills = [s.lower() for s in job.skills or []]
    matched = [s for s in jd_skills if _skill_hit(s, cv_skills)]
    missing = [s for s in jd_skills if s not in matched]
    skill_cov = len(matched) / len(jd_skills) if jd_skills else None

    cv_edu = parsed.get("education_level")
    edu_ok = EDU_RANK.get(cv_edu or "khong_yeu_cau", 0) >= EDU_RANK.get(job.edu_min or "khong_yeu_cau", 0)
    cv_exp = int(parsed.get("total_experience_months") or 0)
    need = int(job.exp_months or 0)
    exp_ratio = 1.0 if need == 0 else min(cv_exp / need, 1.0)

    parts = {"skills": skill_cov, "semantic": semantic_part(semantic),
             "education": 1.0 if edu_ok else 0.0, "experience": exp_ratio}
    used = {k: v for k, v in parts.items() if v is not None}  # JD không ghi kỹ năng -> bỏ thành phần đó
    wsum = sum(WEIGHTS[k] for k in used)
    total = sum(WEIGHTS[k] * v for k, v in used.items()) / wsum if wsum else 0.0

    reasons = []
    if jd_skills:
        reasons.append(f"Đáp ứng {len(matched)}/{len(jd_skills)} kỹ năng yêu cầu")
    if missing:
        reasons.append("Còn thiếu: " + ", ".join(missing[:8]))
    reasons.append("Đạt yêu cầu học vấn" if edu_ok else f"Chưa đạt học vấn tối thiểu ({job.edu_min})")
    if semantic is not None:
        reasons.append(f"Mức tương đồng nội dung CV–tin: {round(parts['semantic'] * 100)}%")
    if need:
        reasons.append(f"Kinh nghiệm {cv_exp}/{need} tháng yêu cầu")
    return {"total": round(total, 4), "parts": {k: (round(v, 4) if v is not None else None) for k, v in parts.items()},
            "weights": WEIGHTS, "matched_skills": matched, "missing_skills": missing,
            "cv_education": cv_edu, "cv_experience_months": cv_exp, "reasons": reasons, "method": "hybrid_v1" if semantic is not None else "structured_v1"}
