"""Đọc văn bản từ CV: PDF, DOCX, TXT và ảnh scan (PNG/JPG, OCR Tesseract vie+eng).

  read_any(path) -> (text, số trang | None)      đọc lớp văn bản có sẵn
  read_cv(path)  -> (text, method)               như trên + OCR khi PDF là bản scan hoặc file là ảnh
"""
import re
import subprocess
import tempfile
from pathlib import Path

TEXT_EXT = {".pdf", ".docx", ".txt"}
IMAGE_EXT = {".png", ".jpg", ".jpeg"}
SUPPORTED = TEXT_EXT
TESSERACT = "tesseract"
MIN_TEXT_CHARS = 100  # PDF ít chữ hơn ngưỡng này coi là bản scan -> OCR


def read_pdf(path):
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            pages = [(p.extract_text() or "") for p in pdf.pages]
        # glyph không giải mã được (thường là ký tự đầu dòng của font biểu tượng) -> dấu đầu dòng chuẩn
        return re.sub(r"\(cid:\d+\)", "•", "\n".join(pages)), len(pages)
    except ImportError:
        from pypdf import PdfReader
        r = PdfReader(str(path))
        return "\n".join((p.extract_text() or "") for p in r.pages), len(r.pages)


def read_docx(path):
    import docx
    d = docx.Document(str(path))
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:  # nhiều CV đặt nội dung trong bảng
        for row in t.rows:
            for c in row.cells:
                parts.append(c.text)
    return "\n".join(parts), None


def read_any(path):
    """Trả về (text, số_trang hoặc None). Ném lỗi nếu định dạng không hỗ trợ."""
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        return read_pdf(path)
    if ext == ".docx":
        return read_docx(path)
    if ext == ".txt":
        return Path(path).read_text(encoding="utf-8", errors="replace"), None
    raise ValueError(f"Định dạng chưa hỗ trợ: {ext}")

def ocr_image(path):
    r = subprocess.run([TESSERACT, str(path), "stdout", "-l", "vie+eng", "--psm", "3"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"Tesseract lỗi: {r.stderr.strip()[:200]}")
    return r.stdout


def ocr_pdf(path, dpi=300):
    import pypdfium2 as pdfium
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        pdf = pdfium.PdfDocument(str(path))
        try:
            for i in range(len(pdf)):
                img = Path(tmp) / f"p{i}.png"
                pdf[i].render(scale=dpi / 72).to_pil().save(img)
                out.append(ocr_image(img))
        finally:
            pdf.close()
    return "\n".join(out)


def read_cv(path):
    """Đọc CV bất kỳ định dạng hỗ trợ. Trả (text, method) với method ∈ {text, ocr}."""
    ext = Path(path).suffix.lower()
    if ext in IMAGE_EXT:
        return ocr_image(path), "ocr"
    text, _ = read_any(path)
    if ext == ".pdf" and len(text.strip()) < MIN_TEXT_CHARS:
        return ocr_pdf(path), "ocr"
    return text, "text"
