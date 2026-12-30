"""Nguồn việc làm ngoài (Freelancer.com, Jobicy, Remotive, Himalayas — API công khai) -> reports/sources.json.

  python -X utf8 scripts/eval/eval_sources.py --fetch   # lấy ảnh chụp mới -> data/external/ (không commit), rồi chấm
  python -X utf8 scripts/eval/eval_sources.py --fetch-cv   # lấy ảnh chụp mới cho mục 6 (tìm theo từng CV)
  python -X utf8 scripts/eval/eval_sources.py           # chấm lại trên ảnh chụp đã lưu

Đo (kết quả phụ thuộc ngày lấy ảnh chụp, ghi trong report):
 1. Thu thập: số tin thô / giữ lại sau chuẩn hóa của từng nguồn, số lần gọi, thời gian; phân bố hình thức làm việc,
    tỷ lệ có thù lao, hạn nộp, danh mục gốc ánh xạ được sang 16 nhóm ngành; số kỹ năng trung bình mỗi tin.
 2. Gán nhóm ngành cho tin ngoài bằng kNN (cấu hình của hệ thống tdai.industry.TUNED, láng giềng = JD VietJobs train)
    so với nhãn N8 (danh mục gốc của nguồn ánh xạ tay sang 16 nhóm — services.sources.CATEGORY_MAP): Top-1/Top-3 + KTC 95%.
    Đây là độ tin cậy của nhánh dự phòng: tin có danh mục mơ hồ hoặc không ánh xạ được thì hệ thống dùng kNN.
 3. Lĩnh vực con (tdai.taxonomy): tỷ lệ tin VietJobs và tin ngoài xếp được vào một lĩnh vực con cụ thể (khác "Khác").
 4. Hướng 2 — tìm thêm theo từ khóa tổng hợp từ CV: tập ứng viên mô phỏng = CV test synthetic_vi + livecareer (kỹ năng
    và nhóm ngành vàng); từ khóa chọn đúng quy tắc của hệ thống (sources.pick_queries: đếm theo người, >= N người).
    So sánh kho "chỉ lượt chung" với "lượt chung + từ khóa" trên cùng CV (tách nhóm CV có nhóm ngành được tìm riêng): P@5 nhóm ngành (tin top-5 theo điểm thuật
    toán score_cv_job có nhãn N8 trùng nhóm ngành CV; tin không có nhãn N8 tính là không liên quan — ước lượng thận
    trọng), Hit@5, điểm phù hợp cao nhất; so sánh cặp: bootstrap + Wilcoxon.
 5. Lọc cùng nhóm ngành (recommend.industry_ok): tin ngoài chỉ gợi ý khi nhóm ngành của tin thuộc top-3 nhóm ngành kNN
    của CV. Hai cách lấy nhóm ngành của tin: (a) thận trọng — kNN trên nội dung tin, không dùng N8 (N8 là nhãn để chấm);
    (b) như hệ thống triển khai — N8 nếu có, không thì kNN; (b) dùng chung nhãn với tiêu chí chấm nên là cận trên.
 6. Ứng viên tự bấm tìm cho một CV (sources.search_for_cv): mẫu cố định CV_SAMPLE CV mỗi tập (seed 42) ở val và test; nhóm
    ngành gợi ý của CV = kNN top-3. Hai cách chọn từ khóa (từ kỹ năng được phép gửi, sources.cv_skill_terms): "skills" = tối
    đa 3 kỹ năng, thiếu thì bù từ khóa nhóm ngành top-1; "category" = từ khóa nhóm ngành top-1 + 2 kỹ năng đầu. Hai cách
    hiển thị kết quả: không lọc / lọc cùng nhóm ngành (a) như mục 5. Mỗi từ khóa gọi một lần ở mỗi nguồn tìm được theo từ
    khóa (ảnh chụp riêng, cộng dồn: từ khóa đã có thì không gọi lại). Chọn cách (P@5 cao nhất, hòa thì giữ cách đơn giản
    hơn) trên CV val, báo cáo trên CV test, so sánh cặp với tin ngoài có sẵn trong gợi ý trước khi bấm (kho lượt chung + từ
    khóa tổng hợp, lọc (a)) và với gợi ý sau khi bấm (tin tìm được vào kho chung, cùng bộ lọc). P@5 / Hit@5 theo N8 (tin
    không có N8 tính là không liên quan). Thời gian một lượt tìm mô phỏng từ thời gian từng lần gọi (các nguồn song song,
    nghỉ 1 giây giữa hai từ khóa; chưa gồm lưu + mã hóa tin mới).
Chỉ lưu số liệu tổng hợp vào reports/ (không chép nội dung tin của nguồn vào repo).
"""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "backend")]

from tdai.data import cv_text, load_cvs, load_jds  # noqa: E402
from tdai.embed import Encoder, cv_struct_text, jd_struct_text  # noqa: E402
from tdai.industry import TUNED, IndustryKNN, align  # noqa: E402
from tdai.metrics import mean_ci, paired_compare  # noqa: E402
from tdai.scoring import score_cv_job  # noqa: E402
from tdai.taxonomy import OTHER, subcategory  # noqa: E402

from app.config import settings  # noqa: E402
from app.services import sources as S  # noqa: E402
from app.services.recommend import industry_ok  # noqa: E402
from app.services.embedding import job_struct  # noqa: E402

SNAP = ROOT / "data" / "external"
OUT = ROOT / "reports" / "sources.json"
CV_SETS = ("synthetic_vi", "livecareer")
K = 5
CV_SAMPLE = 60  # CV mỗi tập cho mục 6 — giới hạn số lần gọi nguồn (mỗi từ khóa khác nhau = 1 lần gọi / nguồn)


def population(split: str = "test") -> dict[str, pd.DataFrame]:
    out = {}
    for src in CV_SETS:
        cv = load_cvs(src)
        out[src] = cv[(cv.split == split) & cv.category_vj.notna()].reset_index(drop=True)
    return out


def queries_of(pop) -> list[str]:
    people = [({s.strip().lower() for s in r.technical_skills}, {r.category_vj}) for df in pop.values() for r in df.itertuples()]
    return S.pick_queries(people, settings.external_skill_queries, settings.external_min_candidates)


def fetch(queries: list[str]) -> None:
    """Lượt chung + từ khóa hướng 2 cho mọi nguồn có tìm kiếm; Freelancer thêm từ khóa theo nhóm ngành để có đủ tin có nhãn
    N8 ở nhiều ngành. Remotive: một lần gọi (giới hạn của nguồn). Nghỉ 1 giây giữa các lần gọi (S.collect)."""
    extra = [q for q in dict.fromkeys(S.CATEGORY_QUERY.values()) if q not in queries]
    plan = {"freelancer": queries + extra, "jobicy": queries, "remotive": [], "himalayas": queries}
    now = datetime.now(timezone.utc)
    rows, meta = [], {"fetched_at": now.isoformat(timespec="seconds"), "queries": queries, "sources": {}}
    # nguồn có khoảng cách tối thiểu giữa hai lượt (Remotive 6 giờ, Himalayas 2 giờ): ảnh chụp trước còn mới thì dùng lại, không gọi
    old_meta, old_rows = ({}, [])
    if (SNAP / "snapshot_meta.json").exists():
        old_meta, old_rows = load_snapshot()
    for src in list(plan):
        prev = (old_meta.get("sources") or {}).get(src) or {}
        at = datetime.fromisoformat(prev.get("fetched_at") or old_meta.get("fetched_at") or "2000-01-01T00:00:00+00:00")
        same_q = not S.SOURCES[src]["queries"] or old_meta.get("queries") == queries
        if S.SOURCES[src]["min_gap_h"] and same_q and not prev.get("error") and now - at < timedelta(hours=S.SOURCES[src]["min_gap_h"]):
            del plan[src]
            rows += [r for r in old_rows if r["source"] == src]
            meta["sources"][src] = {**prev, "fetched_at": at.isoformat(timespec="seconds"), "reused": True}
            print(src, "dùng lại ảnh chụp lúc", at)
    n_calls = [0]
    hooks = {"request": [lambda req: n_calls.__setitem__(0, n_calls[0] + 1)]}  # đếm đúng số lần gọi (Himalayas: 3 trang lượt chung)
    with httpx.Client(headers={"User-Agent": S.UA}, timeout=S.TIMEOUT, follow_redirects=True, event_hooks=hooks) as c:
        for src, qs in plan.items():
            n_calls[0] = 0
            page, norm = S.FETCHERS[src]
            t0, err = time.perf_counter(), None
            try:
                raw = S.collect(page, c, qs)
            except Exception as e:  # ghi lỗi, các nguồn khác vẫn chạy
                raw, err = [], f"{type(e).__name__}: {e}"[:300]
            kept = [(q, norm(x)) for q, x in raw]
            rows += [{"q": q, **it} for q, it in kept if it]
            meta["sources"][src] = {"fetched_at": meta["fetched_at"], "calls": n_calls[0], "raw": len(raw), "raw_unique": len({x.get("id") or x.get("guid") for _, x in raw}),
                                    "kept_unique": len({it["source_id"] for _, it in kept if it}),
                                    "seconds": round(time.perf_counter() - t0, 1), "error": err}
            print(src, meta["sources"][src])
    SNAP.mkdir(parents=True, exist_ok=True)
    with open(SNAP / "snapshot.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    (SNAP / "snapshot_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def load_snapshot() -> tuple[dict, list[dict]]:
    meta = json.loads((SNAP / "snapshot_meta.json").read_text(encoding="utf-8"))
    with open(SNAP / "snapshot.jsonl", encoding="utf-8") as f:
        return meta, [json.loads(line) for line in f]


def load_jobs() -> tuple[dict, list[dict]]:
    meta, rows = load_snapshot()
    return meta, prep(rows)


def prep(rows: list[dict]) -> list[dict]:
    """Gộp theo source_id (q -> tập từ khóa đã tìm ra tin), bổ sung như services.sources.upsert / classify_new."""
    jobs: dict[str, dict] = {}
    for r in rows:
        j = jobs.setdefault(r["source_id"], {**r, "qs": set()})
        j["qs"].add(r["q"])
    jl = list(jobs.values())
    for j in jl:  # như services.sources.upsert / classify_new
        j["description"] = j["description"] or ""
        j["skills"] = j["skills"] or S._skills_from_text(j["title"], j["description"])
        j["exp_months"] = S._exp_months(j["description"])
        j["n8"] = S.CATEGORY_MAP.get((j["source_category"] or "").lower())
    return jl


def job_text(j) -> str:
    return jd_struct_text(job_struct(SimpleNamespace(title=j["title"], requirements="", description=j["description"], skills=j["skills"])))


def encode_jobs(enc, jl) -> np.ndarray:
    return enc.encode([job_text(j) for j in jl], "jd")


def share(xs) -> float:
    xs = list(xs)
    return round(float(np.mean(xs)), 4) if xs else None


def collection(meta, jl) -> dict:
    out = {}
    for src in S.SOURCES:
        js = [j for j in jl if j["source"] == src]
        out[src] = {**meta["sources"].get(src, {}), "jobs": len(js),
                    "work_type": dict(Counter(j["work_type"] for j in js).most_common()),
                    "has_pay": share(bool(j["pay_text"]) for j in js), "has_deadline": share(bool(j["deadline"]) for j in js),
                    "n8_mapped": share(bool(j["n8"]) for j in js),
                    "mean_skills": round(float(np.mean([len(j["skills"]) for j in js])), 2) if js else None,
                    "top_source_categories": [[c, n, S.CATEGORY_MAP.get(c.lower())] for c, n in
                                              Counter(j["source_category"] for j in js if j["source_category"]).most_common(12)]}
    out["all"] = {"jobs": len(jl), "work_type": dict(Counter(j["work_type"] for j in jl).most_common()),
                  "n8_mapped": share(bool(j["n8"]) for j in jl)}
    return out


def fit_knn(enc) -> IndustryKNN:
    """kNN nhóm ngành của hệ thống (TUNED), láng giềng = JD VietJobs train — dùng cho cả tin ngoài và CV."""
    jds = load_jds()
    tj = jds[(jds.split == "train") & jds.category.notna() & jds.jd_id.str.startswith("vj_")]
    J = enc._cached("jd", tj.jd_id.tolist(), lambda i: jd_struct_text(jds.loc[i]))
    return IndustryKNN(**TUNED).fit(np.stack([J[i] for i in tj.jd_id]), tj.category.to_numpy())


def top3(knn, X) -> list[list[str]]:
    return [[x["category"] for x in p["top"]] for p in knn.predict(X, top=3)]


def knn_eval(knn, jl, X) -> tuple[dict, list[list[str]], list[str]]:
    pred = top3(knn, X)
    final = [j["n8"] or p[0] for j, p in zip(jl, pred)]  # đúng quy tắc của classify_new
    lab = [(j, p) for j, p in zip(jl, pred) if j["n8"]]
    res = {"n_labeled": len(lab), "n_unlabeled": len(jl) - len(lab), "config": TUNED,
           "top1": mean_ci([p[0] == j["n8"] for j, p in lab]), "top3": mean_ci([j["n8"] in p for j, p in lab]),
           "by_source": {}, "by_label": {},
           "top_confusions": [[a, b, n] for (a, b), n in Counter((j["n8"], p[0]) for j, p in lab if p[0] != j["n8"]).most_common(6)]}
    for src in S.SOURCES:
        s = [(j, p) for j, p in lab if j["source"] == src]
        if s:
            res["by_source"][src] = {"n": len(s), "top1": share(p[0] == j["n8"] for j, p in s), "top3": share(j["n8"] in p for j, p in s)}
    for c, n in Counter(j["n8"] for j, _ in lab).most_common():
        s = [(j, p) for j, p in lab if j["n8"] == c]
        res["by_label"][c] = {"n": n, "top1": share(p[0] == c for j, p in s)}
    return res, pred, final


def sub_coverage(jl, final) -> dict:
    jds = load_jds()
    vj = jds[jds.jd_id.str.startswith("vj_") & jds.category.notna()]
    vs = [subcategory(c, t, list(s)) != OTHER for c, t, s in zip(vj.category, vj.title, vj.skills)]
    by_cat = {c: share(x for x, cc in zip(vs, vj.category) if cc == c) for c in sorted(set(vj.category))}
    ext = [subcategory(c, j["title"], j["skills"]) != OTHER for j, c in zip(jl, final)]
    return {"vietjobs": {"n": len(vs), "covered": share(vs), "min_category": min(by_cat.items(), key=lambda x: x[1]),
                         "by_category": by_cat},
            "external": {"n": len(ext), "covered": share(ext)}}


POOLS = ("general", "general_queries", "gate_text", "gate")  # chung | + từ khóa | + từ khóa, lọc (a) | + từ khóa, lọc (b)


def cv_embed(enc, src, df) -> np.ndarray:
    rec = df.set_index("cv_id")
    E = enc._cached(f"cv_{src}", df.cv_id.tolist(), lambda i: cv_struct_text(rec.loc[i].to_dict()))
    return np.stack([E[i] for i in df.cv_id])


def cv_top3(knn, Q, df) -> list[list[str]]:
    """Nhóm ngành gợi ý của CV như recommend.suggest_categories: CV tiếng Anh được dời tâm trước khi tìm láng giềng."""
    return top3(knn, np.stack([align(q, cv_text(r)) for q, r in zip(Q, df.to_dict("records"))]))


def parsed_of(r) -> dict:
    return {"technical_skills": list(r.technical_skills), "education_level": r.education_level,
            "total_experience_months": r.total_experience_months}


def direction2(enc, knn, jl, X, queries, pred, final) -> tuple[dict, pd.DataFrame]:
    pop = population()
    qset = set(queries)
    general = np.array([None in j["qs"] for j in jl])
    full = np.array([None in j["qs"] or bool(j["qs"] & qset) for j in jl])
    idx = np.flatnonzero(full)
    jobs = [SimpleNamespace(skills=jl[i]["skills"], edu_min="khong_yeu_cau", exp_months=jl[i]["exp_months"]) for i in idx]
    n8 = [jl[i]["n8"] for i in idx]
    gen = general[idx]
    cat_text = [SimpleNamespace(source=jl[i]["source"], category=pred[i][0]) for i in idx]
    cat_final = [SimpleNamespace(source=jl[i]["source"], category=final[i]) for i in idx]
    targeted = {c for c, q in S.CATEGORY_QUERY.items() if q in qset}  # nhóm ngành có từ khóa riêng trong lượt tìm thêm
    rows = []
    for src, df in pop.items():
        Q = cv_embed(enc, src, df)
        C = Q @ X[idx].T
        for r, cos, c3 in zip(df.itertuples(), C, cv_top3(knn, Q, df)):
            parsed = parsed_of(r)
            tot = np.array([score_cv_job(parsed, j, float(c))["total"] for j, c in zip(jobs, cos)])
            order = np.argsort(-tot, kind="stable")
            cats = [{"category": c} for c in c3]
            ok_text = np.array([industry_ok(j, cats) for j in cat_text])
            ok_final = np.array([industry_ok(j, cats) for j in cat_final])
            for pool, keep in (("general", order[gen[order]]), ("general_queries", order),
                               ("gate_text", order[ok_text[order]]), ("gate", order[ok_final[order]])):
                top = keep[:K]
                rel = [n8[t] == r.category_vj for t in top]
                rows.append({"set": src, "cv_id": r.cv_id, "pool": pool, "targeted": r.category_vj in targeted,
                             "p_at_k": float(np.mean(rel)) if len(top) else 0.0, "hit_at_k": float(any(rel)),
                             "best": float(tot[keep[0]]) if len(keep) else 0.0, "n_pool": len(keep)})
    df = pd.DataFrame(rows)
    out = {"queries": queries, "k": K, "min_candidates": settings.external_min_candidates,
           "targeted_categories": sorted(targeted),
           "pool_size": {"general": int(general.sum()), "general_queries": int(full.sum())}, "sets": {}}
    groups = [("all", df), *df.groupby("set"), ("targeted", df[df.targeted]), ("untargeted", df[~df.targeted])]
    for name, d in groups:
        res = {"n_cv": int(d.cv_id.nunique()),
               "mean_pool": {p: round(float(d[d.pool == p].n_pool.mean()), 1) for p in POOLS}}
        for m in ("p_at_k", "hit_at_k", "best"):
            v = {p: d[d.pool == p].set_index("cv_id")[m] for p in POOLS}
            res[m] = {p: mean_ci(v[p]) for p in POOLS}
            res[m]["paired"] = paired_compare(v["general"], v["general_queries"])  # tác dụng của hướng 2
            if m != "best":  # lọc bớt tin thì điểm cao nhất chỉ có thể giảm — không phải chỉ số chất lượng
                res[m]["paired_gate"] = paired_compare(v["general_queries"], v["gate_text"])  # tác dụng của bộ lọc (a)
                res[m]["paired_gate_vs_general"] = paired_compare(v["general"], v["gate_text"])  # hệ thống mới vs lượt chung
        out["sets"][name] = res
    return out, df


# ---------------- mục 6: ứng viên tự bấm tìm cho một CV ----------------
def q_skills(skills: list[str], cat: str | None, n: int = 3) -> list[str]:
    return (skills + [cat] if cat and cat not in skills and len(skills) < n else skills)[:n]


def q_category(skills: list[str], cat: str | None, n: int = 3) -> list[str]:
    return ([cat] if cat else []) + [x for x in skills if x != cat][:n - 1 if cat else n]


POLICIES = {"skills": q_skills, "category": q_category}  # "skills" đứng trước = cách đơn giản hơn khi hòa


def cv_plan(enc, knn, split: str) -> list[dict]:
    """Mẫu CV cố định + kỹ năng được phép gửi + nhóm ngành gợi ý (kNN top-3, như category_suggestions)."""
    out = []
    for src, df in population(split).items():
        d = df.sample(n=min(CV_SAMPLE, len(df)), random_state=42).reset_index(drop=True)
        for r, c3 in zip(d.itertuples(), cv_top3(knn, cv_embed(enc, src, d), d)):
            skills = S.cv_skill_terms({"technical_skills": list(r.technical_skills)})
            cat = S.CATEGORY_QUERY.get(c3[0])
            out.append({"split": split, "set": src, "cv_id": r.cv_id, "category": r.category_vj, "cats": c3,
                        "queries": {k: f(skills, cat) for k, f in POLICIES.items()},
                        "deployed": S.cv_queries({"technical_skills": list(r.technical_skills)}, [{"category": c} for c in c3])})
    return out


def fetch_cv(queries: list[str]) -> None:
    """Như search_for_cv: mỗi từ khóa gọi một lần ở mỗi nguồn tìm được theo từ khóa, các nguồn song song, nghỉ 1 giây giữa
    hai lần gọi cùng nguồn; nguồn trả 429 thì dừng nguồn đó. Cộng dồn vào ảnh chụp cũ: từ khóa đã có thì không gọi lại.
    Ghi thời gian từng lần gọi để mô phỏng thời gian một lượt tìm."""
    from concurrent.futures import ThreadPoolExecutor
    meta, old = {"batches": [], "queries": [], "sources": {}}, []
    if (SNAP / "cv_search_meta.json").exists():
        meta = json.loads((SNAP / "cv_search_meta.json").read_text(encoding="utf-8"))
        meta.setdefault("batches", [meta.pop("fetched_at")] if "fetched_at" in meta else [])
        with open(SNAP / "cv_search.jsonl", encoding="utf-8") as f:
            old = [json.loads(line) for line in f]
    todo = [q for q in queries if q not in set(meta["queries"])]
    print("mục 6:", len(todo), "từ khóa mới cần gọi,", len(queries) - len(todo), "đã có")
    if not todo:
        return

    def one(src):
        page, norm = S.FETCHERS[src]
        rows, secs, errors = [], {}, []
        with httpx.Client(headers={"User-Agent": S.UA}, timeout=S.TIMEOUT, follow_redirects=True) as c:
            for i, q in enumerate(todo):
                if i:
                    time.sleep(1)
                t0 = time.perf_counter()
                try:
                    raw = page(c, q)
                except Exception as e:
                    errors.append(f"{q}: {type(e).__name__}: {e}"[:200])
                    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 429:
                        break
                    continue
                secs[q] = round(time.perf_counter() - t0, 3)
                rows += [{"q": q, **it} for it in map(norm, raw) if it]
        print(src, len(secs), "từ khóa,", len(rows), "tin,", len(errors), "lỗi")
        return src, rows, secs, errors

    meta["batches"].append(datetime.now(timezone.utc).isoformat(timespec="seconds"))
    with ThreadPoolExecutor(len(S.CV_SOURCES)) as ex:
        res = list(ex.map(one, S.CV_SOURCES))
    ok = set.intersection(*(set(secs) for _, _, secs, _ in res))  # từ khóa gọi được ở mọi nguồn
    for src, rows, secs, errors in res:
        m = meta["sources"].setdefault(src, {"calls": 0, "n_errors": 0, "errors": [], "seconds": {}})
        m["calls"] += len(secs) + len(errors)
        m["n_errors"] += len(errors)
        m["errors"] = (m["errors"] + errors)[:10]
        m["seconds"].update({q: t for q, t in secs.items() if q in ok})
        old += [r for r in rows if r["q"] in ok]
    meta["queries"] += [q for q in todo if q in ok]
    SNAP.mkdir(parents=True, exist_ok=True)
    with open(SNAP / "cv_search.jsonl", "w", encoding="utf-8") as f:
        for r in old:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    (SNAP / "cv_search_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def cv_search(enc, knn, plan: list[dict], jl, X, pred, queries) -> dict:
    """Mỗi CV, mỗi cách chọn từ khóa, các danh sách top-K: before = tin ngoài trong gợi ý trước khi bấm (lọc (a)); after =
    kết quả tìm xếp theo điểm, không lọc; after_gate = kết quả tìm, lọc (a); combined = gợi ý sau khi bấm (tin tìm được vào
    kho chung, cùng bộ lọc (a)). Nhóm ngành của tin luôn do kNN trên nội dung tin (không dùng N8)."""
    meta = json.loads((SNAP / "cv_search_meta.json").read_text(encoding="utf-8"))
    with open(SNAP / "cv_search.jsonl", encoding="utf-8") as f:
        cl = prep([json.loads(line) for line in f])
    CX = encode_jobs(enc, cl)
    cpred = top3(knn, CX)
    qset = set(queries)
    base = [i for i, j in enumerate(jl) if None in j["qs"] or j["qs"] & qset]
    have = {jl[i]["source_id"] for i in base}
    pops = {sp: {s: df.set_index("cv_id") for s, df in population(sp).items()} for sp in {p["split"] for p in plan}}
    secs = {src: m["seconds"] for src, m in meta["sources"].items()}
    ns = lambda j, c: SimpleNamespace(skills=j["skills"], edu_min="khong_yeu_cau", exp_months=j["exp_months"], source=j["source"], category=c)  # noqa: E731
    rows = []
    for p in plan:
        pop = pops[p["split"]][p["set"]]
        r = pop.loc[p["cv_id"]]
        q = cv_embed(enc, p["set"], pop.loc[[p["cv_id"]]].reset_index())[0]
        parsed, cats = parsed_of(SimpleNamespace(**r.to_dict())), [{"category": c} for c in p["cats"]]
        allq = {x for qs in p["queries"].values() for x in qs}
        found = [i for i, j in enumerate(cl) if j["qs"] & allq]
        cand = [(jl[i], X[i], pred[i][0], "base") for i in base] + [(cl[i], CX[i], cpred[i][0], "found") for i in found]
        scored = sorted(((score_cv_job(parsed, ns(j, c), float(q @ x))["total"], j, c, kind, j["qs"] if kind == "found" else set())
                         for j, x, c, kind in cand), key=lambda t: -t[0])
        ok = lambda j, c: industry_ok(ns(j, c), cats)  # noqa: E731
        before = [j for _, j, c, k, _ in scored if k == "base" and ok(j, c)]
        for pol, qs in p["queries"].items():
            mine = [(j, c) for _, j, c, k, jq in scored if k == "found" and jq & set(qs)]
            lists = {"before": before, "after": [j for j, _ in mine], "after_gate": [j for j, c in mine if ok(j, c)],
                     "combined": list({j["source_id"]: j for _, j, c, k, jq in scored if ok(j, c) and (
                         k == "base" or (jq & set(qs) and j["source_id"] not in have))}.values())}
            row = {"split": p["split"], "set": p["set"], "cv_id": p["cv_id"], "policy": pol, "n_queries": len(qs),
                   "n_found": len(lists["after"]), "n_found_gate": len(lists["after_gate"]),
                   # các nguồn song song; mỗi nguồn gọi lần lượt từng từ khóa, nghỉ 1 giây giữa hai lần
                   "latency_s": max(sum(s.get(x, 0.0) for x in qs) + max(len(qs) - 1, 0) for s in secs.values()) if qs else 0.0}
            for name, lst in lists.items():
                rel = [j["n8"] == p["category"] for j in lst[:K]]
                row[f"p_{name}"], row[f"hit_{name}"] = (float(np.mean(rel)) if rel else 0.0), float(any(rel))
            rows.append(row)
    df = pd.DataFrame(rows)

    def summary(d: pd.DataFrame) -> dict:
        res = {"n_cv": len(d), "queries_per_cv": round(float(d.n_queries.mean()), 2),
               "found_per_cv": {"mean": round(float(d.n_found.mean()), 1), "median": float(d.n_found.median()),
                                "gated_mean": round(float(d.n_found_gate.mean()), 1)},
               "share_ge_k": share(d.n_found >= K), "share_ge_k_gated": share(d.n_found_gate >= K),
               "latency_s": {"median": round(float(d.latency_s.median()), 2), "p95": round(float(d.latency_s.quantile(0.95)), 2),
                             "max": round(float(d.latency_s.max()), 2)}}
        for m in ("p", "hit"):
            res[f"{m}_at_k"] = {x: mean_ci(d[f"{m}_{x}"]) for x in ("before", "after", "after_gate", "combined")}
            res[f"{m}_at_k"]["paired"] = {x: paired_compare(d[f"{m}_before"], d[f"{m}_{x}"]) for x in ("after", "after_gate", "combined")}
            res[f"{m}_at_k"]["paired_gate"] = paired_compare(d[f"{m}_after"], d[f"{m}_after_gate"])
        return res

    out = {"batches": meta["batches"], "sample_per_set": CV_SAMPLE, "k": K, "policies": list(POLICIES),
           "distinct_queries": len(meta["queries"]), "jobs": len(cl),
           "calls": {src: m["calls"] for src, m in meta["sources"].items()},
           "errors": {src: m["n_errors"] for src, m in meta["sources"].items()},
           "n8_mapped": share(bool(j["n8"]) for j in cl)}
    for sp, dsp in df.groupby("split"):
        out[sp] = {pol: {name: summary(d) for name, d in [("all", dp), *dp.groupby("set")]} for pol, dp in dsp.groupby("policy")}
    # chọn trên val: P@5 của danh sách ứng viên thấy sau khi bấm, hòa thì giữ cách đơn giản hơn (thứ tự POLICIES, không lọc trước)
    opts = [(pol, gate, out["val"][pol]["all"]["p_at_k"]["after_gate" if gate else "after"][0])
            for pol in POLICIES for gate in (False, True)]
    best = max(opts, key=lambda o: o[2])
    out["choice"] = {"policy": best[0], "gate": best[1], "val_p_at_k": {f"{p}{'+lọc' if g else ''}": v for p, g, v in opts},
                     "deployed_matches": all(p["deployed"] == p["queries"][best[0]] for p in plan) and best[1] == S.CV_SEARCH_GATE}
    if not out["choice"]["deployed_matches"]:
        print("CẢNH BÁO: cách chọn trên val khác cấu hình hệ thống (sources.cv_queries / CV_SEARCH_GATE):", out["choice"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="lấy ảnh chụp mới từ API của các nguồn")
    ap.add_argument("--fetch-cv", action="store_true", help="lấy ảnh chụp mới cho mục 6 (tìm theo từng CV)")
    args = ap.parse_args()
    queries = queries_of(population())
    if args.fetch:
        fetch(queries)
    meta, jl = load_jobs()
    if meta["queries"] != queries:
        print("CẢNH BÁO: từ khóa của ảnh chụp khác từ khóa hiện tại — chạy lại với --fetch", meta["queries"], queries)
    enc = Encoder()
    X = encode_jobs(enc, jl)
    knn = fit_knn(enc)
    kres, pred, final = knn_eval(knn, jl, X)
    d2, _ = direction2(enc, knn, jl, X, meta["queries"], pred, final)
    plan = cv_plan(enc, knn, "val") + cv_plan(enc, knn, "test")
    cv_queries = list(dict.fromkeys(x for p in plan for qs in p["queries"].values() for x in qs))
    if args.fetch_cv:
        fetch_cv(cv_queries)
    rep = {"fetched_at": meta["fetched_at"], "collection": collection(meta, jl), "industry_knn_vs_n8": kres,
           "subcategory": sub_coverage(jl, final), "direction2": d2}
    if (SNAP / "cv_search_meta.json").exists():
        missing = set(cv_queries) - set(json.loads((SNAP / "cv_search_meta.json").read_text(encoding="utf-8"))["queries"])
        if missing:
            print("CẢNH BÁO: ảnh chụp mục 6 thiếu", len(missing), "từ khóa — chạy lại với --fetch-cv")
        rep["cv_search"] = cv_search(enc, knn, plan, jl, X, pred, meta["queries"])
        print(json.dumps(rep["cv_search"]["choice"], ensure_ascii=False))
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("industry_knn_vs_n8",)}, ensure_ascii=False)[:600])
    print(json.dumps(rep["direction2"]["sets"]["all"], ensure_ascii=False))
    print("->", OUT)


if __name__ == "__main__":
    main()
