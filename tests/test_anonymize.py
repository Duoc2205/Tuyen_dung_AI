from tdai.anonymize import anonymize, pre_anonymize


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
