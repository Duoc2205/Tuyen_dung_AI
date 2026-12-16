"""Đánh giá bước ẩn danh (tiêu chí 5: ẩn danh trước khi gửi LLM) — tỷ lệ lọt thông tin cá nhân + mức giữ nội dung hữu ích.

  .venv/Scripts/python.exe -X utf8 scripts/eval/eval_anonymize.py [--limit 600] [--out reports/anonymize.json]

Dữ liệu: CV tổng hợp tiếng Việt (biết chính xác thông tin cá nhân nào nằm ở đâu — không dùng CV thật vì không có nhãn
và theo quy định không đọc dữ liệu riêng tư ra ngoài).
  - template: văn bản đọc từ PDF (đúng đường đi của hệ thống), thông tin liên hệ theo 3 mẫu trình bày khi sinh dữ liệu.
  - stress:   viết lại phần thông tin cá nhân theo nhiều kiểu hay gặp ở CV thật (SĐT +84/dấu chấm, ngày sinh đủ ngày,
              "Sinh năm", tên viết hoa / không dấu / nằm trong câu, link mạng xã hội, số nhà, MSSV, CCCD...),
              vị trí khối liên hệ thay đổi. Chia đôi theo cv_id: dev (dùng để xem lỗi, sửa quy tắc) / test (chỉ báo cáo).
  - chat:     câu hỏi gửi trợ lý AI có lẫn thông tin cá nhân (đường ẩn danh câu hỏi).
Ba tình huống tên đã biết (known_names — hệ thống truyền họ tên tài khoản):
  none = không biết tên · exact = tên tài khoản trùng tên trong CV · ascii = tài khoản gõ không dấu.
Lọt (leak): giá trị gốc còn tìm thấy trong văn bản sau ẩn danh (so khớp chịu được khác dấu cách/dấu câu/hoa thường).
Giữ nội dung (utility): kỹ năng chuyên môn, chức danh, tên công ty/trường còn nguyên sau ẩn danh (che nhầm = mất thông tin
để so khớp).
"""
import argparse
import json
import random
import re
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from tdai.anonymize import anonymize, anonymize_cv  # noqa: E402
from tdai.readers import read_any  # noqa: E402

DOCS = ROOT / "data" / "processed" / "synthetic_vi" / "docs"
STREETS = ["Nguyễn Trãi", "Lê Lợi", "Trần Hưng Đạo", "Láng Hạ", "Cầu Giấy", "Võ Văn Tần", "Hai Bà Trưng", "Lý Thường Kiệt"]
DISTRICTS = ["Quận 1", "Quận 5", "Quận Cầu Giấy", "Quận Hải Châu", "Quận Ninh Kiều", "Quận Đống Đa"]


def strip_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(s).lower()).strip()


# ---------------- sinh thông tin cá nhân theo nhiều kiểu (bộ stress) ----------------
def make_pii(c: dict, rng: random.Random) -> dict:
    """Từ contact gốc sinh thêm: ngày sinh đủ, link, địa chỉ có số nhà, MSSV, CCCD (giá trị giả, cố định theo seed)."""
    name = c["name"]
    slug = strip_accents(name).lower().replace(" ", "-")
    digits = re.sub(r"\D", "", c["phone"])  # 0900000016
    d, m = rng.randint(1, 28), rng.randint(1, 12)
    return {
        "name": name, "email": c["email"], "phone": digits, "year": c["birth_year"],
        "dob": (d, m, c["birth_year"]),
        "link": rng.choice([f"linkedin.com/in/{slug}", f"https://github.com/{slug.replace('-', '')}",
                            f"facebook.com/{slug.replace('-', '.')}", f"https://www.linkedin.com/in/{slug}-{rng.randint(10, 99)}"]),
        "house": str(rng.randint(2, 299)), "street": rng.choice(STREETS), "district": rng.choice(DISTRICTS),
        "mssv": str(rng.randint(10**7, 10**10 - 1)), "cccd": "0" + "".join(str(rng.randint(0, 9)) for _ in range(11)),
    }


def fmt_phone(p: str, rng: random.Random) -> str:
    n = p[1:]  # bỏ số 0 đầu
    return rng.choice([f"{p[:4]} {p[4:7]} {p[7:]}", p, f"{p[:4]}.{p[4:7]}.{p[7:]}", f"+84 {n[:3]} {n[3:6]} {n[6:]}",
                       f"(+84) {n[:3]}-{n[3:6]}-{n[6:]}", f"84{n}", f"{p[:3]}-{p[3:6]}-{p[6:]}"])


def fmt_dob(dob, rng: random.Random) -> tuple[str, str]:
    """(dòng hiển thị, kiểu) — kiểu dùng để biết kiểm tra lọt theo ngày đủ hay theo năm."""
    d, m, y = dob
    return rng.choice([
        (f"Năm sinh: {y}", "year"), (f"Ngày sinh: {d:02d}/{m:02d}/{y}", "full"), (f"Sinh năm {y}", "year"),
        (f"DOB: {d:02d}-{m:02d}-{y}", "full"), (f"Date of birth: {d}.{m}.{y}", "full"), (f"{d:02d}/{m:02d}/{y}", "full"),
        (f"Sinh ngày {d} tháng {m} năm {y}", "full"), (f"Ngày sinh: {d}/{m}/{y}", "full"),
    ])


def build_stress(raw: str, cv: dict, rng: random.Random) -> tuple[str, dict]:
    """Thay khối liên hệ trong văn bản PDF bằng khối viết theo kiểu ngẫu nhiên; trả (văn bản, giá trị cần che)."""
    c = cv["contact"]
    pii = make_pii(c, rng)
    drop = (c["name"].upper(), c["name"])
    body = [ln for ln in raw.split("\n") if ln.strip() not in drop
            and not re.match(r"^(Email|Điện thoại|Năm sinh|Nơi ở|THÔNG TIN (CÁ NHÂN|LIÊN HỆ))\b", ln.strip())]
    title = cv["title"]
    name_style = rng.choice(["upper", "title", "label", "dash", "after_title", "ascii_upper", "sentence"])
    nm = {"upper": c["name"].upper(), "title": c["name"], "label": f"Họ và tên: {c['name']}",
          "dash": f"{c['name']} - {title}", "after_title": c["name"], "ascii_upper": strip_accents(c["name"]).upper(),
          "sentence": None}[name_style]
    dob_line, dob_kind = fmt_dob(pii["dob"], rng)
    contact = [rng.choice(["Email", "E-mail", "Mail", "Gmail"]) + ": " + rng.choice([pii["email"], pii["email"].upper()]),
               rng.choice(["Điện thoại", "SĐT", "Phone", "Tel", "Zalo", "Mobile"]) + ": " + fmt_phone(pii["phone"], rng),
               dob_line,
               rng.choice(["Địa chỉ", "Address", "Nơi ở"]) + ": " + rng.choice([
                   f"{pii['house']} {pii['street']}, {pii['district']}",
                   f"Số nhà {pii['house']}, đường {pii['street']}, {pii['district']}",
                   f"Số {pii['house']} {pii['street']}, {pii['district']}"]),
               rng.choice(["LinkedIn: ", "Github: ", "Facebook: ", ""]) + pii["link"]]
    extra = rng.sample([f"MSSV: {pii['mssv']}", f"CCCD: {pii['cccd']}"], k=rng.randint(0, 2))
    contact += extra
    rng.shuffle(contact)
    head = ([nm, title] if name_style not in ("after_title", "sentence") else [title] + ([nm] if nm else []))
    block = ["THÔNG TIN LIÊN HỆ"] + contact
    if name_style == "sentence":  # tên chỉ xuất hiện trong câu giới thiệu
        body = [ln.replace("Tôi là người", f"Tôi là {c['name']}, người", 1) for ln in body]
        if not any(c["name"] in ln for ln in body):
            body.insert(1, f"Tôi là {c['name']}, ứng tuyển vị trí {title}.")
    rest = [ln for ln in body if ln.strip() != title] if title in body else body
    text = "\n".join(head + block + rest) if rng.random() < 0.7 else "\n".join(head + rest + block)  # khối liên hệ cuối CV
    checks = {"name": c["name"], "email": pii["email"], "phone": pii["phone"], "link": pii["link"],
              "dob": (pii["dob"], dob_kind), "house": (pii["house"], pii["street"])}
    for e in extra:
        checks["mssv" if e.startswith("MSSV") else "cccd"] = pii["mssv"] if e.startswith("MSSV") else pii["cccd"]
    return text, checks


def template_checks(cv: dict) -> dict:
    c = cv["contact"]
    return {"name": c["name"], "email": c["email"], "phone": re.sub(r"\D", "", c["phone"]),
            "dob": ((None, None, c["birth_year"]), "year")}


# ---------------- kiểm tra lọt ----------------
def digits_pat(d: str) -> re.Pattern:
    """Dãy số có thể xen dấu cách/chấm/gạch/ngoặc; SĐT 0xxx cũng khớp dạng +84/84."""
    sep = r"[\s.\-()]*"
    core = sep.join(map(re.escape, d[1:] if d.startswith("0") else d))
    pre = r"(?:\+?84|0)" + sep if d.startswith("0") else ""
    return re.compile(r"(?<!\d)" + pre + core + r"(?!\d)")


def leaked(kind: str, val, text: str) -> bool:
    t = norm(text)
    if kind == "name":
        return norm(val) in t
    if kind in ("email", "link"):
        v = val.lower().removeprefix("https://").removeprefix("www.")
        return v in text.lower()
    if kind in ("phone", "mssv", "cccd"):
        return bool(digits_pat(val).search(text))
    if kind == "dob":
        (d, m, y), how = val
        if how == "year":  # năm sinh đi kèm ngữ cảnh sinh
            return bool(re.search(rf"(sinh|birth|dob)\D{{0,15}}{y}", t))
        return bool(re.search(rf"(?<!\d)0?{d}\D{{1,8}}0?{m}\D{{1,8}}{y}", t))
    if kind == "house":
        house, street = val
        return bool(re.search(rf"(?<!\d){house}\W+(?:duong\s+)?{re.escape(norm(street))}", t))
    raise ValueError(kind)


def utility(cv: dict, raw: str, anon: str) -> dict:
    """Tỷ lệ nội dung hữu ích (có trong văn bản gốc) còn nguyên sau ẩn danh."""
    items = list(cv["technical_skills"]) + [cv["title"]] + [e["company"] for e in cv["experience"]] \
        + [e["institution"] for e in cv["education"]]
    present = [x for x in items if x and norm(x) in norm(raw)]
    kept = [x for x in present if norm(x) in norm(anon)]
    return {"n": len(present), "kept": len(kept), "lost": [x for x in present if x not in kept]}


def false_name_masks(text: str, anon: str, name: str) -> int:
    """Số dòng bị che thành [NAME] mà dòng gốc không chứa tên (che nhầm chức danh, tiêu đề mục...).
    Ẩn danh giữ nguyên số dòng nên so từng dòng được."""
    o, a = text.split("\n"), anon.split("\n")
    if len(o) != len(a):
        return 0
    nm = norm(name)
    return sum("[NAME]" in y and "[NAME]" not in x and nm not in norm(x) for x, y in zip(o, a))


# ---------------- câu hỏi chat ----------------
def chat_cases(cvs: list[dict], rng: random.Random, n=300):
    tpl = ["Tôi là {name}, CV của tôi nên sửa gì?", "Liên hệ tôi qua {email} nhé, tôi thiếu kỹ năng gì?",
           "Số của tôi là {phone}, việc nào hợp với tôi?", "Mình tên {name}, sđt {phone}, nên học thêm gì?",
           "Profile của tôi: {link}. Tôi có hợp vị trí này không?", "Tôi sinh ngày {dob}, có quá tuổi không?"]
    out = []
    for i in range(n):
        cv = cvs[i % len(cvs)]
        pii = make_pii(cv["contact"], rng)
        d, m, y = pii["dob"]
        t = rng.choice(tpl)
        q = t.format(name=pii["name"], email=pii["email"], phone=fmt_phone(pii["phone"], rng), link=pii["link"],
                     dob=f"{d:02d}/{m:02d}/{y}")
        checks = {k: v for k, v in {"name": pii["name"], "email": pii["email"], "phone": pii["phone"], "link": pii["link"],
                                    "dob": (pii["dob"], "full")}.items() if "{" + k + "}" in t}
        out.append((q, checks, pii["name"]))
    return out


def summarize(rows: list[dict]) -> dict:
    by = defaultdict(lambda: [0, 0])
    for r in rows:
        for k, v in r["leaks"].items():
            by[k][0] += 1
            by[k][1] += v
    n_items = sum(v[0] for v in by.values())
    n_leak = sum(v[1] for v in by.values())
    out = {"n_docs": len(rows), "n_pii": n_items, "pii_recall": round(1 - n_leak / n_items, 4) if n_items else None,
           "docs_fully_clean": round(sum(not any(r["leaks"].values()) for r in rows) / len(rows), 4),
           "by_type": {k: {"n": a, "leaked": b, "recall": round(1 - b / a, 4)} for k, (a, b) in sorted(by.items())}}
    if rows and "util" in rows[0]:
        n = sum(r["util"]["n"] for r in rows)
        out["utility_kept"] = round(sum(r["util"]["kept"] for r in rows) / n, 4) if n else None
        out["false_name_masks_per_doc"] = round(sum(r["false_name"] for r in rows) / len(rows), 4)
        out["docs_with_false_name_mask"] = round(sum(r["false_name"] > 0 for r in rows) / len(rows), 4)
    return out


def run_docs(docs, known_mode: str) -> list[dict]:
    rows = []
    for cv, raw, text, checks in docs:
        name = cv["contact"]["name"]
        known = {"none": [], "exact": [name], "ascii": [strip_accents(name)]}[known_mode]
        anon, _ = anonymize_cv(text, known)
        rows.append({"cv_id": cv["cv_id"], "leaks": {k: int(leaked(k, v, anon)) for k, v in checks.items()},
                     "util": utility(cv, text, anon), "false_name": false_name_masks(text, anon, name), "anon": anon})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=600)
    ap.add_argument("--out", default=str(ROOT / "reports" / "anonymize.json"))
    ap.add_argument("--show-fail", type=int, default=0, help="in N ví dụ lọt trên phần DEV (để sửa quy tắc)")
    a = ap.parse_args()

    files = sorted(DOCS.glob("vi_*.json"))[: a.limit]
    cvs = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    rng = random.Random(42)
    t0 = time.perf_counter()
    raws = [read_any(str(f.with_suffix(".pdf")))[0] for f in files]
    read_s = time.perf_counter() - t0

    template = [(cv, raw, raw, template_checks(cv)) for cv, raw in zip(cvs, raws)]
    stress = []
    for cv, raw in zip(cvs, raws):
        text, checks = build_stress(raw, cv, rng)
        stress.append((cv, raw, text, checks))
    split = lambda xs, part: [x for x in xs if (int(x[0]["cv_id"].split("_")[1]) % 2 == 0) == (part == "dev")]  # noqa: E731

    rep = {"n_cvs": len(cvs), "note": "CV tổng hợp (biết vị trí thông tin cá nhân); stress chia dev/test theo cv_id chẵn/lẻ — "
                                      "quy tắc chỉ được chỉnh dựa trên lỗi ở dev, số báo cáo là test.",
           "sets": {}}
    t0 = time.perf_counter()
    for mode in ("none", "exact", "ascii"):
        rep["sets"][f"template/{mode}"] = summarize(run_docs(template, mode))
        for part in ("dev", "test"):
            rows = run_docs(split(stress, part), mode)
            rep["sets"][f"stress_{part}/{mode}"] = summarize(rows)
            if a.show_fail and part == "dev" and mode == "exact":
                shown = 0
                for (cv, _, text, checks), r in zip(split(stress, part), rows):
                    bad = [k for k, v in r["leaks"].items() if v]
                    if bad and shown < a.show_fail:
                        shown += 1
                        print(f"--- {cv['cv_id']} lọt: {bad}")
                        print("\n".join(r["anon"].split("\n")[:12]))
                lost = [x for r in rows for x in r["util"]["lost"]]
                print("che nhầm (mất nội dung hữu ích):", lost[:20])
    n_runs = 3 * (len(template) + len(stress))
    rep["anonymize_ms_per_cv"] = round((time.perf_counter() - t0) / n_runs * 1000, 3)
    rep["pdf_read_ms_per_cv"] = round(read_s / len(cvs) * 1000, 1)

    crow = []
    for q, checks, name in chat_cases(cvs, random.Random(7)):
        anon, _ = anonymize(q, [name], header_name=False)  # giống services/chat.py (tên tài khoản đã biết)
        crow.append({"leaks": {k: int(leaked(k, v, anon)) for k, v in checks.items()}})
    rep["sets"]["chat/exact"] = summarize(crow)

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in rep["sets"].items():
        bt = " ".join(f"{t}={x['recall']:.3f}" for t, x in v["by_type"].items())
        print(f"{k:22s} recall={v['pii_recall']:.4f} sạch={v['docs_fully_clean']:.3f} "
              f"giữ={v.get('utility_kept', '-')} chenham={v.get('docs_with_false_name_mask', '-')} | {bt}")
    print(f"ẩn danh {rep['anonymize_ms_per_cv']} ms/CV -> {a.out}")


if __name__ == "__main__":
    main()
