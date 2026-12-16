from tdai.anonymize import anonymize, anonymize_cv, pre_anonymize


def _clean(text, names=()):
    t, _ = pre_anonymize(text)
    out = anonymize(t, list(names))
    return out[0] if isinstance(out, tuple) else out


def test_masks_contact_info():
    out = _clean("Email: a.b@gmail.com\nSĐT: 0975 021 474\nhttps://github.com/someone")
    assert "gmail" not in out and "0975" not in out and "github.com/someone" not in out


def test_canva_detached_diacritics_are_masked():
    # dấu thanh rời kiểu PDF Canva không được làm lọt tên
    out = _clean("Người tham chiếu\nNguyễn ̃ Thị ̣Thúy: Trường X", ["Nguyễn Thị Thúy"])
    assert "Thúy" not in out


def test_birth_year_only_is_masked():
    out, _ = anonymize("Năm sinh: 2004\nNgày sinh: 12/03/2003\nTốt nghiệp năm 2024")
    assert "2004" not in out and "12/03/2003" not in out and "2024" in out  # năm tốt nghiệp giữ nguyên


# --- các lỗi tìm ra nhờ scripts/eval/eval_anonymize.py (bộ stress) ---
def test_phone_and_dob_variants():
    out, _ = anonymize_cv("Tel: (+84) 900-000-064\nSinh năm 1999\nSinh ngày 22 tháng 7 năm 2003\nDOB: 05-07-2004")
    assert "900" not in out and "1999" not in out and "2003" not in out and "2004" not in out


def test_known_name_ignores_diacritics_and_case():
    out, _ = anonymize_cv("HUỲNH MINH BÌNH\nJava Developer", ["Huynh Minh Binh"])
    assert out.startswith("[NAME]") and "Java Developer" in out


def test_no_false_mask_after_owner_name_found():
    """Tên đã che theo tên tài khoản -> không đoán thêm (trước đây che nhầm chức danh / "THÔNG TIN CÁ NHÂN")."""
    out, _ = anonymize_cv("Nguyễn Văn An\nJava Fullstack\nTHÔNG TIN CÁ NHÂN", ["Nguyễn Văn An"])
    assert out == "[NAME]\nJava Fullstack\nTHÔNG TIN CÁ NHÂN"


def test_header_heuristic_prefers_vietnamese_surname():
    out, _ = anonymize_cv("Kiến Trúc Sư\nNGUYỄN VĂN AN\nTHÔNG TIN LIÊN HỆ")
    assert out == "Kiến Trúc Sư\n[NAME]\nTHÔNG TIN LIÊN HỆ"
    out, _ = anonymize_cv("Trần Thị Mai - Kế toán tổng hợp")
    assert out == "[NAME] - Kế toán tổng hợp"


def test_intro_sentence_name_only_when_capitalized():
    out, _ = anonymize_cv("Tôi là Lê Thị Mai. Tôi là người chăm chỉ. Tôi là Sinh Viên Năm Cuối.")
    assert out == "Tôi là [NAME]. Tôi là người chăm chỉ. Tôi là Sinh Viên Năm Cuối."


def test_reference_title_needs_word_boundary():
    """"TS" (tiến sĩ) không được khớp đuôi "IELTS" rồi che dòng sau."""
    out, _ = anonymize_cv("Tư vấn IELTS\nTHÔNG TIN CÁ NHÂN\nTham chiếu: TS. Nguyễn Văn Hải")
    assert out.split("\n")[1] == "THÔNG TIN CÁ NHÂN" and out.endswith("TS. [NAME]")


def test_sensitive_attributes_masked():
    """Giới tính, hôn nhân, tuổi... không liên quan năng lực -> che (eval_fairness: còn làm lệch điểm nếu để lại)."""
    out, _ = anonymize_cv("Giới tính: Nữ\nTình trạng hôn nhân: Đã kết hôn\nEmail: a@b.vn | Tuổi: 24\nNam, 24 tuổi")
    assert "Nữ" not in out and "kết hôn" not in out and "24" not in out
    out, _ = anonymize_cv("KINH NGHIỆM\nChăm sóc sức khỏe: tư vấn dinh dưỡng cho người cao tuổi")
    assert "tư vấn dinh dưỡng" in out  # nhãn giữa nội dung không bị che
