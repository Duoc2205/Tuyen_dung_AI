"""Trang chấm / xem lại đúng/sai 150 cảnh báo "câu chữ phân biệt đối xử" (mẫu do eval_jd_check.py lấy).

  .venv/Scripts/python.exe -X utf8 scripts/eval/label_jd_check.py      -> mở http://127.0.0.1:8766

- Chỉ chạy trên máy (127.0.0.1); chỉ đọc/ghi cột ok của data/review/jd_check_sample.csv (1 = cảnh báo đúng,
  0 = cảnh báo nhầm). Nhãn hiện có là bộ N6 (docs/data.md mục 6), cột ly_do ghi lý do — trang này để xem/sửa lại. Ghi ngay sau mỗi lần bấm -> tắt giữa chừng không mất. Đóng file trong Excel trước khi chấm.
- Chấm xong: .venv/Scripts/python.exe -X utf8 scripts/eval/eval_jd_check.py --review   (độ chính xác theo loại)
"""
import argparse
import csv
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from tdai.jd_check import RULES

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / "data" / "review" / "jd_check_sample.csv"
JOBS = ROOT / "data" / "processed" / "vietjobs" / "jobs_clean.parquet"
LOCK = threading.Lock()
TITLES: dict[str, str] = {}


def read_sheet() -> tuple[list[str], list[dict]]:
    with open(SHEET, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return list(r.fieldnames or []), list(r)


def write_sheet(cols: list[str], rows: list[dict]):
    tmp = SHEET.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, SHEET)


def items() -> list[dict]:
    rules = {r["key"]: r for r in RULES}
    return [{**r, "i": i, "label": rules.get(r["key"], {}).get("label", r["key"]),
             "advice": rules.get(r["key"], {}).get("advice", ""), "title": TITLES.get(r["jd_id"], "")}
            for i, r in enumerate(read_sheet()[1])]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/":
            return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        if self.path == "/api/items":
            return self._json(200, items())
        self._send(404, b"", "text/plain")

    def do_POST(self):
        if self.path != "/api/label":
            return self._send(404, b"", "text/plain")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        ok, i = str(body.get("ok", "")).strip(), body.get("i")
        if ok not in ("", "0", "1"):
            return self._json(400, {"error": "Chỉ nhận 1 (đúng) hoặc 0 (nhầm)"})
        with LOCK:
            cols, rows = read_sheet()
            if not isinstance(i, int) or not 0 <= i < len(rows):
                return self._json(404, {"error": "Không có cảnh báo này"})
            rows[i]["ok"] = ok
            try:
                write_sheet(cols, rows)
            except PermissionError:
                return self._json(409, {"error": "Không ghi được file — hãy đóng jd_check_sample.csv trong Excel/VS Code rồi chấm lại"})
        self._json(200, {"i": i, "ok": ok})


PAGE = r"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><title>Chấm cảnh báo tin tuyển dụng</title>
<style>
  *{box-sizing:border-box} body{margin:0;font:15px/1.55 system-ui,Segoe UI,sans-serif;background:#f4f6fa;color:#1c2333}
  header{position:sticky;top:0;background:#fff;border-bottom:1px solid #dde2ec;padding:10px 20px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
  h1{font-size:16px;margin:0} .bar{flex:1;min-width:160px;height:8px;background:#e5e9f2;border-radius:9px;overflow:hidden}
  .bar>div{height:100%;background:#2563eb;transition:width .2s} .muted{color:#667085} button{font:inherit;cursor:pointer}
  .nav button{border:1px solid #cfd6e4;background:#fff;border-radius:8px;padding:5px 11px}
  main{max-width:900px;margin:20px auto;padding:0 20px}
  .card{background:#fff;border:1px solid #dde2ec;border-radius:12px;padding:16px 18px;margin-bottom:14px}
  .tag{display:inline-block;background:#fef3c7;color:#92400e;border-radius:999px;padding:2px 12px;font-weight:600;font-size:13px}
  .title{font-size:13px;color:#667085;margin-top:8px} .quote{font-size:19px;margin:12px 0 4px}
  mark{background:#fde68a;padding:0 3px;border-radius:4px} .advice{font-size:13px;color:#667085}
  .btns{display:grid;grid-template-columns:1fr 1fr;gap:12px} .lb{border:2px solid #cfd6e4;background:#fff;border-radius:12px;padding:12px 14px;text-align:left}
  .lb:hover{border-color:#2563eb} .lb.on{border-color:#2563eb;background:#2563eb;color:#fff}
  .lb .k{font-size:22px;font-weight:700;margin-right:8px} .lb small{display:block;opacity:.85;font-size:13px;margin-top:2px}
  .guide{font-size:13.5px} .guide li{margin:3px 0} #msg{margin-top:10px;min-height:20px} .err{color:#c0262d} .ok{color:#15803d}
</style></head><body>
<header><h1>Chấm cảnh báo câu chữ phân biệt</h1><span id="pos" class="muted"></span>
  <div class="bar"><div id="prog"></div></div><span id="count"></span>
  <span class="nav"><button id="prev">← Trước</button> <button id="next">Sau →</button> <button id="todo">Cái chưa chấm</button></span></header>
<main>
  <section class="card"><span class="tag" id="tag"></span><div class="title" id="title"></div>
    <div class="quote" id="quote"></div><div class="advice" id="advice"></div><div class="advice" id="why"></div></section>
  <section class="card"><div class="btns">
    <button class="lb" data-k="1"><span class="k">1</span>Cảnh báo ĐÚNG<small>Câu này thật sự yêu cầu / ưu tiên / loại ứng viên theo đặc điểm được nêu</small></button>
    <button class="lb" data-k="0"><span class="k">0</span>Cảnh báo NHẦM<small>Cụm từ khớp nhưng câu không nói về đặc điểm của ứng viên</small></button>
  </div><div id="msg" class="muted">Phím tắt: 1 / 0 chấm · ← → chuyển · Backspace xóa</div></section>
  <section class="card guide"><b>Cách chấm</b><ul>
    <li>Chỉ xét câu chữ có <b>đặt điều kiện về ứng viên</b> theo đặc điểm đó hay không (kể cả "ưu tiên"), không xét công việc có ngoại lệ hợp pháp hay không.</li>
    <li>Ví dụ ĐÚNG: "Nam, tuổi từ 25–35", "ngoại hình ưa nhìn", "chưa lập gia đình", "có hộ khẩu Hà Nội".</li>
    <li>Ví dụ NHẦM: "hỗ trợ đăng ký hộ khẩu", "đo chiều cao sản phẩm", "mỹ phẩm dành cho nam giới", "trên 20 tuổi nghề của công ty".</li>
    <li>Câu bị cắt ngắn mà không chắc: chọn theo cách hiểu tự nhiên nhất của người đọc tin.</li></ul></section>
</main>
<script>
const $ = (id) => document.getElementById(id)
let items = [], i = 0
const esc = (s) => (s || "").replace(/[&<>]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))
function mark(q, m) { const k = q.toLowerCase().indexOf((m || "").toLowerCase())
  return k < 0 ? esc(q) : esc(q.slice(0, k)) + "<mark>" + esc(q.slice(k, k + m.length)) + "</mark>" + esc(q.slice(k + m.length)) }
function show() {
  const it = items[i], done = items.filter((x) => x.ok !== "").length
  $("pos").textContent = `${i + 1}/${items.length}`; $("count").textContent = `Đã chấm ${done}/${items.length}`
  $("prog").style.width = (100 * done / items.length) + "%"
  $("tag").textContent = it.label; $("title").textContent = it.title ? "Tin: " + it.title : it.jd_id
  $("quote").innerHTML = mark(it.quote, it.match); $("advice").textContent = it.advice
  $("why").textContent = it.ly_do ? "Lý do: " + it.ly_do : ""
  document.querySelectorAll(".lb").forEach((b) => b.classList.toggle("on", b.dataset.k === it.ok))
}
const nextTodo = () => { for (let k = 1; k <= items.length; k++) { const j = (i + k) % items.length
  if (items[j].ok === "") return j } return -1 }
const msg = (t, c) => { $("msg").textContent = t; $("msg").className = c }
async function save(v) {
  const r = await fetch("/api/label", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ i: items[i].i, ok: v }) })
  const d = await r.json()
  if (!r.ok) return msg(d.error || "Lỗi lưu", "err")
  items[i].ok = v
  if (v === "") { msg("Đã xóa", "ok"); return show() }
  const j = nextTodo(); msg(`Đã lưu #${i + 1} = ${v}`, "ok")
  if (j < 0) { show(); msg("Đã chấm hết — chạy eval_jd_check.py --review để tính độ chính xác", "ok") } else { i = j; show() }
}
document.querySelectorAll(".lb").forEach((b) => b.onclick = () => save(b.dataset.k))
$("prev").onclick = () => { i = (i - 1 + items.length) % items.length; show() }
$("next").onclick = () => { i = (i + 1) % items.length; show() }
$("todo").onclick = () => { const j = items[i].ok === "" ? i : nextTodo(); if (j < 0) msg("Đã chấm hết", "ok"); else { i = j; show() } }
document.addEventListener("keydown", (e) => {
  if (e.key === "1" || e.key === "0") save(e.key)
  else if (e.key === "Backspace") save("")
  else if (e.key === "ArrowLeft") $("prev").click()
  else if (e.key === "ArrowRight") $("next").click()
})
fetch("/api/items").then((r) => r.json()).then((d) => { items = d; const j = items.findIndex((x) => x.ok === ""); i = j < 0 ? 0 : j; show() })
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if not SHEET.exists():
        raise SystemExit(f"Chưa có {SHEET} — chạy scripts/eval/eval_jd_check.py trước.")
    if JOBS.exists():  # chức danh tin giúp hiểu ngữ cảnh câu bị cắt
        import pandas as pd
        ids = {r["jd_id"] for r in read_sheet()[1]}
        d = pd.read_parquet(JOBS, columns=["jd_id", "job_title"])
        TITLES.update(d[d["jd_id"].isin(ids)].set_index("jd_id")["job_title"].fillna("").to_dict())
    url = f"http://127.0.0.1:{a.port}"
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"Trang chấm cảnh báo: {url}  (Ctrl+C để dừng; kết quả lưu sau mỗi lần bấm)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
