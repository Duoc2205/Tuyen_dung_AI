"""Trích xuất LLM kèm trích dẫn: kiểm tra phần lọc bằng chứng bằng LLM giả (không gọi API thật)."""
from tdai.extract_llm import SCHEMA, consistency, evidence_ok, extract, _canon

CV = """[NAME]
JAVA DEVELOPER
Kỹ năng: Java, Spring Boot, MySQL • Làm việc nhóm
Kinh nghiệm
03/2023 - nay: Backend Developer tại Công ty ABC
Học vấn: Đại học Bách Khoa, Kỹ sư CNTT (2018 - 2023)
Ngoại ngữ: TOEIC 750"""


def fake(system, user, schema):
    assert schema is SCHEMA and "<cv>" in user and "[NAME]" in user
    return {
        "title": {"value": "Java Developer", "evidence": "JAVA DEVELOPER"},
        "technical_skills": [
            {"value": "Java", "evidence": "Kỹ năng: Java, Spring Boot"},
            {"value": "spring boot", "evidence": "Spring Boot, MySQL"},
            {"value": "docker", "evidence": "Docker, Kubernetes"},          # bịa -> phải bị loại
        ],
        "soft_skills": [{"value": "làm việc nhóm", "evidence": "• Làm việc nhóm"}],
        "languages": [{"value": "English", "evidence": "TOEIC 750"}],
        "education_level": {"value": "dai_hoc", "evidence": "Đại học Bách Khoa, Kỹ sư CNTT"},
        "experience": [
            {"title": "Backend Developer", "start": "2023-03", "end": "present",
             "evidence": "03/2023 - nay: Backend Developer tại Công ty ABC"},
            {"title": "Intern", "start": "2022-01", "end": "2022-06", "evidence": "Thực tập tại XYZ"},  # bịa
        ],
    }


def test_extract_filters_unsupported_values():
    r = extract(CV, fake, ref=(2026, 12))
    assert r["technical_skills"] == ["java", "spring boot"]
    assert r["soft_skills"] == ["làm việc nhóm"] and r["languages"] == ["tiếng anh"]
    assert r["education_level"] == "dai_hoc" and r["title"] == "Java Developer"
    assert r["total_experience_months"] == 46  # 03/2023..12/2026, chỉ khoảng có bằng chứng
    assert {d["field"] for d in r["dropped"]} == {"technical_skills", "experience"}
    assert all(e["evidence"] for v in r["evidence"].values() for e in v)


def test_evidence_matching_rules():
    c = _canon(CV)
    assert evidence_ok("kỹ năng:  JAVA,  spring boot", c)          # khác hoa/thường, khoảng trắng, dấu câu
    assert evidence_ok("JAVA DEVELOPER ... Kỹ năng: Java", c)       # lược bằng '...'
    assert not evidence_ok("Python, Django", c) and not evidence_ok("", c)


def test_consistency():
    a = extract(CV, fake)
    assert consistency(a, a)["technical_skills"] == 1.0 and consistency(a, a)["exp_months_absdiff"] == 0
