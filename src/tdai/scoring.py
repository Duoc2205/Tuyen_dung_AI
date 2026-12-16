"""Chấm điểm CV–JD có giải thích — THUẬT TOÁN trên đặc trưng đã trích xuất, không dùng LLM (đề cương 3.4).

total = trung bình có trọng số của: độ phủ kỹ năng JD, tương đồng ngữ nghĩa (cosine embedding, co giãn về [0,1]),
đạt học vấn tối thiểu, tỉ lệ kinh nghiệm. Thành phần thiếu dữ liệu bị bỏ và chuẩn hóa lại trọng số.
Trọng số và mốc co giãn được chọn bằng scripts/eval/tune_scoring.py (train/val) -> reports/scoring.json.
Dùng chung cho backend (backend/app/services/scoring.py) và thực nghiệm.
"""
from .baseline import _skill_hit
from .data import EDU_RANK, EDU_VI

# Chọn bằng scripts/eval/tune_scoring.py (dò lưới trên synthetic_vi val, nDCG@3) -> reports/scoring.json.
# Bộ đặt tay trước đây (0.4/0.3/0.15/0.15, cosine 0.70–0.92) kém cả lọc từ khóa trên CV thật (nDCG@3 0.650 vs 0.740);
# bộ hiệu chỉnh đạt 0.848 trên real_vi (không dùng để chọn tham số).
WEIGHTS = {"skills": 0.1, "semantic": 0.7, "education": 0.1, "experience": 0.1}
# mốc co giãn cosine multilingual-e5 = phân vị 5% / 95% trên các cặp CV–JD của synthetic_vi train
SEM_LO, SEM_HI = 0.836, 0.924


def semantic_part(cos: float | None, lo: float | None = None, hi: float | None = None) -> float | None:
    if cos is None:
        return None
    lo, hi = SEM_LO if lo is None else lo, SEM_HI if hi is None else hi
    return float(min(max((cos - lo) / (hi - lo), 0.0), 1.0))


def score_cv_job(parsed: dict, job, semantic: float | None = None, weights: dict | None = None) -> dict:
    """semantic: cosine embedding CV–JD (None nếu chưa có vector -> bỏ thành phần đó, chuẩn hóa lại trọng số).
    job: đối tượng có .skills, .edu_min, .exp_months (model Job của backend hoặc SimpleNamespace khi đánh giá)."""
    W = weights or WEIGHTS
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
    wsum = sum(W[k] for k in used)
    total = sum(W[k] * v for k, v in used.items()) / wsum if wsum else 0.0

    reasons = []
    if jd_skills:
        reasons.append(f"Đáp ứng {len(matched)}/{len(jd_skills)} kỹ năng yêu cầu")
    if missing:
        reasons.append("Còn thiếu: " + ", ".join(missing[:8]))
    reasons.append("Đạt yêu cầu học vấn" if edu_ok else f"Chưa đạt học vấn tối thiểu ({EDU_VI.get(job.edu_min, job.edu_min)})")
    if semantic is not None:
        reasons.append(f"Mức tương đồng nội dung CV–tin: {round(parts['semantic'] * 100)}%")
    if need:
        reasons.append(f"Kinh nghiệm {cv_exp}/{need} tháng yêu cầu")
    return {"total": round(total, 4), "parts": {k: (round(v, 4) if v is not None else None) for k, v in parts.items()},
            "weights": W, "matched_skills": matched, "missing_skills": missing,
            "cv_education": cv_edu, "cv_experience_months": cv_exp, "reasons": reasons, "method": "hybrid_v2" if semantic is not None else "structured_v1"}
