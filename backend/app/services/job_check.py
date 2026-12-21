"""Kiểm tra tin tuyển dụng trước khi đăng (nhà tuyển dụng) — quy tắc + thống kê trên các tin tương tự, không dùng LLM.

  - câu chữ có thể phân biệt đối xử (tdai.jd_check, căn cứ Bộ luật Lao động 2019);
  - độ đầy đủ của tin (lương, kỹ năng, mô tả...) — tin thiếu kỹ năng thì thuật toán xếp hạng thiếu một thành phần điểm;
  - so với các tin tương tự nhất (embedding, pgvector): kỹ năng hay đi cùng, mức lương, kinh nghiệm, nhóm ngành;
  - số ứng viên trong hệ thống đã có CV phù hợp (chỉ trả con số tổng, không lộ danh tính).
"""
from collections import Counter
from statistics import median
from types import SimpleNamespace

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from tdai.baseline import _skill_hit
from tdai.embed import jd_struct_text
from tdai.jd_check import check_bias

from ..config import settings
from ..models import CV, ParseStatus, Role, User
from .embedding import encoder, job_struct
from .recommend import nearest_jobs
from .scoring import score_cv_job



def _q(xs: list[float], q: float) -> float:
    return float(np.quantile(xs, q)) if xs else None


def completeness(j) -> list[dict]:
    tips = []
    if not j.skills:
        tips.append({"field": "skills", "text": "Chưa có kỹ năng yêu cầu — thuật toán xếp hạng sẽ bỏ thành phần điểm kỹ năng, "
                                                 "ứng viên cũng khó biết mình thiếu gì."})
    elif len(j.skills) < 3:
        tips.append({"field": "skills", "text": "Mới có 1–2 kỹ năng; nên ghi 3–8 kỹ năng chính để xếp hạng ứng viên rõ ràng hơn."})
    if j.salary_min is None and j.salary_max is None:
        tips.append({"field": "salary", "text": "Chưa ghi mức lương — tin có lương thường thu hút nhiều ứng viên hơn."})
    elif j.salary_min and j.salary_max and j.salary_min > j.salary_max:
        tips.append({"field": "salary", "text": "Lương “từ” đang lớn hơn lương “đến”."})
    if len((j.requirements or "").strip()) < 80:
        tips.append({"field": "requirements", "text": "Phần yêu cầu ứng viên còn ngắn; mô tả rõ hơn giúp so khớp ngữ nghĩa chính xác hơn."})
    if len((j.description or "").strip()) < 80:
        tips.append({"field": "description", "text": "Phần mô tả công việc còn ngắn."})
    if not (j.location or "").strip():
        tips.append({"field": "location", "text": "Chưa ghi địa điểm làm việc."})
    if not j.category:
        tips.append({"field": "category", "text": "Chưa chọn nhóm ngành."})
    return tips


def check_job(db: Session, j, exclude_id: int | None = None, n: int = 50) -> dict:
    """j: dữ liệu tin (JobIn). exclude_id: id tin đang sửa (không so với chính nó)."""
    text = f"{j.title}\n{j.requirements}\n{j.description}"
    vec = encoder().encode([jd_struct_text(job_struct(SimpleNamespace(
        title=j.title, skills=j.skills, requirements=j.requirements, description=j.description)))], "jd")[0]
    rows = [(job, float(sim)) for job, sim in nearest_jobs(db, vec.tolist(), n + 1, only_open=False) if job.id != exclude_id][:n]

    # kỹ năng hay đi cùng ở tin tương tự mà tin này chưa ghi
    mine = [s.lower() for s in j.skills]
    cnt = Counter(s.lower() for job, _ in rows for s in set(job.skills or []))
    skills = [{"skill": s, "share": round(c / len(rows), 3)} for s, c in cnt.most_common(40)
              if not _skill_hit(s, mine) and not any(_skill_hit(m, [s]) for m in mine)][:10]

    # lương (triệu/tháng) và kinh nghiệm của tin tương tự
    lo = [x.salary_min for x, _ in rows if x.salary_min]
    hi = [x.salary_max for x, _ in rows if x.salary_max]
    mid = [((x.salary_min or x.salary_max) + (x.salary_max or x.salary_min)) / 2 for x, _ in rows if x.salary_min or x.salary_max]
    salary = {"n": len(mid), "p25": _q(mid, .25), "median": _q(mid, .5), "p75": _q(mid, .75),
              "min_median": median(lo) if lo else None, "max_median": median(hi) if hi else None}
    mine_mid = None
    if j.salary_min or j.salary_max:
        mine_mid = ((j.salary_min or j.salary_max) + (j.salary_max or j.salary_min)) / 2
        salary["position"] = ("low" if salary["p25"] is not None and mine_mid < salary["p25"] else
                              "high" if salary["p75"] is not None and mine_mid > salary["p75"] else "typical")
    exp = [x.exp_months for x, _ in rows if x.exp_months is not None]

    # nhóm ngành: bỏ phiếu theo độ tương đồng của 30 tin gần nhất (cùng ý tưởng kNN gợi ý nhóm ngành cho CV)
    votes = Counter()
    for x, sim in rows[:30]:
        if x.category:
            votes[x.category] += sim
    tot = sum(votes.values()) or 1
    cats = [{"category": c, "share": round(v / tot, 3)} for c, v in votes.most_common(3)]

    # ứng viên trong hệ thống có CV phù hợp (chỉ đếm)
    probe = SimpleNamespace(skills=j.skills, edu_min=j.edu_min, exp_months=j.exp_months)
    dist = CV.embedding.cosine_distance(vec.tolist())
    cv_rows = db.execute(select(CV, (1 - dist).label("sim")).join(User, User.id == CV.owner_id)
                         .where(CV.embedding.is_not(None), CV.parse_status == ParseStatus.done,
                                User.role == Role.candidate, User.is_active.is_(True))
                         .order_by(dist).limit(300)).all()
    owners = {cv.owner_id for cv, sim in cv_rows if score_cv_job(cv.parsed or {}, probe, semantic=float(sim))["total"] >= settings.job_alert_min_score}

    bias = check_bias(text)
    return {
        "bias": bias, "completeness": completeness(j),
        "similar": {"n": len(rows), "examples": [{"id": x.id, "title": x.title, "company_name": x.company.name if x.company else None,
                                                  "similarity": round(s, 3)} for x, s in rows[:5]]},
        "suggested_skills": skills, "salary": salary, "experience_median": median(exp) if exp else None,
        "category_votes": cats, "category_ok": (not j.category) or any(c["category"] == j.category for c in cats),
        "matching_candidates": len(owners), "match_threshold": settings.job_alert_min_score,
        "ok": not any(b["severity"] == "high" for b in bias),
    }
