"""Tiêu chí 1 (đề cương mục 8.1): chạy kịch bản kiểm thử chức năng 3 phân hệ, tổng hợp đạt/không đạt.

  docker compose up -d db                                   # CSDL cho test tích hợp
  .venv/Scripts/python.exe -X utf8 scripts/eval/eval_functional.py          # chỉ pytest (TC01–TC15 + luồng chính)
  .venv/Scripts/python.exe -X utf8 scripts/eval/eval_functional.py --e2e    # thêm Playwright (cần backend :8000)
Kết quả: reports/functional.json + reports/functional.md (bảng kịch bản cho chương 4).
"""
import argparse
import ast
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
TEST_FILES = [ROOT / "tests" / "backend" / "test_api.py", ROOT / "tests" / "backend" / "test_scenarios.py"]
MODULE = {"tc01": "Xác thực", "tc02": "Xác thực", "tc03": "Xác thực", "tc04": "Ứng viên", "tc05": "Ứng viên",
          "tc06": "Ứng viên", "tc07": "Ứng viên", "tc08": "Phân quyền", "tc09": "Nhà tuyển dụng",
          "tc10": "Nhà tuyển dụng", "tc11": "Nhà tuyển dụng", "tc12": "Nhà tuyển dụng", "tc13": "Quản trị",
          "tc14": "Quản trị", "tc15": "Quản trị", "tc16": "Nhà tuyển dụng", "tc17": "Ứng viên", "tc18": "Nhà tuyển dụng", "tc19": "Thông báo",
          "tc20": "Hồ sơ cá nhân", "tc22": "Nhà tuyển dụng", "tc23": "Ứng viên", "tc24": "Ứng viên", "tc25": "Ứng viên", "tc26": "Nhà tuyển dụng", "tc27": "Ứng viên", "tc28": "Ứng viên", "tc29": "Ứng viên", "tc30": "Bảo mật", "tc21": "Quản trị",
          "tc31": "Trang chung", "tc32": "Ứng viên", "tc33": "Nhà tuyển dụng", "tc34": "Trang chung", "tc35": "Nhà tuyển dụng",
          "tc36": "Tự động hóa", "tc37": "Nhà tuyển dụng", "tc38": "Nhà tuyển dụng", "tc39": "Nhà tuyển dụng",
          "tc40": "Nhà tuyển dụng", "tc41": "Nhà tuyển dụng", "tc42": "Bảo mật", "tc43": "Nhà tuyển dụng", "tc44": "Quản trị", "tc45": "Ứng viên", "tc46": "Ứng viên"}


def docstrings():
    """Mô tả kịch bản = dòng đầu docstring của từng hàm test."""
    out = {}
    for f in TEST_FILES:
        for node in ast.parse(f.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                out[node.name] = " ".join((ast.get_docstring(node) or node.name).split())
    return out


def run_pytest():
    xml = Path(tempfile.mkdtemp()) / "junit.xml"
    subprocess.run([sys.executable, "-m", "pytest", "-q", *map(str, TEST_FILES), f"--junitxml={xml}"], cwd=ROOT)
    docs, rows = docstrings(), []
    for tc in ET.parse(xml).getroot().iter("testcase"):
        name = tc.get("name")
        status = ("failed" if tc.find("failure") is not None or tc.find("error") is not None
                  else "skipped" if tc.find("skipped") is not None else "passed")
        key = name.split("_")[1] if name.startswith("test_tc") else ""
        desc = docs.get(name, name).split(": ", 1)[-1]
        rows.append({"id": key.upper() or f"LC{sum(r['id'].startswith('LC') for r in rows) + 1:02d}",
                     "module": MODULE.get(key, "Luồng chính"), "tool": "pytest", "scenario": desc[:1].upper() + desc[1:],
                     "status": status, "seconds": round(float(tc.get("time", 0)), 2)})
    return rows


def run_playwright():
    npx = "npx.cmd" if sys.platform == "win32" else "npx"
    p = subprocess.run([npx, "playwright", "test", "--reporter=json"], cwd=ROOT / "frontend",
                       capture_output=True, text=True, encoding="utf-8")
    rows = []

    def walk(suite):
        for spec in suite.get("specs", []):
            res = [r for t in spec["tests"] for r in t["results"]]
            rows.append({"id": f"E2E{len(rows) + 1:02d}", "module": "Giao diện (e2e)", "tool": "playwright",
                         "scenario": spec["title"][:1].upper() + spec["title"][1:], "status": "passed" if spec["ok"] else "failed",
                         "seconds": round(sum(r.get("duration", 0) for r in res) / 1000, 2)})
        for s in suite.get("suites", []):
            walk(s)
    for s in json.loads(p.stdout[p.stdout.index("{"):]).get("suites", []):
        walk(s)
    if not rows:  # Playwright không chạy được (thiếu backend/frontend...) -> dừng, không ghi báo cáo thiếu e2e
        sys.exit(f"Playwright không chạy được kịch bản nào (mã {p.returncode}):\n{p.stderr[-2000:]}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--e2e", action="store_true", help="chạy thêm Playwright (cần backend :8000 và frontend)")
    a = ap.parse_args()
    rows = run_pytest() + (run_playwright() if a.e2e else [])
    n = {s: sum(r["status"] == s for r in rows) for s in ("passed", "failed", "skipped")}
    REPORTS.mkdir(exist_ok=True)
    out = {"generated": datetime.now().isoformat(timespec="seconds"), "summary": {"total": len(rows), **n}, "cases": rows}
    (REPORTS / "functional.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    mark = {"passed": "Đạt", "failed": "**Không đạt**", "skipped": "Bỏ qua"}
    md = [f"# Kết quả kịch bản kiểm thử chức năng\n\nSinh bởi `scripts/eval/eval_functional.py` lúc {out['generated']}. "
          f"Tổng {len(rows)} kịch bản: {n['passed']} đạt, {n['failed']} không đạt, {n['skipped']} bỏ qua.\n",
          "| Mã | Phân hệ | Kịch bản | Công cụ | Kết quả |", "|---|---|---|---|---|"]
    md += [f"| {r['id']} | {r['module']} | {r['scenario']} | {r['tool']} | {mark[r['status']]} |" for r in rows]
    (REPORTS / "functional.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False))
    sys.exit(1 if n["failed"] else 0)


if __name__ == "__main__":
    main()
