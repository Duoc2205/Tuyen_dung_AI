"""Báo cáo quy trình tuyển dụng: phễu chuyển đổi, thời gian giữa các bước, phỏng vấn, thư mời, lý do từ chối và
đối chiếu điểm thuật toán với lựa chọn của nhà tuyển dụng.

Chỉ thống kê lại các thao tác người dùng đã ghi trên hệ thống (bảng application_events, interviews) — số liệu để NTD
tự xem xét quy trình, không đưa ngược vào chấm điểm và không tự quyết định hồ sơ nào."""
from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Application, ApplicationEvent, AppStatus

STAGES = ["submitted", "reviewing", "interview", "offered", "hired"]
IDX = {s: i for i, s in enumerate(STAGES)}
TOP_K = 3  # "nằm trong top 3 của tin" khi đối chiếu xếp hạng thuật toán


def _furthest(app: Application, events: list[ApplicationEvent]) -> int:
    """Bước xa nhất hồ sơ đã tới (kể cả khi sau đó bị từ chối) — dựng lại từ nhật ký."""
    reached = {0}
    if app.status != AppStatus.rejected:
        reached.add(IDX[app.status.value])
    if any(iv.status != "cancelled" for iv in app.interviews):
        reached.add(IDX["interview"])
    if app.offered_at:
        reached.add(IDX["offered"])
    for e in events:
        d = e.data or {}
        if e.type in ("status", "reopened"):
            reached.add(IDX.get(d.get("to"), 0))
        elif e.type == "rejected":
            reached.add(IDX.get(d.get("from"), 0))
        elif e.type == "hired" or (e.type == "offer_answered" and d.get("accepted")):
            reached.add(IDX["hired"])
    return max(reached)


def _first(events: list[ApplicationEvent], types: set[str], actor: str | None = None):
    for e in events:  # đã sắp theo thời gian
        if e.type in types and (actor is None or e.actor == actor):
            return e.created_at
    return None


def _days(app: Application, at) -> float | None:
    return None if at is None else max((at - app.created_at).total_seconds(), 0) / 86400


def _med(xs: list[float]) -> dict:
    return {"median_days": round(median(xs), 1) if xs else None, "n": len(xs)}


def _rate(a: int, b: int) -> float | None:
    return round(a / b, 4) if b else None


def build(db: Session, apps: list[Application], per_job: bool = True) -> dict:
    """Tính toàn bộ số liệu báo cáo cho danh sách hồ sơ (của một công ty, một tin, hoặc toàn hệ thống)."""
    ev: dict[int, list[ApplicationEvent]] = defaultdict(list)
    if apps:
        for e in db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id.in_([a.id for a in apps]))
                            .order_by(ApplicationEvent.created_at, ApplicationEvent.id)):
            ev[e.application_id].append(e)
    far = {a.id: _furthest(a, ev[a.id]) for a in apps}

    # phễu: số hồ sơ đã tới từng bước trở lên
    funnel = [{"stage": s, "count": sum(f >= i for f in far.values())} for i, s in enumerate(STAGES)]
    for i, row in enumerate(funnel):
        row["rate"] = _rate(row["count"], funnel[0]["count"])                      # so với tổng hồ sơ
        row["step_rate"] = _rate(row["count"], funnel[i - 1]["count"]) if i else None  # so với bước trước

    # thời gian từ lúc nộp tới các mốc (ngày, trung vị)
    acts = {"status", "rejected", "interview_scheduled", "offer_sent", "hired"}
    t = {k: [] for k in ("first_response", "to_interview", "to_offer", "to_hire")}
    hire = {}
    for a in apps:
        e = ev[a.id]
        if a.status == AppStatus.hired:
            hire[a.id] = _days(a, _first(e, {"hired"}) or next(
                (x.created_at for x in e if x.type == "offer_answered" and (x.data or {}).get("accepted")), None))
        for key, at in (("first_response", _first(e, acts, "recruiter")),
                        ("to_interview", _first(e, {"interview_scheduled"})),
                        ("to_offer", _first(e, {"offer_sent"}) or a.offered_at)):
            if (d := _days(a, at)) is not None:
                t[key].append(d)
    t["to_hire"] = [d for d in hire.values() if d is not None]
    timing = {k: _med(v) for k, v in t.items()}

    # phỏng vấn (mọi vòng, kể cả đã hủy để thấy tỷ lệ hủy)
    ivs = [iv for a in apps for iv in a.interviews]
    st = Counter(iv.status for iv in ivs)
    res = Counter(iv.result for iv in ivs if iv.result)
    recs = Counter((iv.scorecard or {}).get("recommendation") for iv in ivs if iv.scorecard)
    avgs = [iv.scorecard["avg"] for iv in ivs if iv.scorecard and iv.scorecard.get("avg") is not None]
    answered = [iv for iv in ivs if iv.status != "cancelled" and iv.candidate_response]
    interviews = {
        "total": len(ivs), "by_status": {k: st.get(k, 0) for k in ("scheduled", "done", "no_show", "cancelled")},
        "candidates": sum(any(iv.status != "cancelled" for iv in a.interviews) for a in apps),
        "multi_round": sum(sum(iv.status != "cancelled" for iv in a.interviews) >= 2 for a in apps),
        "pass": res.get("pass", 0), "fail": res.get("fail", 0),
        "pass_rate": _rate(res.get("pass", 0), res.get("pass", 0) + res.get("fail", 0)),
        "no_show_rate": _rate(st.get("no_show", 0), st.get("done", 0) + st.get("no_show", 0)),
        "answered": len(answered), "confirmed": sum(iv.candidate_response == "confirmed" for iv in answered),
        "confirm_rate": _rate(sum(iv.candidate_response == "confirmed" for iv in answered), len(answered)),
        "scorecards": len(avgs), "avg_rating": round(sum(avgs) / len(avgs), 2) if avgs else None,
        "recommendations": {k: recs.get(k, 0) for k in ("strong_yes", "yes", "maybe", "no")},
    }

    # thư mời nhận việc
    sent = [a for a in apps if a.offered_at]
    acc = sum(a.offer_response == "accepted" for a in sent)
    dec = sum(a.offer_response == "declined" for a in sent)
    pending = [a for a in sent if a.status == AppStatus.offered and a.offer_response is None]
    sal = [a.offer_salary for a in sent if a.offer_salary]
    offers = {"sent": len(sent), "accepted": acc, "declined": dec, "pending": len(pending),
              "expired": sum(a.offer_expired_at is not None for a in pending),
              "acceptance_rate": _rate(acc, acc + dec), "median_salary": round(median(sal), 1) if sal else None}

    # hồ sơ kết thúc: lý do (nội bộ) và dừng ở bước nào
    rej = [a for a in apps if a.status == AppStatus.rejected]
    reasons = Counter("declined_offer" if a.offer_response == "declined" else (a.reject_reason or "other") for a in rej)
    at_stage = Counter(STAGES[far[a.id]] for a in rej)
    rejections = {"total": len(rej), "reasons": [{"reason": k, "count": n} for k, n in reasons.most_common()],
                  "by_stage": {s: at_stage.get(s, 0) for s in STAGES[:4]}}

    # điểm thuật toán so với lựa chọn của NTD (chỉ mô tả, không phản hồi vào mô hình)
    groups = {"advanced": [], "screened_out": [], "pending": []}
    for a in apps:
        if a.score is None:
            continue
        g = "advanced" if far[a.id] >= IDX["interview"] else "screened_out" if a.status == AppStatus.rejected else "pending"
        groups[g].append(a.score)
    by_job: dict[int, list[Application]] = defaultdict(list)
    for a in apps:
        by_job[a.job_id].append(a)
    rank = {}
    for lst in by_job.values():
        for i, a in enumerate(sorted(lst, key=lambda x: (x.score is None, -(x.score or 0), x.created_at)), 1):
            rank[a.id] = i
    adv = [a for a in apps if far[a.id] >= IDX["interview"] and a.score is not None]
    algorithm = {
        "groups": {k: {"n": len(v), "avg_score": round(sum(v) / len(v), 4) if v else None} for k, v in groups.items()},
        "top_k": TOP_K, "advanced_in_top_k": sum(rank[a.id] <= TOP_K for a in adv), "advanced": len(adv),
        "advanced_in_top_k_rate": _rate(sum(rank[a.id] <= TOP_K for a in adv), len(adv)),
    }

    out = {"applications": len(apps), "funnel": funnel, "timing": timing, "interviews": interviews, "offers": offers,
           "rejections": rejections, "algorithm": algorithm}
    if per_job:
        rows = []
        for jid, lst in by_job.items():
            h = [hire[a.id] for a in lst if hire.get(a.id) is not None]
            rows.append({"job_id": jid, "title": lst[0].job.title, "is_open": lst[0].job.is_open, "applicants": len(lst),
                         **{s: sum(far[a.id] >= IDX[s] for a in lst) for s in ("interview", "offered", "hired")},
                         "rejected": sum(a.status == AppStatus.rejected for a in lst),
                         "time_to_hire": round(median(h), 1) if h else None})
        out["per_job"] = sorted(rows, key=lambda r: (-r["applicants"], r["title"]))
    return out


def sourcing(invites: list) -> dict:
    """Tìm ứng viên chủ động: lời mời đã gửi, số ứng viên nộp hồ sơ từ lời mời, thời gian trung vị tới khi nộp (ngày)."""
    st = Counter(i.status for i in invites)
    lag = [(i.responded_at - i.created_at).total_seconds() / 86400 for i in invites
           if i.status == "applied" and i.responded_at and i.created_at]
    scores = [i.score for i in invites if i.score is not None]
    return {"sent": len(invites), "applied": st["applied"], "declined": st["declined"], "pending": st["sent"],
            "apply_rate": _rate(st["applied"], len(invites)), "to_apply": _med(lag),
            "avg_score": round(sum(scores) / len(scores), 4) if scores else None}
