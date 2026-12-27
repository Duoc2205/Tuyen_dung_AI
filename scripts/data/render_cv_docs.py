"""Xuất CV tiếng Việt giả lập ra DOCX + PDF (3 mẫu trình bày) kèm file gold JSON, rồi kiểm tra đọc ngược.

  python scripts/data/render_cv_docs.py [--n 600]

- Chọn toàn bộ CV split 'demo' + mẫu phân tầng theo ngành cho đủ --n.
- Ghi data/processed/synthetic_vi/docs/<cv_id>.docx|.pdf|.json, cập nhật file_path (trỏ tới .pdf) trong cv/synthetic_vi.jsonl.
- Đọc lại bằng readers.read_any, tính độ phủ token (recall) so với raw_text; ghi vào synthetic_vi/render_stats.json.
"""
import argparse, json, re, unicodedata
from pathlib import Path
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, RGBColor, Cm
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from xml.sax.saxutils import escape
from tdai.readers import read_any

SEED = 42
FONTS = {"arial": ("arial.ttf", "arialbd.ttf"), "times": ("times.ttf", "timesbd.ttf"), "tahoma": ("tahoma.ttf", "tahomabd.ttf")}
TEMPLATES = ["classic", "sidebar", "modern"]
TPL_FONT = {"classic": "times", "sidebar": "arial", "modern": "tahoma"}
ACCENT = {"classic": (0, 0, 0), "sidebar": (31, 78, 121), "modern": (0, 121, 107)}


def register_fonts(font_dir):
    for name, (reg, bold) in FONTS.items():
        pdfmetrics.registerFont(TTFont(name, str(Path(font_dir) / reg)))
        pdfmetrics.registerFont(TTFont(name + "-b", str(Path(font_dir) / bold)))


def sections(cv):
    """Nội dung CV thành các khối (tiêu đề, danh sách dòng) — dùng chung cho DOCX và PDF."""
    exp = []
    for e in cv["experience"]:
        exp.append(("b", f"{e['title']} — {e['company']}"))
        exp.append(("i", f"{e['start'][5:]}/{e['start'][:4]} – {e['end'][5:]}/{e['end'][:4]}"))
        exp += [("-", b) for b in e["bullets"]]
    edu = [("", f"{d['year']} | {d['institution']} | {d['degree']}" + (f" – {d['major']}" if d["major"] else "")) for d in cv["education"]]
    side = [("KỸ NĂNG CHUYÊN MÔN", [("-", x) for x in cv["technical_skills"]]),
            ("KỸ NĂNG MỀM", [("-", x) for x in cv["soft_skills"]])]
    if cv["languages"]:
        side.append(("NGOẠI NGỮ", [("-", x) for x in cv["languages"]]))
    if cv["certifications"]:
        side.append(("CHỨNG CHỈ", [("-", x) for x in cv["certifications"]]))
    main = [("MỤC TIÊU NGHỀ NGHIỆP", [("", cv["summary"])]),
            ("KINH NGHIỆM LÀM VIỆC", exp or [("", "Chưa có kinh nghiệm chính thức.")]),
            ("HỌC VẤN", edu)]
    c = cv["contact"]
    info = [f"Email: {c['email']}", f"Điện thoại: {c['phone']}", f"Năm sinh: {c['birth_year']}", f"Nơi ở: {c['city']}"]
    return info, main, side


# ---------- DOCX ----------
def docx_block(cell_or_doc, title, lines, tpl, font):
    p = cell_or_doc.add_paragraph()
    r = p.add_run(title); r.bold = True; r.font.size = Pt(12); r.font.name = font
    r.font.color.rgb = RGBColor(*ACCENT[tpl])
    for kind, text in lines:
        q = cell_or_doc.add_paragraph(style="List Bullet" if kind == "-" else None)
        rr = q.add_run(text); rr.font.name = font; rr.font.size = Pt(10)
        rr.bold, rr.italic = kind == "b", kind == "i"


def render_docx(cv, tpl, path):
    font = {"times": "Times New Roman", "arial": "Arial", "tahoma": "Tahoma"}[TPL_FONT[tpl]]
    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(1.8)
    info, main, side = sections(cv)
    h = doc.add_paragraph(); r = h.add_run(cv["contact"]["name"].upper()); r.bold = True; r.font.size = Pt(20); r.font.name = font
    r.font.color.rgb = RGBColor(*ACCENT[tpl])
    t = doc.add_paragraph(); rt = t.add_run(cv["title"]); rt.font.size = Pt(13); rt.font.name = font
    if tpl == "sidebar":
        tab = doc.add_table(rows=1, cols=2); tab.alignment = WD_TABLE_ALIGNMENT.CENTER
        left, right = tab.rows[0].cells
        left.width, right.width = Cm(6), Cm(11.5)
        docx_block(left, "THÔNG TIN CÁ NHÂN", [("", x) for x in info], tpl, font)
        for title, lines in side:
            docx_block(left, title, lines, tpl, font)
        for title, lines in main:
            docx_block(right, title, lines, tpl, font)
    else:
        docx_block(doc, "THÔNG TIN CÁ NHÂN", [("", " | ".join(info))] if tpl == "modern" else [("", x) for x in info], tpl, font)
        for title, lines in main + side:
            docx_block(doc, title, lines, tpl, font)
    doc.save(path)


# ---------- PDF ----------
def render_pdf(cv, tpl, path):
    f = TPL_FONT[tpl]
    acc = colors.Color(*[x / 255 for x in ACCENT[tpl]])
    st = {"name": ParagraphStyle("n", fontName=f + "-b", fontSize=20, leading=24, textColor=acc),
          "title": ParagraphStyle("t", fontName=f, fontSize=13, leading=16, spaceAfter=6),
          "h": ParagraphStyle("h", fontName=f + "-b", fontSize=12, leading=15, textColor=acc, spaceBefore=8, spaceAfter=3),
          "": ParagraphStyle("p", fontName=f, fontSize=10, leading=13),
          "b": ParagraphStyle("b", fontName=f + "-b", fontSize=10, leading=13),
          "i": ParagraphStyle("i", fontName=f, fontSize=9, leading=12, textColor=colors.grey),
          "-": ParagraphStyle("l", fontName=f, fontSize=10, leading=13, leftIndent=10, bulletIndent=0)}

    def flow(title, lines):
        out = [Paragraph(escape(title), st["h"])]
        for kind, text in lines:
            out.append(Paragraph(escape(text), st[kind], bulletText="•" if kind == "-" else None))
        return out

    info, main, side = sections(cv)
    story = [Paragraph(escape(cv["contact"]["name"].upper()), st["name"]), Paragraph(escape(cv["title"]), st["title"])]
    if tpl == "sidebar":
        left = flow("THÔNG TIN CÁ NHÂN", [("", x) for x in info]) + [x for t, l in side for x in flow(t, l)]
        right = [x for t, l in main for x in flow(t, l)]
        tab = Table([[left, right]], colWidths=[5.8 * cm, 11.8 * cm])
        tab.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (0, 0), colors.Color(0.93, 0.95, 0.97))]))
        story.append(tab)
    else:
        story += flow("THÔNG TIN CÁ NHÂN", [("", " | ".join(info))] if tpl == "modern" else [("", x) for x in info])
        for t, l in main + side:
            story += flow(t, l)
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                      title=f"CV {cv['cv_id']}", author="synthetic").build(story)


def tokens(s):
    return re.findall(r"\w+", unicodedata.normalize("NFC", s).lower())


def recall(ref, got):
    r, g = tokens(ref), set(tokens(got))
    return sum(t in g for t in r) / max(1, len(r))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cvs", default="data/processed/cv/synthetic_vi.jsonl")
    ap.add_argument("--out", default="data/processed/synthetic_vi/docs")
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--font-dir", default="C:/Windows/Fonts")
    a = ap.parse_args()
    register_fonts(a.font_dir)
    cvs = [json.loads(l) for l in open(a.cvs, encoding="utf-8")]
    df = pd.DataFrame({"i": range(len(cvs)), "split": [c["split"] for c in cvs], "cat": [c["category_vj"] for c in cvs]})
    demo = df[df.split == "demo"]
    rest = df[df.split != "demo"]
    k = max(0, a.n - len(demo))
    per_cat = -(-k // df.cat.nunique())  # làm tròn lên
    pick = pd.concat([g.sample(min(len(g), per_cat), random_state=SEED) for _, g in rest.groupby("cat")])
    chosen = sorted(set(demo.i) | set(pick.i[:k]))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rec = {"docx": [], "pdf": []}
    for n, i in enumerate(chosen):
        cv = cvs[i]
        tpl = TEMPLATES[n % 3]
        base = out / cv["cv_id"]
        render_docx(cv, tpl, base.with_suffix(".docx"))
        render_pdf(cv, tpl, base.with_suffix(".pdf"))
        gold = {k2: cv[k2] for k2 in ["cv_id", "title", "summary", "technical_skills", "soft_skills", "languages", "education",
                                       "education_level", "experience", "total_experience_months", "certifications", "contact"]}
        gold["template"] = tpl
        base.with_suffix(".json").write_text(json.dumps(gold, ensure_ascii=False, indent=1), encoding="utf-8")
        for ext in ("docx", "pdf"):
            text, _ = read_any(base.with_suffix("." + ext))
            rec[ext].append({"cv_id": cv["cv_id"], "template": tpl, "recall": recall(cv["raw_text"], text)})
        cv["file_path"] = base.with_suffix(".pdf").as_posix()
        cv["render_template"] = tpl
    with open(a.cvs, "w", encoding="utf-8") as f:
        for cv in cvs:
            f.write(json.dumps(cv, ensure_ascii=False) + "\n")
    stats = {"n_rendered": len(chosen), "n_demo": len(demo)}
    for ext, rows in rec.items():
        r = pd.DataFrame(rows)
        stats[ext] = {"recall_mean": round(r.recall.mean(), 4), "recall_min": round(r.recall.min(), 4),
                      "by_template": r.groupby("template").recall.mean().round(4).to_dict(), "n_below_0.95": int((r.recall < 0.95).sum())}
    Path(a.out).parent.joinpath("render_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
