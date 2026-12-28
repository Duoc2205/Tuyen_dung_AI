"""Lĩnh vực con và hình thức làm việc (tdai.taxonomy): quy tắc từ khóa trên tiêu đề, rồi kỹ năng."""
from tdai.taxonomy import OTHER, SUBCATEGORIES, WORK_TYPES, subcategory, subcategory_name, work_type_vietjobs

IT = "công_nghệ_thông_tin_kỹ_thuật_số"


def test_subcategory_rules():
    assert subcategory(IT, "Lập Trình Viên Flutter") == "di_dong"          # mục cụ thể đứng trước "Lập trình"
    assert subcategory(IT, "Senior Java Developer") == "lap_trinh"
    assert subcategory(IT, "Kỹ sư dữ liệu (Data Engineer)") == "du_lieu_ai"
    assert subcategory(IT, "Nhân viên", ["tester"]) == "kiem_thu"           # tiêu đề chung chung -> xét kỹ năng
    assert subcategory(IT, "Nhân viên văn phòng") == OTHER
    assert subcategory(IT, "Email marketing") == OTHER                       # 'ai' không khớp giữa từ ('email')
    assert subcategory("tài_chính_kế_toán_ngân_hàng_bảo_hiểm", "Kế Toán Tổng Hợp") == "ke_toan"
    assert subcategory("ngôn_ngữ_dịch_thuật", "Phiên dịch tiếng Nhật N2") == "tieng_nhat"
    assert subcategory(None, "x") is None
    assert subcategory_name(IT, "lap_trinh") == "Lập trình phần mềm và web" and subcategory_name(IT, OTHER) == "Khác"


def test_taxonomy_well_formed():
    for cat, subs in SUBCATEGORIES.items():
        slugs = [s for s, _, _ in subs]
        assert len(slugs) == len(set(slugs)) and OTHER not in slugs, cat
        assert all(kws and all(k == k.lower() for k in kws) for _, _, kws in subs), cat
    assert len(SUBCATEGORIES) == 16


def test_work_type_vietjobs():
    assert work_type_vietjobs(["Bán thời gian"]) == "part_time"
    assert work_type_vietjobs(["Khác", "Thực tập"]) == "internship"
    assert work_type_vietjobs(["Khác"]) is None and work_type_vietjobs(None) is None
    assert set(WORK_TYPES) == {"full_time", "part_time", "freelance", "internship"}
