"""Tính lại nhóm ngành gợi ý cho mọi CV đã có vector (sau khi đổi cấu hình kNN trong tdai.industry).

  python backend/scripts/recompute_categories.py            # trong container: docker compose exec backend python -X utf8 backend/scripts/recompute_categories.py
"""
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import SessionLocal  # noqa: E402
from app.models import CV  # noqa: E402
from app.services.recommend import suggest_categories  # noqa: E402


def main():
    with SessionLocal() as db:
        cvs = db.scalars(select(CV).where(CV.embedding.is_not(None))).all()
        changed = 0
        for cv in cvs:
            new = suggest_categories(db, cv.embedding, text=cv.text_anonymized)
            old_top = (cv.category_suggestions or [{}])[0].get("category")
            changed += bool(new and new[0]["category"] != old_top)
            cv.category_suggestions = new
        db.commit()
    print(f"Đã tính lại {len(cvs)} CV; {changed} CV đổi nhóm ngành đứng đầu")


if __name__ == "__main__":
    main()
