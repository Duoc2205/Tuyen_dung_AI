"""Ghép CV thật đã ẩn danh + nhãn cấu trúc -> data/processed/cv/real_vi.jsonl (schema CV chung).

  python scripts/data/build_real_cv.py

Đầu vào: data/processed/real_cv/text/*.txt (từ ingest_real_cv.py) và data/processed/real_cv/annotations_draft.json.
Toàn bộ CV thật đặt split='test' (tập đánh giá thật, không huấn luyện). person_group gom các CV của cùng một người
(hoặc trùng dự án nhóm) để không bao giờ bị tách sang hai tập.
"""
import json
from pathlib import Path

ROOT = Path("data/processed/real_cv")
CAT = "công_nghệ_thông_tin_kỹ_thuật_số"


def ym(s):
    y, m = map(int, s.split("-"))
    return y * 12 + m - 1


def main():
    ann = json.loads((ROOT / "annotations_draft.json").read_text(encoding="utf-8"))
    ref = ym(ann["_meta"]["ref_month"])
    out = []
    for cid, a in sorted((k, v) for k, v in ann.items() if not k.startswith("_")):
        covered = set()
        exps = []
        for e in a["experience"]:
            s, t = ym(e["start"]), ym(e["end"]) if e["end"] else ref
            months = list(range(s, t + 1))
            covered.update(months)
            exps.append({**e, "months": len(months), "bullets": [], "is_current": e["end"] is None})
        raw = (ROOT / "text" / f"{cid}.txt").read_text(encoding="utf-8")
        out.append({"cv_id": cid, "source": "real", "lang": a["lang"], "category_src": None, "category_vj": CAT,
                    "title": a["title"], "summary": None, "technical_skills": a["technical_skills"], "soft_skills": a["soft_skills"],
                    "languages": a["languages"], "education": a["education"],
                    "education_level": max((e["level"] for e in a["education"]), key=["khong_yeu_cau", "thcs", "thpt", "trung_cap", "cao_dang", "dai_hoc", "thac_si", "tien_si"].index),
                    "experience": exps, "total_experience_months": len(covered), "certifications": a["certifications"],
                    "raw_text": raw, "file_path": None, "split": "test",
                    "person_group": a["person_group"], "awards": a.get("awards", []), "annotation": ann["_meta"]["annotator"]})
    p = Path("data/processed/cv/real_vi.jsonl")
    with open(p, "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    lab = ROOT / "pair_labels.csv"
    if lab.exists():  # nhãn cặp CV thật × JD VietJobs test (make_real_pairs.py + gán nhãn)
        import pandas as pd
        pr = pd.read_csv(lab).assign(score=None, label_source="llm_annotation", split="test")
        pr[["pair_id", "cv_id", "jd_id", "label", "score", "label_source", "split", "candidate"]].to_csv(
            "data/processed/pairs/real_vi.csv", index=False, encoding="utf-8")
        print(f"{len(pr)} cặp -> data/processed/pairs/real_vi.csv")
    print(f"{len(out)} CV -> {p}; nhóm người: {len({r['person_group'] for r in out})}; "
          f"ngôn ngữ: { {l: sum(r['lang'] == l for r in out) for l in ('vi', 'en')} }")


if __name__ == "__main__":
    main()
