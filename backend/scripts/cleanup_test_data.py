"""Xóa dữ liệu do kiểm thử tự động tạo ra (e2e Playwright, Locust) khỏi CSDL dev/demo.

  .venv/Scripts/python.exe -X utf8 backend/scripts/cleanup_test_data.py            # chỉ liệt kê (chạy thử)
  .venv/Scripts/python.exe -X utf8 backend/scripts/cleanup_test_data.py --apply    # xóa thật
  ... cleanup_test_data.py --demo --apply   # xóa tài khoản demo do seed_demo.py tạo (@demo.tuyendungai.vn)

Chỉ đụng tài khoản @example.com có tiền tố của kịch bản kiểm thử (KHÔNG xóa admin, không xóa tin VietJobs).
Xóa kèm: tin của công ty các tài khoản đó, hồ sơ ứng tuyển, CV (cả file đã tải lên), tin nhắn chatbot, thông báo.
"""
import argparse
import sys
from pathlib import Path

from sqlalchemy import and_, delete, or_, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import SessionLocal  # noqa: E402
from app.models import Application, CV, ChatMessage, Company, Invitation, Job, Notification, User  # noqa: E402

PREFIXES = ("load_", "ntd_", "uv_", "uv2_", "uv3_", "uv4_", "uv5_")  # tests/load/*.py, frontend/e2e/flow.spec.ts
DEMO_DOMAIN = "demo.tuyendungai.vn"  # backend/scripts/seed_demo.py


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--demo", action="store_true", help=f"xóa tài khoản demo @{DEMO_DOMAIN} thay vì tài khoản kiểm thử")
    a = ap.parse_args()
    who = User.email.like("%@" + DEMO_DOMAIN) if a.demo else \
        and_(User.email.like("%@example.com"), or_(*[User.email.like(p + "%") for p in PREFIXES]))
    with SessionLocal() as db:
        users = db.scalars(select(User).where(who)).all()
        uids = [u.id for u in users]
        cids = sorted({u.company_id for u in users if u.company_id})
        jids = db.scalars(select(Job.id).where(Job.company_id.in_(cids))).all() if cids else []
        cvs = db.execute(select(CV.id, CV.file_path).where(CV.owner_id.in_(uids))).all() if uids else []
        cvids = [c.id for c in cvs]
        apps = select(Application.id).where(or_(Application.job_id.in_(jids), Application.candidate_id.in_(uids)))
        n_apps = len(db.scalars(apps).all())
        print(f"Tài khoản: {len(uids)} · công ty: {len(cids)} · tin: {len(jids)} · CV: {len(cvids)} · hồ sơ: {n_apps}")
        if not a.apply:
            print("Chạy thử — thêm --apply để xóa.")
            return
        db.execute(delete(Application).where(or_(Application.job_id.in_(jids), Application.candidate_id.in_(uids))))
        db.execute(delete(Invitation).where(or_(Invitation.job_id.in_(jids), Invitation.candidate_id.in_(uids))))
        db.execute(delete(ChatMessage).where(ChatMessage.user_id.in_(uids)))
        db.execute(delete(Notification).where(Notification.user_id.in_(uids)))
        db.execute(delete(CV).where(CV.id.in_(cvids)))
        db.execute(delete(Job).where(Job.id.in_(jids)))
        db.execute(delete(User).where(User.id.in_(uids)))
        db.execute(delete(Company).where(Company.id.in_(cids)))
        db.commit()
        for c in cvs:  # file CV gốc (chạy trong container backend mới thấy thư mục tải lên)
            Path(c.file_path).unlink(missing_ok=True)
        print("Đã xóa.")


if __name__ == "__main__":
    main()
