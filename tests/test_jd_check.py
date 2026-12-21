"""Bộ kiểm tra câu chữ phân biệt trong tin tuyển dụng (tdai.jd_check): bắt đúng mẫu, không báo nhầm câu trung tính."""
from tdai.jd_check import check_bias


def keys(t):
    return {w["key"] for w in check_bias(t)}


def test_flags_discriminatory_wording():
    assert keys("Giới tính: Nữ. Độ tuổi từ 22-30.") == {"gender", "age"}
    assert keys("Chỉ tuyển nam, sức khỏe tốt") == {"gender"}
    assert keys("Nam - Nữ (ưu tiên ứng viên nam)") == {"gender"}
    assert keys("Ứng viên dưới 35 tuổi, ngoại hình ưa nhìn, cao từ 1m60") == {"age", "appearance"}
    assert keys("Ưu tiên ứng viên chưa lập gia đình, có hộ khẩu Hà Nội") == {"family", "origin"}
    assert len(check_bias("Ngoại hình ưa nhìn, dễ nhìn")) == 1  # cùng một câu -> một cảnh báo
    w = check_bias("Yêu cầu:\n- Tốt nghiệp đại học\n- Giới tính: Nam\n- Tiếng Anh tốt")[0]
    assert w["severity"] == "high" and "Giới tính: Nam" in w["quote"] and "Tiếng Anh" not in w["quote"]


def test_no_false_alarm_on_neutral_text():
    for t in ["Giới tính: Nam/Nữ", "Tuyển nam nữ không giới hạn", "Làm việc tại Nam Định, miền Nam Bộ",
              "Ưu tiên người có kinh nghiệm kinh doanh", "Chế độ thai sản theo luật; thưởng khi CBNV sinh con",
              "Chúng tôi khuyến khích ứng viên dân tộc thiểu số, người khuyết tật ứng tuyển",
              "Thực tập sinh content marketing, sinh viên năm 3", "Kinh nghiệm 2 năm, Python, SQL"]:
        assert keys(t) == set(), t
