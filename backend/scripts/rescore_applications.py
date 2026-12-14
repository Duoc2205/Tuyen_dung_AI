"""Chấm lại toàn bộ hồ sơ ứng tuyển bằng bộ chấm điểm hiện tại (chạy sau khi đổi trọng số ở tdai/scoring.py).

  .venv/Scripts/python.exe -X utf8 backend/scripts/rescore_applications.py
  docker compose exec backend python -X utf8 backend/scripts/rescore_applications.py     # bản Docker/VPS
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import SessionLocal  # noqa: E402
from app.services.scoring import WEIGHTS, rescore  # noqa: E402


def main():
    with SessionLocal() as db:
        n = rescore(db)
        db.commit()
    print(f"Đã chấm lại {n} hồ sơ với trọng số {WEIGHTS}")


if __name__ == "__main__":
    main()
