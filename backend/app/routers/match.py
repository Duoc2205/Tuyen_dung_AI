from fastapi import APIRouter, Depends, HTTPException, Query, status
import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import CV, Job, ParseStatus, Role, User
from ..schemas import JobOut
from ..security import require
from ..services import sources as src
from ..services.recommend import industry_ok, recommend_jobs
from ..services.scoring import score_application, score_cv_job
from .jobs import WORK_TYPE_RX

router = APIRouter(prefix="/api/match", tags=["match"])


class JobMatch(BaseModel):
    job: JobOut
    score: float
    breakdown: dict


@router.get("/jobs", response_model=list[JobMatch])
def jobs_for_cv(cv_id: int, category: str | None = None, subcategory: str | None = None,
                work_type: str | None = Query(None, pattern=WORK_TYPE_RX),
                origin: str | None = Query(None, pattern="^(internal|external)$"), k: int = Query(20, ge=1, le=50),
                user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Gợi ý việc làm cho CV: truy hồi bằng pgvector rồi xếp hạng lại bằng thuật toán có giải thích. Lọc được theo nhóm
    ngành -> lĩnh vực con, hình thức làm việc, nguồn tin."""
    cv = db.get(CV, cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    if cv.parse_status != ParseStatus.done or cv.embedding is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "CV chưa phân tích xong")
    return [JobMatch(job=JobOut.model_validate(j), score=b["total"], breakdown=b)
            for j, b in recommend_jobs(db, cv, k=k, category=category, subcategory=subcategory, work_type=work_type, origin=origin)]


@router.get("/job/{job_id}", response_model=JobMatch)
def cv_vs_job(job_id: int, cv_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Mức phù hợp của CV với một tin cụ thể (trang chi tiết tin) — cùng bộ chấm điểm khi ứng tuyển."""
    cv, job = db.get(CV, cv_id), db.get(Job, job_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tin tuyển dụng")
    if cv.parse_status != ParseStatus.done:
        raise HTTPException(status.HTTP_409_CONFLICT, "CV chưa phân tích xong")
    b = score_application(cv, job)
    return JobMatch(job=JobOut.model_validate(job), score=b["total"], breakdown=b)



class WhatIfIn(BaseModel):
    cv_id: int
    add_skills: list[str] = Field(min_length=1, max_length=10)
    k: int = Field(10, ge=1, le=30)


def _done_cv(db: Session, cv_id: int, user: User) -> CV:
    cv = db.get(CV, cv_id)
    if not cv or cv.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy CV")
    if cv.parse_status != ParseStatus.done or cv.embedding is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "CV chưa phân tích xong")
    return cv


def _with_skills(cv: CV, add: list[str]) -> dict:
    parsed = cv.parsed or {}
    return {**parsed, "technical_skills": [*(parsed.get("technical_skills") or []), *add]}


def _simulate(cv: CV, recs: list, add: list[str], new_vec=None) -> list[dict]:
    """Chấm lại các việc đã gợi ý với bản sao CV có thêm kỹ năng `add` (kỹ năng + vector CV tính lại).
    `new_vec`: vector đã mã hóa sẵn (skill-gains mã hóa mọi phương án trong một lần gọi mô hình)."""
    from ..services.embedding import embed_cv
    new_parsed = _with_skills(cv, add)
    if new_vec is None:
        new_vec = embed_cv(new_parsed, (cv.text_anonymized or "")[:300])
    new_vec = np.asarray(new_vec)
    out = []
    for job, before in recs:
        sem = float(np.dot(new_vec, np.asarray(job.embedding))) if job.embedding is not None else None
        after = score_cv_job(new_parsed, job, semantic=sem)
        out.append({"job": job, "before": before, "after": after, "delta": round(after["total"] - before["total"], 4)})
    return out


@router.post("/what-if")
def what_if(body: WhatIfIn, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Thử "nếu CV có thêm kỹ năng X": chấm lại bằng CÙNG thuật toán trên bản sao CV, so với điểm hiện tại ở các việc
    đang được gợi ý. Không sửa CV, không lưu gì; không dùng LLM."""
    cv = _done_cv(db, body.cv_id, user)
    have = {s.lower() for s in (cv.parsed or {}).get("technical_skills") or []}
    add = [s for s in dict.fromkeys(x.strip().lower()[:60] for x in body.add_skills) if s and s not in have]
    if not add:
        raise HTTPException(422, "Các kỹ năng này CV đã có")
    sim = _simulate(cv, recommend_jobs(db, cv, k=body.k), add)
    items = sorted(({"job": JobOut.model_validate(x["job"]).model_dump(mode="json"),
                     "before": x["before"]["total"], "after": x["after"]["total"], "delta": x["delta"],
                     "parts_before": x["before"]["parts"], "parts_after": x["after"]["parts"],
                     "newly_matched": [s for s in x["after"]["matched_skills"] if s not in x["before"]["matched_skills"]],
                     "still_missing": x["after"]["missing_skills"]} for x in sim), key=lambda x: -x["delta"])
    n = len(items) or 1
    return {"added": add, "items": items,
            "summary": {"jobs": len(items), "improved": sum(1 for x in items if x["delta"] > 0.0005),
                        "avg_before": round(sum(x["before"] for x in items) / n, 4),
                        "avg_after": round(sum(x["after"] for x in items) / n, 4)}}


@router.get("/skill-gains")
def skill_gains(cv_id: int, k: int = Query(10, ge=1, le=30), top: int = Query(8, ge=1, le=15),
                user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Xếp hạng kỹ năng nên bổ sung: với mỗi kỹ năng còn thiếu hay gặp nhất ở các việc được gợi ý, thử thêm riêng
    kỹ năng đó và đo điểm trung bình tăng bao nhiêu (cùng thuật toán chấm điểm)."""
    cv = _done_cv(db, cv_id, user)
    recs = recommend_jobs(db, cv, k=k)
    cnt: dict[str, int] = {}
    for _, b in recs:
        for s in b["missing_skills"]:
            cnt[s] = cnt.get(s, 0) + 1
    from ..services.embedding import embed_cvs
    cands = sorted(cnt.items(), key=lambda x: -x[1])[:top]
    vecs = embed_cvs([_with_skills(cv, [s]) for s, _ in cands], (cv.text_anonymized or "")[:300]) if cands else []
    out = []
    for (skill, n), vec in zip(cands, vecs):
        sim = _simulate(cv, recs, [skill], vec)
        out.append({"skill": skill, "jobs_requiring": n, "jobs": len(recs),
                    "avg_gain": round(sum(x["delta"] for x in sim) / (len(sim) or 1), 4),
                    "max_gain": round(max((x["delta"] for x in sim), default=0), 4)})
    out.sort(key=lambda x: -x["avg_gain"])
    return out


class ExternalSearch(BaseModel):
    queries: list[str]
    found: int
    other_industry: int  # tin tìm được nhưng khác nhóm ngành của CV (không hiện)
    new: int
    failed: list[str]
    remaining: int
    jobs: list[JobMatch]


@router.get("/external/{cv_id}")
def external_preview(cv_id: int, user: User = Depends(require(Role.candidate)), db: Session = Depends(get_db)):
    """Trước khi tìm thêm việc trên trang khác cho CV: đúng những từ khóa sẽ gửi đi, các nguồn, số lượt còn lại hôm nay."""
    cv = _done_cv(db, cv_id, user)
    return {"queries": src.cv_queries(cv.parsed, cv.category_suggestions),
            "sources": [src.SOURCES[s]["name"] for s in src.CV_SOURCES],
            "remaining": src.cv_left(user.id), "daily": settings.external_cv_search_daily}


@router.post("/external/{cv_id}", response_model=ExternalSearch)
def external_search(cv_id: int, k: int = Query(20, ge=1, le=50), user: User = Depends(require(Role.candidate)),
                    db: Session = Depends(get_db)):
    """Ứng viên bấm tìm thêm việc cho CV này trên các trang việc làm khác (API công khai): chỉ gửi tối đa 3 từ khóa — nhóm
    ngành gợi ý + tên kỹ năng có trong từ điển (cv_queries). Kết quả chỉ giữ tin cùng nhóm ngành với CV (CV_SEARCH_GATE, như
    gợi ý thường), xếp bằng score_cv_job như mọi tin khác. Tin lấy về được lưu chung với tin đồng bộ (ứng tuyển trên trang gốc)."""
    cv = _done_cv(db, cv_id, user)
    queries = src.cv_queries(cv.parsed, cv.category_suggestions)
    if not queries:
        raise HTTPException(422, "CV chưa có kỹ năng nào để tìm — hãy bổ sung mục Kỹ năng trong CV")
    if not src.cv_take(user.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Hôm nay bạn đã dùng hết {settings.external_cv_search_daily} lượt tìm thêm việc — thử lại vào ngày mai")
    parsed, vec, cats = cv.parsed or {}, np.asarray(cv.embedding), cv.category_suggestions
    db.close()  # không giữ kết nối CSDL trong lúc gọi các trang việc làm (vài giây)
    r = src.search_for_cv(queries)
    if not r["ok"]:
        src.cv_take(user.id, give_back=True)  # mọi nguồn đều lỗi: không tính lượt
    found = db.scalars(select(Job).where(Job.source_id.in_(r["source_ids"]), Job.is_open.is_(True))).all() if r["source_ids"] else []
    jobs = [j for j in found if industry_ok(j, cats)] if src.CV_SEARCH_GATE else found
    scored = sorted(((j, score_cv_job(parsed, j, semantic=float(vec @ np.asarray(j.embedding)) if j.embedding is not None else None))
                     for j in jobs), key=lambda x: -x[1]["total"])
    return ExternalSearch(queries=queries, found=len(jobs), other_industry=len(found) - len(jobs), new=r["new"], failed=r["failed"], remaining=src.cv_left(user.id),
                          jobs=[JobMatch(job=JobOut.model_validate(j), score=b["total"], breakdown=b) for j, b in scored[:k]])
