"""Chuẩn bị tài khoản ứng viên + CV đã phân tích cho tác vụ Recommender trong locustfile.

  .venv/Scripts/python.exe -X utf8 tests/load/prepare_candidate.py --host http://localhost
In ra các biến LOAD_CANDIDATE_EMAIL / LOAD_CANDIDATE_PASSWORD / LOAD_CV_ID để chạy Locust.
Dùng CV tổng hợp (data/processed/synthetic_vi/docs) — không dùng CV thật.
"""
import argparse
import sys
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "data" / "processed" / "synthetic_vi" / "docs"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="http://localhost")
    ap.add_argument("--timeout", type=int, default=120)
    a = ap.parse_args()
    pdf = sorted(DOCS.glob("*.pdf"))[0]
    email, pw = f"load_cand_{uuid.uuid4().hex[:8]}@example.com", "Passw0rd!"
    with httpx.Client(base_url=a.host, timeout=60) as c:
        c.post("/api/auth/register", json={"email": email, "password": pw, "full_name": "Load Candidate",
                                           "role": "candidate", "consent": True}).raise_for_status()
        tok = c.post("/api/auth/login", data={"username": email, "password": pw}).raise_for_status().json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        cv = c.post("/api/cvs", files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")}, headers=h)
        cv.raise_for_status()
        cv_id = cv.json()["id"]
        t0 = time.time()
        while time.time() - t0 < a.timeout:
            st = c.get(f"/api/cvs/{cv_id}", headers=h).json()["parse_status"]
            if st in ("done", "failed"):
                break
            time.sleep(1)
        if st != "done":
            sys.exit(f"CV {cv_id} chưa phân tích xong (trạng thái: {st})")
    print(f"LOAD_CANDIDATE_EMAIL={email}\nLOAD_CANDIDATE_PASSWORD={pw}\nLOAD_CV_ID={cv_id}")


if __name__ == "__main__":
    main()
