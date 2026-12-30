"""Kiểm tra số liệu báo cáo có tái lập được trên mã hiện tại -> reports/reproducibility.json.

  python -X utf8 scripts/eval/check_repro.py --run            # chạy lại mọi thực nghiệm tất định (2 luồng), rồi so với bản đã commit
  python -X utf8 scripts/eval/check_repro.py                  # chỉ so reports/*.json hiện có với bản đã commit (git HEAD)
  python -X utf8 scripts/eval/check_repro.py --run --only scoring,matching   # cập nhật vài báo cáo

Mỗi script ghi đè báo cáo của nó trong reports/; bản gốc lấy từ git nên phải commit reports/ trước khi chạy --run.
Không gồm: phép đo thời gian (latency, Locust), phần cần CSDL đang chạy (chatbot, functional), bản *_baseline (mã trước cải tiến),
ảnh chụp nguồn việc ngoài (--fetch). Trường thời gian trong báo cáo cũng bỏ qua khi so.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from tdai.data import ROOT

# báo cáo -> lệnh sinh ra nó; mỗi luồng chạy tuần tự (industry dùng kết quả industry_tuning, industry_en nên phải đứng sau)
LANES = [
    [("fairness", ["eval_fairness.py"]), ("scoring", ["tune_scoring.py"]), ("human_review", ["eval_human_review.py"]),
     ("jd_check", ["eval_jd_check.py"])],
    [("industry_tuning", ["tune_industry.py"]), ("industry_en", ["tune_industry_en.py"]), ("industry", ["eval_industry.py"]), ("matching", ["eval_matching.py"]),
     ("anonymize", ["eval_anonymize.py"]), ("parser", ["eval_parser.py"]), ("tokenizer", ["eval_tokenizer.py"]),
     ("sources", ["eval_sources.py"])],
]
TIME_KEY = re.compile(r"/(seconds|\w*_ms|\w*ms_per_\w+|\w*_at|generated|date)$|/(simulated_)?seconds/")
TOL = 5e-4  # số liệu lưu 4 chữ số thập phân; lệch dưới mức này là sai số dấu phẩy động


def flat(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from flat(v, f"{path}/{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from flat(v, f"{path}/{i}")
    else:
        yield path, o


def compare(name: str) -> dict:
    old = subprocess.run(["git", "show", f"HEAD:reports/{name}.json"], cwd=ROOT, capture_output=True, check=True).stdout
    a = dict(flat(json.loads(old.decode("utf-8"))))
    b = dict(flat(json.loads((ROOT / "reports" / f"{name}.json").read_text(encoding="utf-8"))))
    a, b = ({k: v for k, v in d.items() if not TIME_KEY.search(k)} for d in (a, b))
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    diff = {}
    for k in sorted(a.keys() | b.keys()):
        x, y = a.get(k), b.get(k)
        if (abs(x - y) > TOL) if num(x) and num(y) else x != y:
            diff[k] = [x, y]
    deltas = [abs(x - y) for x, y in diff.values() if num(x) and num(y)]
    return {"values": len(a.keys() | b.keys()), "different": len(diff), "max_abs_diff": round(max(deltas), 4) if deltas else 0.0,
            "examples": dict(list(diff.items())[:8])}


def run_lane(lane, only) -> dict:
    out = {}
    env = {**os.environ, "OMP_NUM_THREADS": "6", "MKL_NUM_THREADS": "6", "PYTHONUTF8": "1"}  # chừa CPU cho máy
    for name, cmd in lane:
        if only and name not in only:
            continue
        t = time.perf_counter()
        r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / "eval" / cmd[0]), *cmd[1:]], cwd=ROOT, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        out[name] = {"ok": r.returncode == 0, "minutes": round((time.perf_counter() - t) / 60, 1)}
        print(f"[{name}] {'xong' if r.returncode == 0 else 'LỖI'} {out[name]['minutes']} phút", flush=True)
        if r.returncode:
            print(r.stderr[-800:], flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--only", default="", help="tên báo cáo, cách nhau dấu phẩy")
    a = ap.parse_args()
    only = {x for x in a.only.split(",") if x}
    names = [n for lane in LANES for n, _ in lane if not only or n in only]
    ran = {}
    if a.run:
        dirty = subprocess.run(["git", "status", "--porcelain", "--", *[f"reports/{n}.json" for n in names]], cwd=ROOT,
                               capture_output=True, text=True).stdout.strip()
        if dirty:
            sys.exit(f"Báo cáo chưa commit, chạy lại sẽ ghi đè:\n{dirty}")
        with ThreadPoolExecutor(len(LANES)) as ex:
            for r in ex.map(lambda lane: run_lane(lane, only), LANES):
                ran |= r
    rep = {}
    for n in names:
        rep[n] = {**compare(n), **({"ran_ok": ran[n]["ok"]} if n in ran else {})}
        c = rep[n]
        print(f"{n:16} {c['values']:5} giá trị, lệch {c['different']:4}, lớn nhất {c['max_abs_diff']}" + ("" if c.get("ran_ok", True) else "  (chạy LỖI)"))
        for k, v in c["examples"].items():
            print("     ", k, v)
        if n in ran and not c["different"]:  # số liệu trùng: trả lại bản đã commit (chỉ khác thời gian chạy, thứ tự khóa JSON)
            subprocess.run(["git", "checkout", "-q", "--", f"reports/{n}.json"], cwd=ROOT, check=True)
    if a.run:
        out = ROOT / "reports" / "reproducibility.json"
        if only and out.exists():  # chạy lại vài báo cáo: cập nhật vào kết quả của lần chạy đủ
            rep = json.loads(out.read_text(encoding="utf-8"))["reports"] | rep
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        out.write_text(
            json.dumps({"commit": head, "tolerance": TOL, "reports": rep}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
