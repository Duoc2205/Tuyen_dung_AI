"""Trang chấm nhãn cho NGƯỜI kiểm tra lại nhãn CV–JD (thay cho mở review_sheet.csv bằng Excel).

  .venv/Scripts/python.exe -X utf8 scripts/eval/label_review.py        -> mở http://127.0.0.1:8765

- Chỉ chạy trên máy (127.0.0.1), không gửi dữ liệu đi đâu; chỉ đọc/ghi data/review/review_sheet.csv
  (cột human_label, ghi_chu). KHÔNG đọc review_key.csv (nhãn AI) để người chấm không bị ảnh hưởng.
- Mỗi lần chấm là ghi ngay vào file (ghi ra file tạm rồi thay thế) -> tắt giữa chừng không mất kết quả.
- Đóng file trong Excel trước khi chấm (Excel khóa file, không ghi được).
Chấm xong (hoặc chấm dở): .venv/Scripts/python.exe -X utf8 scripts/eval/eval_human_review.py
"""
import argparse
import csv
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / "data" / "review" / "review_sheet.csv"
LOCK = threading.Lock()


def read_sheet() -> tuple[list[str], list[dict]]:
    with open(SHEET, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return list(r.fieldnames or []), list(r)


def write_sheet(cols: list[str], rows: list[dict]):
    tmp = SHEET.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:  # BOM: Excel vẫn đọc đúng tiếng Việt
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, SHEET)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def log_message(self, *a):  # không in từng request
        pass

    def do_GET(self):
        if self.path == "/":
            return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        if self.path == "/api/items":
            return self._json(200, read_sheet()[1])
        self._send(404, b"", "text/plain")

    def do_POST(self):
        if self.path != "/api/label":
            return self._send(404, b"", "text/plain")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        label = str(body.get("human_label", "")).strip()
        if label not in ("", "0", "1", "2", "3"):
            return self._json(400, {"error": "Nhãn phải là 0–3"})
        with LOCK:
            cols, rows = read_sheet()
            row = next((r for r in rows if r["review_id"] == body.get("review_id")), None)
            if row is None:
                return self._json(404, {"error": "Không có cặp này"})
            row["human_label"], row["ghi_chu"] = label, str(body.get("ghi_chu", "")).strip()
            try:
                write_sheet(cols, rows)
            except PermissionError:
                return self._json(409, {"error": "Không ghi được file — hãy đóng review_sheet.csv trong Excel rồi chấm lại"})
        self._json(200, row)


PAGE = r"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><title>Chấm nhãn CV–JD</title>
<style>
  *{box-sizing:border-box} body{margin:0;font:14px/1.5 system-ui,Segoe UI,sans-serif;background:#f4f6fa;color:#1c2333}
  header{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid #dde2ec;padding:10px 20px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
  h1{font-size:16px;margin:0} .bar{flex:1;min-width:160px;height:8px;background:#e5e9f2;border-radius:9px;overflow:hidden}
  .bar>div{height:100%;background:#2563eb;transition:width .2s} .muted{color:#667085} button{font:inherit;cursor:pointer}
  .nav button{border:1px solid #cfd6e4;background:#fff;border-radius:8px;padding:5px 11px} .nav button:hover{background:#f0f3f9}
  main{display:grid;grid-template-columns:1fr 1fr;gap:16px;padding:16px 20px 200px;max-width:1500px;margin:auto}
  @media (max-width:900px){main{grid-template-columns:1fr}}
  .card{background:#fff;border:1px solid #dde2ec;border-radius:12px;padding:14px 16px}
  .card h2{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:#667085;margin:0 0 8px}
  .title{font-size:17px;font-weight:600;margin-bottom:6px} .facts{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}
  .chip{background:#eef2fb;border-radius:999px;padding:2px 10px;font-size:12.5px} .chip b{font-weight:600}
  pre{white-space:pre-wrap;font:inherit;margin:0;max-height:58vh;overflow:auto;border-top:1px solid #eef0f5;padding-top:10px}
  footer{position:fixed;bottom:0;left:0;right:0;background:#fff;border-top:1px solid #dde2ec;padding:12px 20px;z-index:2}
  .labels{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;max-width:1500px;margin:auto}
  .lb{border:2px solid #cfd6e4;background:#fff;border-radius:10px;padding:8px 10px;text-align:left}
  .lb:hover{border-color:#2563eb} .lb.on{border-color:#2563eb;background:#2563eb;color:#fff}
  .lb .k{font-size:20px;font-weight:700;margin-right:6px} .lb small{display:block;opacity:.8;font-size:12px}
  .row2{display:flex;gap:10px;max-width:1500px;margin:8px auto 0;align-items:center}
  .row2 input{flex:1;border:1px solid #cfd6e4;border-radius:8px;padding:6px 10px;font:inherit}
  #msg{min-width:220px;text-align:right} .err{color:#c0262d} .ok{color:#15803d}
</style></head><body>
<header>
  <h1>Chấm nhãn CV–JD</h1>
  <span id="pos" class="muted"></span>
  <div class="bar"><div id="prog"></div></div>
  <span id="count"></span>
  <span class="nav"><button id="prev">← Trước</button> <button id="next">Sau →</button>
    <button id="todo">Cặp chưa chấm</button></span>
</header>
<main>
  <section class="card"><h2>CV ứng viên</h2><div id="cvfacts" class="facts"></div><pre id="cv"></pre></section>
  <section class="card"><h2>Tin tuyển dụng</h2><div id="jdtitle" class="title"></div><div id="jdfacts" class="facts"></div><pre id="jd"></pre></section>
</main>
<footer>
  <div class="labels" id="labels"></div>
  <div class="row2">
    <input id="note" placeholder="Ghi chú (không bắt buộc) — lưu cùng nhãn">
    <button class="nav" id="clear" style="border:1px solid #cfd6e4;background:#fff;border-radius:8px;padding:5px 11px">Xóa nhãn</button>
    <span id="msg" class="muted">Phím tắt: 0–3 chấm · ← → chuyển cặp</span>
  </div>
</footer>
<script>
const SCALE = [
  ["Không phù hợp", "Khác ngành, không liên quan"],
  ["Lệch vị trí", "Cùng lĩnh vực nhưng lệch vị trí / thiếu nhiều kỹ năng"],
  ["Phù hợp một phần", "Đáp ứng phần lớn yêu cầu"],
  ["Rất phù hợp", "Đáp ứng gần đủ, nên mời phỏng vấn"],
]
const EDU = {khong_yeu_cau:"Không yêu cầu", thcs:"THCS", thpt:"THPT", trung_cap:"Trung cấp", cao_dang:"Cao đẳng",
  dai_hoc:"Đại học", thac_si:"Thạc sĩ", tien_si:"Tiến sĩ"}
const $ = (id) => document.getElementById(id)
let items = [], i = 0
const months = (m) => { m = Number(m || 0); if (!m) return "0"; const y = Math.floor(m / 12), r = m % 12
  return [y && y + " năm", r && r + " tháng"].filter(Boolean).join(" ") }
const chip = (k, v) => `<span class="chip">${k}: <b>${v || "—"}</b></span>`
const esc = (s) => (s || "").replace(/[&<>]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))

$("labels").innerHTML = SCALE.map(([t, d], k) =>
  `<button class="lb" data-k="${k}"><span class="k">${k}</span>${t}<small>${d}</small></button>`).join("")
document.querySelectorAll(".lb").forEach((b) => b.onclick = () => save(b.dataset.k))

function show() {
  const it = items[i]
  const done = items.filter((x) => x.human_label !== "").length
  $("pos").textContent = `Cặp ${i + 1}/${items.length} · ${it.review_id}`
  $("count").textContent = `Đã chấm ${done}/${items.length}`
  $("prog").style.width = (100 * done / items.length) + "%"
  $("cvfacts").innerHTML = chip("Kỹ năng", esc(it.cv_ky_nang)) + chip("Học vấn", EDU[it.cv_hoc_van] || it.cv_hoc_van)
    + chip("Kinh nghiệm", months(it.cv_kinh_nghiem_thang))
  $("cv").innerHTML = esc(it.cv_noi_dung)
  $("jdtitle").textContent = it.jd_chuc_danh
  $("jdfacts").innerHTML = chip("Kỹ năng", esc(it.jd_ky_nang)) + chip("Học vấn tối thiểu", EDU[it.jd_hoc_van_toi_thieu] || it.jd_hoc_van_toi_thieu)
    + chip("Kinh nghiệm", months(it.jd_kinh_nghiem_thang))
  $("jd").innerHTML = esc(it.jd_noi_dung)
  $("note").value = it.ghi_chu || ""
  document.querySelectorAll(".lb").forEach((b) => b.classList.toggle("on", b.dataset.k === it.human_label))
  $("cv").scrollTop = $("jd").scrollTop = 0
}
const nextTodo = () => { for (let k = 1; k <= items.length; k++) { const j = (i + k) % items.length
  if (items[j].human_label === "") return j } return -1 }
function msg(t, cls) { $("msg").textContent = t; $("msg").className = cls }

async function save(label) {
  const it = items[i]
  const r = await fetch("/api/label", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ review_id: it.review_id, human_label: label, ghi_chu: $("note").value }) })
  const d = await r.json()
  if (!r.ok) return msg(d.error || "Lỗi lưu", "err")
  items[i] = d
  if (label === "") { msg(`Đã xóa nhãn ${it.review_id}`, "ok"); return show() }
  const j = nextTodo()
  msg(`Đã lưu ${it.review_id} = ${label}`, "ok")
  if (j < 0) { show(); msg("Đã chấm hết 100 cặp — chạy eval_human_review.py để tính độ đồng thuận", "ok") }
  else { i = j; show() }
}
$("prev").onclick = () => { i = (i - 1 + items.length) % items.length; show() }
$("next").onclick = () => { i = (i + 1) % items.length; show() }
$("todo").onclick = () => { const j = items[i].human_label === "" ? i : nextTodo(); if (j < 0) msg("Đã chấm hết", "ok"); else { i = j; show() } }
$("clear").onclick = () => save("")
document.addEventListener("keydown", (e) => {
  if (e.target === $("note")) { if (e.key === "Enter") $("note").blur(); return }
  if ("0123".includes(e.key) && e.key.length === 1) save(e.key)
  else if (e.key === "ArrowLeft") $("prev").click()
  else if (e.key === "ArrowRight") $("next").click()
})
fetch("/api/items").then((r) => r.json()).then((d) => {
  items = d; const j = items.findIndex((x) => x.human_label === ""); i = j < 0 ? 0 : j; show()
})
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if not SHEET.exists():
        raise SystemExit(f"Chưa có {SHEET} — chạy scripts/eval/make_review_sheet.py trước.")
    url = f"http://127.0.0.1:{a.port}"
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)  # chỉ nghe trên máy này
    print(f"Trang chấm nhãn: {url}  (Ctrl+C để dừng; kết quả đã lưu sau mỗi lần chấm)")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
