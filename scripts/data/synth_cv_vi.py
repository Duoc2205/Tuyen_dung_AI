"""Sinh CV tiếng Việt GIẢ LẬP từ JD VietJobs đã làm sạch, kèm cặp CV–JD có nhãn.

  python scripts/data/synth_cv_vi.py            # đọc data/processed/vietjobs/, ghi data/processed/cv/synthetic_vi.jsonl ...

Mọi thông tin cá nhân (họ tên, email @example.com, SĐT 0900 000 xxx, công ty) là BỊA, không phải người thật.

Cách sinh
- Mỗi ngành lấy tối đa 300 JD "neo" (anchor), CV kế thừa split của JD neo -> CV test chỉ đến từ JD test.
- Mức phù hợp (fit_profile), gán ngẫu nhiên theo seed, KHÔNG phụ thuộc giới tính:
    strong  (~40%): bậc học >= yêu cầu, kinh nghiệm >= yêu cầu, có 70–90% kỹ năng chuyên môn của JD
    partial (~35%): có 30–60% kỹ năng, và/hoặc thiếu một bậc học / thiếu kinh nghiệm
    weak    (~25%): người trái ngành (kỹ năng + kinh nghiệm từ ngành khác), < 25% kỹ năng JD
- Gạch đầu dòng kinh nghiệm lấy từ mô tả của JD KHÁC cùng ngành (không bao giờ lấy JD neo).

Quy tắc nhãn cặp (label_source = synthetic_design)
- JD neo: strong=3, partial=2, weak=1.
- 2 JD cùng ngành, cùng split: 2 nếu tiêu đề giống (Jaccard từ >= 0.5) VÀ CV đáp ứng bậc học + kinh nghiệm; ngược lại 1.
- 3 JD khác ngành, cùng split: 0 (ít nhất 1 "hard negative" có chung từ trong tiêu đề với CV nếu tìm được).
Đây là nhãn yếu theo cách sinh; đánh giá cuối nên dùng mẫu 300 cặp synthetic_vi_manual_sample.csv (nhãn N3, docs/data.md mục 6).
"""
import argparse, json, math, re
from pathlib import Path
import numpy as np
import pandas as pd
from vj_normalize import EDU_LEVELS

SEED = 42
REF_END = (2025, 10)  # dữ liệu VietJobs thu thập 07–10/2025

SURNAMES = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý"]
MIDDLE = {"nam": ["Văn", "Minh", "Đức", "Quang", "Hữu", "Thành", "Công", "Gia"], "nu": ["Thị", "Ngọc", "Thu", "Thanh", "Mai", "Khánh", "Bảo", "Phương"]}
GIVEN = {"nam": ["Anh", "Bình", "Cường", "Dũng", "Hải", "Hiếu", "Hùng", "Khoa", "Long", "Nam", "Phúc", "Quân", "Sơn", "Thắng", "Tuấn", "Việt"],
         "nu": ["Anh", "Chi", "Dung", "Giang", "Hà", "Hạnh", "Hương", "Lan", "Linh", "Mai", "Ngân", "Nhung", "Quỳnh", "Trang", "Vy", "Yến"]}
CO_A = ["Phát Đạt", "Hưng Thịnh", "Minh Khang", "An Phú", "Tân Tiến", "Hòa Bình", "Thái Sơn", "Nam Việt", "Đông Á", "Sao Mai", "Bình Minh", "Trường Thành", "Kim Long", "Hoàng Gia", "Phương Nam", "Việt Tín"]
CO_B = ["Thương mại", "Dịch vụ", "Đầu tư", "Sản xuất", "Công nghệ", "Giải pháp", "Xây dựng", "Truyền thông"]
CO_T = ["Công ty TNHH", "Công ty Cổ phần", "Công ty TNHH MTV"]
SCHOOLS = {
    "dai_hoc": ["Đại học Kinh tế Quốc dân", "Đại học Bách khoa Hà Nội", "Đại học Kinh tế TP.HCM", "Đại học Ngoại thương", "Đại học Công nghiệp Hà Nội",
                "Đại học Sư phạm Kỹ thuật TP.HCM", "Đại học Thương mại", "Đại học Đà Nẵng", "Đại học Cần Thơ", "Học viện Bưu chính Viễn thông",
                "Đại học Văn Lang", "Đại học Tôn Đức Thắng", "Đại học Mở Hà Nội", "Học viện Ngân hàng", "Đại học Y Hà Nội", "Đại học Kiến trúc Hà Nội"],
    "cao_dang": ["Cao đẳng FPT Polytechnic", "Cao đẳng Kinh tế Đối ngoại", "Cao đẳng Kỹ thuật Cao Thắng", "Cao đẳng Công nghệ Thủ Đức", "Cao đẳng Du lịch Hà Nội",
                 "Cao đẳng Y tế Hà Nội", "Cao đẳng Thương mại", "Cao đẳng Kinh tế Kỹ thuật TP.HCM"],
    "trung_cap": ["Trung cấp Kinh tế Kỹ thuật", "Trung cấp Nghề Giao thông Vận tải", "Trung cấp Du lịch và Khách sạn", "Trung cấp Y tế", "Trung cấp Công nghệ và Quản trị"],
    "thpt": ["Trường THPT Nguyễn Trãi", "Trường THPT Lê Quý Đôn", "Trường THPT Trần Phú", "Trường THPT Chu Văn An"],
    "thcs": ["Trường THCS Nguyễn Du", "Trường THCS Lê Lợi"],
}
SCHOOLS["thac_si"] = SCHOOLS["dai_hoc"]; SCHOOLS["tien_si"] = SCHOOLS["dai_hoc"]
# trường chuyên ngành: chỉ chọn cho đúng nhóm ngành (tiền tố slug); trường không có ở đây là đa ngành
SCHOOL_FIELD = {"Đại học Y Hà Nội": ("y_tế",), "Cao đẳng Y tế Hà Nội": ("y_tế",), "Trung cấp Y tế": ("y_tế",),
                "Đại học Kiến trúc Hà Nội": ("xây_dựng", "thiết_kế"), "Cao đẳng Du lịch Hà Nội": ("du_lịch",),
                "Trung cấp Du lịch và Khách sạn": ("du_lịch",), "Học viện Ngân hàng": ("tài_chính",),
                "Trung cấp Nghề Giao thông Vận tải": ("logistics", "sản_xuất"),
                "Đại học Bách khoa Hà Nội": ("công_nghệ", "kỹ_thuật", "sản_xuất", "xây_dựng", "nông_nghiệp"),
                "Cao đẳng Kỹ thuật Cao Thắng": ("kỹ_thuật", "sản_xuất", "công_nghệ"),
                "Học viện Bưu chính Viễn thông": ("công_nghệ", "kỹ_thuật", "marketing")}
DEGREE = {"thcs": "Tốt nghiệp THCS", "thpt": "Tốt nghiệp THPT", "trung_cap": "Trung cấp", "cao_dang": "Cao đẳng", "dai_hoc": "Cử nhân / Kỹ sư", "thac_si": "Thạc sĩ", "tien_si": "Tiến sĩ"}
MAJORS = {
    "kinh_doanh": ["Quản trị kinh doanh", "Kinh doanh thương mại", "Marketing"], "sản_xuất": ["Cơ khí", "Công nghệ chế tạo máy", "Kỹ thuật công nghiệp"],
    "marketing": ["Marketing", "Truyền thông đa phương tiện", "Quan hệ công chúng"], "tài_chính": ["Kế toán", "Tài chính – Ngân hàng", "Kiểm toán"],
    "du_lịch": ["Quản trị khách sạn", "Quản trị dịch vụ du lịch và lữ hành", "Quản trị nhà hàng"], "thiết_kế": ["Thiết kế đồ họa", "Báo chí", "Thiết kế nội thất"],
    "nhân_sự": ["Quản trị nhân lực", "Luật", "Hành chính văn phòng"], "xây_dựng": ["Kỹ thuật xây dựng", "Kiến trúc", "Kinh tế xây dựng"],
    "công_nghệ": ["Công nghệ thông tin", "Khoa học máy tính", "Hệ thống thông tin"], "logistics": ["Logistics và quản lý chuỗi cung ứng", "Kinh tế vận tải", "Kinh doanh quốc tế"],
    "kỹ_thuật": ["Kỹ thuật điện", "Điện tử viễn thông", "Tự động hóa"], "giáo_dục": ["Sư phạm", "Ngôn ngữ Anh", "Giáo dục mầm non"],
    "y_tế": ["Dược học", "Điều dưỡng", "Công nghệ sinh học"], "ngôn_ngữ": ["Ngôn ngữ Anh", "Ngôn ngữ Trung Quốc", "Ngôn ngữ Nhật"],
    "nông_nghiệp": ["Khoa học môi trường", "Nông học", "Kỹ thuật môi trường"], "nhóm_nghề": ["Quản trị kinh doanh", "Kinh tế", "Luật"],
}
SUMMARY = [
    "Mong muốn được làm việc ở vị trí {title}, phát huy kinh nghiệm {exp} và kỹ năng {sk} để đóng góp vào sự phát triển của công ty.",
    "Ứng viên có {exp} trong lĩnh vực {field}, thành thạo {sk}. Mục tiêu trong 2 năm tới là trở thành nhân sự nòng cốt ở vị trí {title}.",
    "Tôi là người {soft}, có {exp} làm việc liên quan đến {field}. Mong muốn tìm kiếm môi trường chuyên nghiệp để phát triển ở vị trí {title}.",
    "Định hướng phát triển lâu dài trong ngành {field}. Sẵn sàng học hỏi, {soft}, có thể sử dụng {sk}.",
    "Với {exp}, tôi mong muốn ứng tuyển vị trí {title} để áp dụng kiến thức về {sk} và nâng cao chuyên môn.",
    "Mục tiêu ngắn hạn: hoàn thành tốt công việc {title}. Mục tiêu dài hạn: trở thành trưởng nhóm trong lĩnh vực {field}.",
    "Có nền tảng {field}, {soft}. Mong muốn gắn bó lâu dài và phát triển năng lực {sk} tại vị trí {title}.",
    "Đang tìm kiếm cơ hội ở vị trí {title}; thế mạnh: {sk}; tính cách: {soft}.",
]
HEAD = {"info": ["THÔNG TIN CÁ NHÂN", "THÔNG TIN LIÊN HỆ"], "obj": ["MỤC TIÊU NGHỀ NGHIỆP", "GIỚI THIỆU BẢN THÂN"],
        "exp": ["KINH NGHIỆM LÀM VIỆC", "QUÁ TRÌNH CÔNG TÁC"], "edu": ["HỌC VẤN", "TRÌNH ĐỘ HỌC VẤN"], "skill": ["KỸ NĂNG", "KỸ NĂNG CHUYÊN MÔN"],
        "cert": ["CHỨNG CHỈ"], "lang": ["NGOẠI NGỮ"]}


def words(s):
    return set(re.findall(r"\w+", str(s).lower()))


def jacc(a, b):
    a, b = words(a), words(b)
    return len(a & b) / max(1, len(a | b))


def clean_title(t):
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", str(t))
    t = re.split(r"\s[-–|]\s|\s+tại\s+|\s+lương\s+|\s+thu nhập\s+", t, flags=re.I)[0]
    return re.sub(r"\s+", " ", t).strip(" -–,") or str(t)


def fmt_months(m):
    y, mo = divmod(int(m), 12)
    return (f"{y} năm" if y else "") + (f" {mo} tháng" if mo else "") or "chưa có kinh nghiệm"


def bullets_of(desc):
    out = []
    for ln in str(desc).split("\n"):
        ln = ln.strip(" -•*+–\t")
        if 25 <= len(ln) <= 180 and not re.search(r"lương|thu nhập|phúc lợi|liên hệ|@|http", ln, re.I):
            out.append(ln)
    return out


class Gen:
    def __init__(s, jobs, skills):
        s.rng = np.random.default_rng(SEED)
        s.jobs = jobs
        s.cats = sorted(jobs.category.unique())
        s.top_skills = {c: g.sort_values("count", ascending=False).skill.head(80).tolist() for c, g in skills.groupby("category")}
        s.soft_pool = {c: pd.Series([x for l in g.soft_skills for x in l]).value_counts().head(40).index.tolist() for c, g in jobs.groupby("category")}
        s.by_cat = {c: g for c, g in jobs.groupby("category")}
        # (jd_id, tiêu đề, các gạch đầu dòng) theo ngành, tính một lần
        s.bullet_pool = {c: [(r.jd_id, clean_title(r.job_title), bullets_of(r.description)) for r in g.itertuples()] for c, g in s.by_cat.items()}

    def pick(s, seq, k=1):
        seq = list(seq)
        if not seq: return []
        idx = s.rng.choice(len(seq), size=min(k, len(seq)), replace=False)
        return [seq[i] for i in idx]

    def school(s, lvl, cat):
        ok = [x for x in SCHOOLS.get(lvl, SCHOOLS["thpt"]) if x not in SCHOOL_FIELD or cat.startswith(SCHOOL_FIELD[x])]
        return s.pick(ok)[0]

    def major(s, cat):
        key = next((k for k in MAJORS if cat.startswith(k)), "nhóm_nghề")
        return s.pick(MAJORS[key])[0]

    def experience(s, total, cat, title, anchor_id):
        if total <= 0:
            return []
        n = int(min(4, max(1, round(total / 30) + s.rng.integers(0, 2))))
        cuts = sorted(s.rng.choice(np.arange(1, total), size=n - 1, replace=False).tolist()) if n > 1 and total > n else []
        parts = [b - a for a, b in zip([0] + cuts, cuts + [total])]
        pool = s.bullet_pool[cat]
        y, m = REF_END
        cur = y * 12 + (m - 1) - int(s.rng.integers(0, 4))  # kết thúc gần đây
        exps = []
        for i, months in enumerate(parts):
            end, start = cur, cur - months + 1
            src = [p for p in s.pick(pool, 5) if p[0] != anchor_id][:4]
            bl = [b for p in src for b in p[2]]
            t = title if i == 0 else src[0][1]
            if i > 0 and s.rng.random() < 0.5:
                t = re.sub(r"^(trưởng nhóm|trưởng phòng|quản lý|giám sát)\s*", "Nhân viên ", t, flags=re.I)
            exps.append({"title": t, "company": f"{s.pick(CO_T)[0]} {s.pick(CO_B)[0]} {s.pick(CO_A)[0]}",
                         "start": f"{start // 12}-{start % 12 + 1:02d}", "end": f"{end // 12}-{end % 12 + 1:02d}",
                         "months": months, "bullets": s.pick(bl, int(s.rng.integers(2, 5)))})
            cur = start - 1 - int(s.rng.integers(0, 3))
        return exps

    def make(s, i, jd, profile):
        rng = s.rng
        cat = jd.category
        req_edu = EDU_LEVELS.index(jd.education_level_min)
        req_exp = int(jd.experience_months)
        jd_sk = list(jd.technical_skills)
        work_cat, title = cat, clean_title(jd.job_title)
        if profile == "strong":
            cov, edu = rng.uniform(0.7, 0.9), max(req_edu, 2) + int(rng.random() < 0.3)
            exp = req_exp + int(rng.integers(0, 25))
        elif profile == "partial":
            cov = rng.uniform(0.3, 0.6)
            edu = max(2, req_edu - int(rng.random() < 0.5))
            exp = max(0, req_exp - int(rng.choice([0, 6, 12]))) if req_exp else int(rng.integers(0, 13))
        else:
            cov = rng.uniform(0, 0.25)
            edu = max(2, req_edu - int(rng.integers(0, 3)))
            work_cat = s.pick([c for c in s.cats if c != cat])[0]
            other = s.by_cat[work_cat].sample(1, random_state=int(rng.integers(1e9))).iloc[0]
            title = clean_title(other.job_title)
            exp = int(rng.integers(0, 49))
        edu = int(min(edu, 7))
        k = math.ceil(cov * len(jd_sk)) if profile == "strong" else math.floor(cov * len(jd_sk))
        own = s.pick(jd_sk, k) if jd_sk else []
        extra = [x for x in s.pick(s.top_skills.get(work_cat, []), int(rng.integers(2, 6))) if x not in own]
        tech = own + extra
        soft = s.pick(s.soft_pool.get(work_cat, []), int(rng.integers(3, 6)))
        gender = "nam" if rng.random() < 0.5 else "nu"
        name = f"{s.pick(SURNAMES)[0]} {s.pick(MIDDLE[gender])[0]} {s.pick(GIVEN[gender])[0]}"
        lvl = EDU_LEVELS[edu]
        end_year = REF_END[0] - math.ceil(exp / 12) - int(rng.integers(0, 2))
        education = [{"degree": DEGREE.get(lvl, lvl), "level": lvl, "major": None if edu <= 2 else s.major(work_cat),
                      "institution": s.school(lvl, work_cat), "year": end_year}]
        experience = s.experience(exp, work_cat, title, jd.jd_id)
        certs, langs = [], []
        if rng.random() < 0.35:
            langs.append(s.pick(["Tiếng Anh – TOEIC 550", "Tiếng Anh – TOEIC 650", "Tiếng Anh – IELTS 6.0", "Tiếng Anh giao tiếp cơ bản"])[0])
        if any("tiếng" in x for x in jd.languages_required) and profile == "strong":
            langs.append(str(jd.languages_required[0]).capitalize() + " – giao tiếp tốt")
        if rng.random() < 0.3:
            certs.append("Chứng chỉ tin học MOS (Word, Excel)")
        if cat.startswith("tài_chính") and profile == "strong" and rng.random() < 0.3:
            certs.append("Chứng chỉ Kế toán trưởng")
        city = s.pick([p for l in s.by_cat[cat].provinces.head(200) for p in l] or ["hà nội"])[0].title()
        contact = {"name": name, "gender": gender, "email": f"ungvien{i:05d}@example.com",
                   "phone": f"0900 000 {i % 1000:03d}", "city": city, "birth_year": end_year - (22 if edu >= 5 else 19)}
        summary = s.pick(SUMMARY)[0].format(title=title, exp=fmt_months(exp), sk=", ".join(tech[:3]) or "tin học văn phòng",
                                            field=s.major(work_cat).lower(), soft=", ".join(soft[:2]) or "chăm chỉ")
        cv = {"cv_id": f"vi_{i:05d}", "source": "synthetic_vi", "lang": "vi", "category_src": work_cat, "category_vj": work_cat,
              "title": title, "summary": summary, "technical_skills": tech, "soft_skills": soft, "languages": langs,
              "education": education, "education_level": lvl, "experience": experience,
              "total_experience_months": sum(e["months"] for e in experience), "certifications": certs,
              "raw_text": "", "file_path": None, "split": jd.split,
              "fit_profile": profile, "anchor_jd_id": jd.jd_id, "skill_coverage": round(len(own) / len(jd_sk), 3) if jd_sk else None,
              "contact": contact}
        cv["raw_text"] = s.render_text(cv)
        return cv

    def render_text(s, cv):
        h = lambda k: s.pick(HEAD[k])[0]
        c = cv["contact"]
        L = [c["name"].upper(), cv["title"], "", h("info"), f"Email: {c['email']}", f"Điện thoại: {c['phone']}",
             f"Năm sinh: {c['birth_year']}", f"Nơi ở: {c['city']}", "", h("obj"), cv["summary"], "", h("exp")]
        for e in cv["experience"]:
            L += [f"{e['start'][5:]}/{e['start'][:4]} – {e['end'][5:]}/{e['end'][:4]} | {e['company']}", e["title"]] + [f"- {b}" for b in e["bullets"]] + [""]
        if not cv["experience"]:
            L += ["Chưa có kinh nghiệm chính thức.", ""]
        L.append(h("edu"))
        for ed in cv["education"]:
            L.append(f"{ed['year']} | {ed['institution']} | {ed['degree']}" + (f" – {ed['major']}" if ed["major"] else ""))
        L += ["", h("skill"), "Chuyên môn: " + ", ".join(cv["technical_skills"]), "Kỹ năng mềm: " + ", ".join(cv["soft_skills"])]
        if cv["certifications"]:
            L += ["", h("cert")] + [f"- {x}" for x in cv["certifications"]]
        if cv["languages"]:
            L += ["", h("lang")] + [f"- {x}" for x in cv["languages"]]
        return "\n".join(L)


def meets(cv, jd):
    return EDU_LEVELS.index(cv["education_level"]) >= EDU_LEVELS.index(jd.education_level_min) and cv["total_experience_months"] >= jd.experience_months


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", default="data/processed/vietjobs/jobs_clean.parquet")
    ap.add_argument("--skills", default="data/processed/vietjobs/skills_by_category.csv")
    ap.add_argument("--per-cat", type=int, default=300)
    ap.add_argument("--n-demo", type=int, default=100)
    a = ap.parse_args()
    jobs = pd.read_parquet(a.jobs)
    jobs = jobs[jobs.description.str.len() > 50].reset_index(drop=True)
    g = Gen(jobs, pd.read_csv(a.skills))
    anchors = pd.concat([grp.sample(min(a.per_cat, len(grp)), random_state=SEED) for _, grp in jobs.groupby("category")]).reset_index(drop=True)
    profiles = g.rng.choice(["strong", "partial", "weak"], size=len(anchors), p=[0.4, 0.35, 0.25])
    cvs = [g.make(i, jd, p) for i, (jd, p) in enumerate(zip(anchors.itertuples(), profiles))]
    # demo: lấy từ test, tách hẳn khỏi tập test
    test_idx = [i for i, c in enumerate(cvs) if c["split"] == "test"]
    for i in g.pick(test_idx, a.n_demo):
        cvs[i]["split"] = "demo"

    jd_by_id = jobs.set_index("jd_id")
    title_words = jobs.job_title.map(words).tolist()
    cell = {k: v.index.to_numpy() for k, v in jobs.groupby(["split", "category"])}  # (split, ngành) -> chỉ số dòng
    pairs = []
    for cv in cvs:
        jd = jd_by_id.loc[cv["anchor_jd_id"]]
        jsplit = "test" if cv["split"] == "demo" else cv["split"]
        same = [j for j in cell.get((jsplit, jd.category), []) if jobs.jd_id.iat[j] != cv["anchor_jd_id"]]
        other = np.concatenate([v for (sp, c), v in cell.items() if sp == jsplit and c != jd.category])
        rows = [(cv["anchor_jd_id"], {"strong": 3, "partial": 2, "weak": 1}[cv["fit_profile"]])]
        for j in g.pick(same, 2):
            r = jobs.iloc[j]
            rows.append((r.jd_id, 2 if jacc(r.job_title, cv["title"]) >= 0.5 and meets(cv, r) else 1))
        tw = {w for w in words(cv["title"]) if len(w) > 3}
        cand = g.rng.choice(other, size=min(3000, len(other)), replace=False)
        hard = [j for j in cand if tw & title_words[j]][:1]
        negs = hard + [j for j in cand[:20] if j not in hard][: 3 - len(hard)]
        rows += [(jobs.jd_id.iat[j], 0) for j in negs]
        for jid, lab in rows:
            pairs.append({"pair_id": f"{cv['cv_id']}__{jid}", "cv_id": cv["cv_id"], "jd_id": jid, "label": lab, "score": None,
                          "label_source": "synthetic_design", "split": cv["split"]})
    pairs = pd.DataFrame(pairs).drop_duplicates("pair_id")

    for d in ["data/processed/cv", "data/processed/pairs", "data/processed/synthetic_vi"]:
        Path(d).mkdir(parents=True, exist_ok=True)
    with open("data/processed/cv/synthetic_vi.jsonl", "w", encoding="utf-8") as f:
        for cv in cvs:
            f.write(json.dumps(cv, ensure_ascii=False) + "\n")
    pairs.to_csv("data/processed/pairs/synthetic_vi.csv", index=False, encoding="utf-8")

    # mẫu để gán nhãn tay: 300 cặp phân tầng theo nhãn
    cvd = {c["cv_id"]: c for c in cvs}
    pool = pairs[pairs.split != "demo"]
    samp = pd.concat([x.sample(min(75, len(x)), random_state=SEED) for _, x in pool.groupby("label")])
    samp = samp.assign(cv_title=samp.cv_id.map(lambda k: cvd[k]["title"]),
                       cv_skills=samp.cv_id.map(lambda k: ", ".join(cvd[k]["technical_skills"])),
                       cv_edu=samp.cv_id.map(lambda k: cvd[k]["education_level"]),
                       cv_exp_months=samp.cv_id.map(lambda k: cvd[k]["total_experience_months"]),
                       jd_title=samp.jd_id.map(jd_by_id.job_title), jd_category=samp.jd_id.map(jd_by_id.category),
                       jd_requirements=samp.jd_id.map(jd_by_id.requirements_text), manual_label="")
    samp.drop(columns=["label"]).sample(frac=1, random_state=SEED).to_csv("data/processed/pairs/synthetic_vi_manual_sample.csv", index=False, encoding="utf-8-sig")

    df = pd.DataFrame(cvs)
    stats = {"n_cv": len(df), "n_pairs": len(pairs), "by_split": df.split.value_counts().to_dict(),
             "by_profile": df.fit_profile.value_counts().to_dict(),
             "skill_coverage_mean_by_profile": df.groupby("fit_profile").skill_coverage.mean().round(3).to_dict(),
             "gender_by_profile": pd.crosstab(df.fit_profile, df.contact.map(lambda c: c["gender"])).to_dict(),
             "pair_labels": pairs.label.value_counts().sort_index().to_dict(),
             "pair_label_by_split": pd.crosstab(pairs.split, pairs.label).to_dict(),
             "by_category_anchor": anchors.category.value_counts().to_dict()}
    Path("data/processed/synthetic_vi/synthetic_vi_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, default=str)[:1500])


if __name__ == "__main__":
    main()
