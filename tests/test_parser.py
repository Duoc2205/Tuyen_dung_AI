from tdai.parser import date_ranges, find_terms, heading_of, union_months, unspace


def test_find_terms_longest_match_and_symbols():
    terms = {"java", "java spring boot", "c++", "c#", "node.js", "ai"}
    text = "Kỹ năng: Java Spring Boot, C++, C#, Node.js. Ai cũng biết AI."
    assert find_terms(text, terms, case_text=text) == ["java spring boot", "c++", "c#", "node.js", "ai"]


def test_short_skill_requires_uppercase():
    text = "ai là người phù hợp"
    assert find_terms(text, {"ai"}, case_text=text) == []


def test_heading_variants():
    assert heading_of("KINH NGHIỆM LÀM VIỆC")[0] == "experience"
    assert heading_of("H Ọ C V Ấ N")[0] == "education"
    assert heading_of("HỌC VẤN Đại học Đại Nam") == ("education", "Đại học Đại Nam")
    assert heading_of("Kỹ năng giao tiếp tốt với khách hàng") is None  # câu thường, không phải tiêu đề


def test_date_ranges_formats():
    ref = (2026, 12)
    assert union_months(date_ranges("01/2026 – 30/04/2026", ref)) == 4
    assert union_months(date_ranges("T1/2026 - Hiện tại", ref)) == 12
    assert union_months(date_ranges("2023 - 2024", ref)) == 24
    # khoảng chồng nhau chỉ tính một lần
    assert union_months(date_ranges("01/2025 - 06/2025\n03/2025 - 08/2025", ref)) == 8


def test_unspace():
    assert unspace("M Ụ C T I Ê U") == "MỤCTIÊU"
    assert unspace("Java Developer") == "Java Developer"


def test_short_skill_lowercase_only_as_list_item():
    terms = {"crm", "seo", "excel"}
    skills = "crm\nexcel, seo\nchăm sóc khách hàng qua crm"
    # 'crm', 'seo' đứng riêng một mục -> nhận; trong câu thường thì không
    assert find_terms(skills, terms, case_text=skills, list_ok=True) == ["crm", "excel", "seo"]
    assert find_terms("dùng crm hằng ngày", {"crm"}, case_text="dùng crm hằng ngày", list_ok=True) == []
    assert find_terms(skills, terms, case_text=skills) == ["excel"]


def test_canonical_spelling():
    from collections import Counter
    from tdai.parser import _canonical
    c = _canonical(Counter({"tiếng anh giao tiếp": 30, "tiếng anh: giao tiếp": 4, "excel": 9}))
    assert set(c) == {"tiếng anh giao tiếp", "excel"}


def test_labeled_line_and_glued_headings():
    from tdai.parser import split_sections
    secs = split_sections("KỸ NĂNG CHUYÊN MÔN\nChuyên môn: css, php\nKỹ năng mềm: cẩn thận, đàm phán\n"
                          "KỸ NĂNG CHUYÊN MÔN KỸ NĂNG MỀM\ntrung thực", nested=True)
    assert secs["skills"] == "css, php"
    assert secs["soft"] == "cẩn thận, đàm phán\ntrung thực"


def test_term_does_not_cross_list_separator():
    terms = {"giao tiếp", "làm việc nhóm", "giao tiếp, làm việc nhóm"}
    text = "giao tiếp, làm việc nhóm"
    assert find_terms(text, terms) == ["giao tiếp, làm việc nhóm"]  # hành vi cũ
    assert find_terms(text, terms, cross_sep=False) == ["giao tiếp", "làm việc nhóm"]
