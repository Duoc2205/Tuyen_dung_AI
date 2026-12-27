# Schema dữ liệu đã xử lý (data/processed)

Mọi script trong `scripts/data/` ghi ra `data/processed/` theo đúng các schema dưới đây.
`data/` nằm trong `.gitignore`: dữ liệu không được commit, chỉ commit script và tài liệu.

Quy ước chung
- Mã hoá UTF-8, JSONL một bản ghi mỗi dòng (`ensure_ascii=False`), bảng phẳng dùng Parquet (pyarrow) + một file `*_sample.csv` 200 dòng để xem nhanh.
- Seed ngẫu nhiên cố định `42`. Chạy lại script phải ra cùng kết quả.
- `split` ∈ `train | val | test` (tỉ lệ 80/10/10) — riêng CV synthetic có thêm `demo`.
- Danh sách rỗng là `[]`, không phải `null`. Giá trị không biết là `null`.
- Không ghi dữ liệu cá nhân thật (email, SĐT, địa chỉ, họ tên) vào `data/processed/`.

## Bậc học (`education_level`) — enum dùng chung

| giá trị | nghĩa | thứ tự |
|---|---|---|
| `khong_yeu_cau` | không yêu cầu / không rõ | 0 |
| `thcs` | Trung học cơ sở (cấp 2) | 1 |
| `thpt` | Trung học phổ thông (cấp 3) | 2 |
| `trung_cap` | Trung cấp | 3 |
| `cao_dang` | Cao đẳng | 4 |
| `dai_hoc` | Đại học / Cử nhân / Kỹ sư (Bachelor) | 5 |
| `thac_si` | Thạc sĩ (Master, MBA) | 6 |
| `tien_si` | Tiến sĩ (PhD) | 7 |

Hằng số Python dùng chung: `scripts/data/vj_normalize.py::EDU_LEVELS` (list theo thứ tự trên).

## Ngành (`category_vj`) — 16 nhãn của VietJobs (giữ nguyên slug gốc)

`kinh_doanh_bán_hàng_chăm_sóc_khách_hàng`, `sản_xuất_lao_động_phổ_thông_cơ_khí`, `marketing_truyền_thông_quảng_cáo_nội_dung`, `tài_chính_kế_toán_ngân_hàng_bảo_hiểm`, `du_lịch_nhà_hàng_khách_sạn_dịch_vụ`, `thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí`, `nhân_sự_hành_chính_pháp_chế_tư_vấn`, `xây_dựng_kiến_trúc_bất_động_sản`, `công_nghệ_thông_tin_kỹ_thuật_số`, `logistics_vận_tải_chuỗi_cung_ứng`, `kỹ_thuật_điện_điện_tử_viễn_thông`, `giáo_dục_đào_tạo_nghiên_cứu`, `y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học`, `ngôn_ngữ_dịch_thuật`, `nhóm_nghề_khác`, `nông_nghiệp_năng_lượng_môi_trường`.

## 1. JD sạch — `data/processed/vietjobs/jobs_clean.parquet`

| cột | kiểu | ghi chú |
|---|---|---|
| `jd_id` | str | `vj_` + 10 ký tự md5 của `job_title + "\n" + description` đã chuẩn hoá khoảng trắng |
| `job_title` | str | đã strip, chuẩn hoá khoảng trắng |
| `category` | str | nhãn chính (một trong 16 slug) |
| `categories_all` | list[str] | mọi nhãn mà các bản trùng mang (≥1 phần tử) |
| `label_conflict` | bool | `len(categories_all) > 1` |
| `n_duplicates` | int | số dòng gốc gộp vào bản ghi này |
| `location_raw` | str | |
| `provinces` | list[str] | tỉnh/thành sau sáp nhập 2025 (34 đơn vị), chữ thường có dấu, vd `hà nội`, `hồ chí minh` |
| `country` | str | |
| `contract_type` | list[str] | tách theo dấu phẩy |
| `salary_negotiable` | bool | `True` khi gốc là "0.0 triệu"/"Thoả thuận" |
| `salary_min_mil`, `salary_max_mil`, `salary_avg_mil` | float \| null | triệu VND/tháng; null nếu thoả thuận |
| `experience_months` | int | 0 khi "Không yêu cầu" |
| `education_level_min` | str | enum bậc học, suy ra từ `qualifications` + `requirements_text` |
| `qualifications` | list[str] | |
| `technical_skills` | list[str] | đã chuẩn hoá (xem `skills_norm`) |
| `soft_skills` | list[str] | đã chuẩn hoá |
| `languages_required` | list[str] | |
| `benefits` | list[str] | |
| `working_hours` | str \| null | |
| `description` | str | |
| `requirements_text` | str | |
| `split` | str | phân tầng theo `category`, theo cụm trùng lặp (không rò rỉ) |

## 2. CV — `data/processed/cv/<source>.jsonl`

`source` ∈ `livecareer` (EN), `bitfest` (EN), `synthetic_vi` (VI).

```json
{
  "cv_id": "lc_00012345",
  "source": "livecareer",
  "lang": "en",
  "category_src": "INFORMATION-TECHNOLOGY",
  "category_vj": "công_nghệ_thông_tin_kỹ_thuật_số",
  "title": "IT Instructor",
  "summary": "…",
  "technical_skills": ["python", "sql"],
  "soft_skills": ["communication"],
  "languages": ["english"],
  "education": [{"degree": "Bachelor of Science", "level": "dai_hoc", "major": "Computer Science", "institution": null, "year": 2010}],
  "education_level": "dai_hoc",
  "experience": [{"title": "…", "company": null, "start": "2015-01", "end": "2019-06", "months": 54, "bullets": ["…"]}],
  "total_experience_months": 54,
  "certifications": [],
  "raw_text": "…",
  "file_path": "data/raw/kaggle/snehaanbhawal__resume-dataset/data/data/INFORMATION-TECHNOLOGY/12345.pdf",
  "split": "train"
}
```

`file_path` là đường dẫn tương đối từ gốc repo, `null` nếu không có tài liệu.

## 3. Cặp CV–JD — `data/processed/pairs/<name>.csv`

| cột | ghi chú |
|---|---|
| `pair_id` | |
| `cv_id`, `jd_id` | |
| `label` | int 0–3 (graded relevance) — hoặc rỗng nếu chỉ có `score` |
| `score` | float — rỗng nếu không có |
| `label_source` | `synthetic_design` (theo cách sinh), `bitfest_score` (điểm gốc của bộ dữ liệu), `llm_annotation` (gán bằng mô hình ngôn ngữ lớn theo thang dưới; xem `data.md` mục 6), `manual` (người gán) |
| `split` | split của cặp; cặp test chỉ chứa CV và JD thuộc test |

Thang `label`: 3 = rất phù hợp, 2 = phù hợp một phần, 1 = cùng ngành nhưng lệch vị trí/yêu cầu, 0 = không liên quan.
