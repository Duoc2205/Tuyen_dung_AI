# Dữ liệu của đồ án tuyen-dung-ai

Tài liệu này mô tả nguồn dữ liệu, cách xử lý và cách dựng lại. Định dạng cột chi tiết ở [data_schema.md](data_schema.md).
Thư mục `data/` không được commit (xem `.gitignore`); mọi thứ dựng lại được bằng `python scripts/data/run_all.py`.

## 1. Nguồn dữ liệu

| Bộ | Nội dung | License | Dùng cho |
|---|---|---|---|
| **VietJobs** (HF `dinhieufam/VietJobs`) | 48.092 tin tuyển dụng tiếng Việt, 16 ngành, 07–10/2025 | MIT (repo GitHub; kiểm tra lại thẻ license trên HuggingFace trước khi nộp) | JD cho mọi bài toán |
| **LiveCareer** (Kaggle `snehaanbhawal/resume-dataset`) | 2.484 CV tiếng Anh (text + HTML + PDF), 24 ngành | CC0 theo người đăng; nội dung thu thập từ livecareer.com | Phân loại CV, trích xuất từ PDF, demo |
| **Bitfest** (Kaggle `saugataroyarghya/resume-dataset`) | 344 CV × 28 JD, điểm khớp `matched_score` | CC BY-NC 4.0 | Benchmark matching CV–JD |
| **DataTurks** (Kaggle `dataturks/resume-entities-for-ner`) | 220 CV gán nhãn thực thể thủ công | Không rõ → **chỉ đánh giá nội bộ, không phân phối lại** | Đánh giá trích xuất thực thể |
| **CV tiếng Việt giả lập** (tự sinh) | 4.593 CV sinh từ VietJobs | — | Matching tiếng Việt, demo, kiểm thử parser |
| **CV thật xin được** (sinh viên CNTT, Đại học Đại Nam) | 14 CV PDF (10 VI, 4 EN; 1 bản scan đã OCR) của 10 người; 210 cặp CV–JD có nhãn 0–3 | Riêng tư — chỉ dùng trong đồ án, đã ẩn danh | Tập đánh giá thật (`split=test`) cho parser và matching |

CV thật: `scripts/data/ingest_real_cv.py` (đọc + OCR `vie+eng` + ẩn danh: tên, email, SĐT, URL, ngày sinh, MSSV, số nhà; danh sách tên cần che ở `data/private/names.txt`) → `scripts/data/build_real_cv.py` (ghép với nhãn `real_cv/annotations_draft.json`) → `cv/real_vi.jsonl`. File gốc và ánh xạ id nằm trong `data/private/`, **không bao giờ commit**. Nhãn cấu trúc là bộ N5, nhãn cặp là bộ N3 (mục 6); `person_group` gom các CV cùng một người (4 bản của p01) hoặc trùng dự án nhóm (p02). Cặp ghép: `scripts/data/make_real_pairs.py` chọn mỗi CV 15 JD test (8 IT giống nhất theo TF-IDF, 4 IT ngẫu nhiên, 3 ngành khác) → nhãn `real_cv/pair_labels.csv` (`label_source=llm_annotation`) → `pairs/real_vi.csv`: 210 cặp, nhãn {0: 56, 1: 95, 2: 53, 3: 6}. CV từ Canva có dấu thanh rời — ingest chuẩn hóa NFC và bỏ dấu kết hợp thừa trước khi ẩn danh.

### Nguồn việc làm ngoài (mở rộng theo hướng dẫn của GVHD, 28/12/2026)

Hệ thống lấy thêm tin việc làm (toàn thời gian, bán thời gian, freelance) từ bốn trang có **API công khai, không cần khóa**; tin chỉ để ứng viên xem và ứng tuyển **trên trang gốc**, không dùng để huấn luyện mô hình nào.

| Nguồn | API | Điều kiện sử dụng đồ án tuân theo |
|---|---|---|
| **Freelancer.com** | `/api/projects/0.1/projects/active/` (dự án đang mở, tìm theo từ khóa; thêm `countries[]=vn`: dự án của khách ở Việt Nam, có dự án viết tiếng Việt) | Chỉ dự án công khai; mỗi tin dẫn về trang dự án gốc |
| **Jobicy** | `/api/jobs` (tham số `count`, `tag` = tìm theo từ khóa trong tiêu đề và mô tả; chỉ tin đăng trong 7 ngày) | Trang tài liệu API: giới hạn 30 yêu cầu/giây mỗi IP; được lưu, cache, hiển thị lại tin với điều kiện ghi rõ nguồn Jobicy và giữ liên kết ứng tuyển trỏ về trang tin gốc trên Jobicy — hệ thống ghi nguồn kèm liên kết, nút ứng tuyển dùng đúng URL gốc |
| **Himalayas** | `/jobs/api/search` (tham số `country=VN`: chỉ tin tuyển toàn cầu hoặc nhận ứng viên ở Việt Nam; `q`, `page`, 20 tin/trang) | Điều khoản API (mục 113): được hiển thị trên trang của mình không cần xin phép; ghi rõ nguồn Himalayas kèm liên kết; mọi nút ứng tuyển dùng đúng `applicationLink` của API; gỡ tin khi hết hạn (hệ thống lấy `expiryDate` làm hạn nộp, quá hạn tự đóng); không chuyển tin cho bên thứ ba (không xuất feed, không dữ liệu cấu trúc JobPosting). Nguồn cache kết quả tìm kiếm ~4 giờ → hai lượt cách nhau ≥ 2 giờ |
| **Remotive** | `/api/remote-jobs` | Tối đa vài lần gọi mỗi ngày (hệ thống: 1 lần gọi/lượt, cách nhau ≥ 6 giờ); ghi nguồn + liên kết về Remotive; không bắt đăng nhập mới xem được tin; tin Remotive trễ 24 giờ so với trang gốc |

- Trang không có API và chặn truy cập tự động (vd. vlance.vn trả về trang kiểm tra chống bot) **không** được dùng; đồ án không vượt qua cơ chế chống bot. Các trang việc làm, freelance trong nước (vLance, freelancerViet, TopCV, ITviec, JobsGO) chưa có API công khai để đọc tin; Vieclam24h có OpenAPI nhưng dành cho đối tác đã xác minh (cấp khóa, đăng ký IP). Việc freelance của Việt Nam vì vậy lấy qua Freelancer.com (`countries[]=vn`); muốn thêm nguồn trong nước cần thỏa thuận cung cấp dữ liệu với trang đó.
- Lượt đồng bộ (`backend/app/services/sources.py`) chạy theo khung giờ cố định trong ngày (`EXTERNAL_SYNC_HOURS`, mặc định 7h và 19h giờ VN) hoặc khi quản trị bấm "Đồng bộ ngay". Mỗi lượt gồm lượt chung (tin mới nhất) và **hướng 2**: tìm thêm theo từ khóa tổng hợp từ CV đã phân tích (2 nhóm ngành phổ biến nhất + kỹ năng phổ biến, chỉ giữ mục có ở ≥ 2 ứng viên). Không có CV hay thông tin cá nhân nào được gửi ra ngoài, chỉ gửi từ khóa đã tổng hợp; User-Agent chung, không chứa thông tin người dùng.
- Ứng viên tự bấm **"Tìm thêm trên trang khác"** cho một CV (`POST /api/match/external/{cv_id}`): gửi tới Freelancer.com, Jobicy, Himalayas tối đa 3 từ khóa: từ khóa tiếng Anh của nhóm ngành gợi ý top-1 + tên kỹ năng của CV có trong từ điển kỹ năng (học trên JD VietJobs train; kỹ năng tự ghi lạ không gửi); kết quả chỉ hiện tin cùng nhóm ngành với CV. Cách chọn từ khóa và việc lọc được chọn trên CV val (`eval_sources.py` mục 6). Ứng viên xem đúng các từ khóa này trước khi đồng ý; 3 lượt/người/ngày (`EXTERNAL_CV_SEARCH_DAILY`); Remotive không tham gia (giới hạn 4 lần gọi/ngày). Lịch sử lượt tìm (`source_syncs`, trigger `cv`) không lưu từ khóa.
- Chuẩn hóa: bỏ dự án riêng tư/đã xóa/ngôn ngữ khác Anh–Việt (Freelancer có trường ngôn ngữ; Himalayas: tỷ lệ từ chức năng tiếng Anh hoặc chữ riêng của tiếng Việt), tin tình nguyện không trả công; hình thức làm việc theo trường của nguồn; tin không kèm danh sách kỹ năng (Jobicy, Himalayas) thì tìm kỹ năng trong mô tả bằng từ điển của bộ đọc CV. Nhóm ngành: danh mục gốc ánh xạ được (bảng `CATEGORY_MAP`, nhãn N8 ở mục 6) thì dùng, danh mục mơ hồ thì dùng kNN như với CV. Tin không còn thấy ở nguồn quá 3 ngày (tin không có hạn nộp) thì đóng.
- Thực nghiệm: `scripts/eval/eval_sources.py --fetch` lưu một ảnh chụp ở `data/external/` (không commit); `reports/sources.json` chỉ chứa số liệu tổng hợp, không chép nội dung tin.

Trích dẫn VietJobs: Pham-Dinh H., Nguyen Huy H., El-Haj M. *VietJobs: A Vietnamese Job Advertisement Dataset*. LREC 2026.
Bộ Kaggle tải ẩn danh qua `https://www.kaggle.com/api/v1/datasets/download/<owner>/<slug>` (`scripts/data/download_kaggle.py`).

### Các bộ Kaggle đã xem xét nhưng loại

| Bộ | Lý do loại |
|---|---|
| `jillanisofttech/updated-resume-dataset` (962 CV) | Bản sao không ghi nguồn; 83% dòng trùng, chỉ 166 CV khác nhau → độ chính xác ~99% trong các notebook là do rò rỉ |
| `surendra365/recruitement-dataset` | CV 1 câu theo mẫu; nhãn "Best Match" không liên quan nội dung (AUC 0,49) nhưng lệch theo giới tính (61% vs 35%) |
| `amaymishra11/...ats-and-nlp-ready`, `sonalshinde123/...`, `rhythmghai/...200k` | Synthetic theo công thức hoặc nhãn gần như ngẫu nhiên; không có văn bản CV thật |
| `haidermaseeh/resume-dataset` | Nhãn ngành sai ở 7/9 lớp; 36% văn bản trùng |
| `palaksood97/resume-dataset`, `amineipad/resumecv-dataset` | CV thật nhưng chứa thông tin cá nhân không ẩn danh, không rõ sự đồng ý |
| `abneetwats24/resume-named-entity-recognizer` | Chỉ có mô hình spaCy 2, không có dữ liệu |

## 2. Xử lý từng bộ

**VietJobs** (`scripts/data/process_vietjobs.py`, hàm dùng chung ở `scripts/data/vj_normalize.py`)
- Gộp tin trùng theo (tiêu đề, mô tả): 48.092 → **35.440 JD**. 22,7% bản ghi gộp mang nhiều nhãn ngành khác nhau → giữ `categories_all`, chọn nhãn đa số, gắn cờ `label_conflict`.
- Lương "0.0 triệu"/"Thoả thuận" → `salary_negotiable` (10.340 JD), lương số để `null`; giá trị bất thường được gắn cờ, không xoá.
- Kinh nghiệm → số tháng (parse 100%); bậc học tối thiểu suy ra từ yêu cầu (enum 8 bậc).
- Địa điểm → 34 tỉnh/thành sau sáp nhập 2025 (138 JD không xác định được).
- Chuẩn hoá kỹ năng (chữ thường, bỏ tiền tố "thành thạo…", gộp bí danh): 28.613 → 23.473 kỹ năng khác nhau.
- Chia train/val/test 80/10/10 phân tầng theo ngành; các tin có mô tả giống nhau luôn nằm cùng split.

**LiveCareer** (`scripts/data/process_livecareer.py`)
- Parse HTML gốc thành các mục; bỏ 8 CV (2 trùng, 5 gần trùng, 1 quá ngắn) → **2.476 CV**.
- Trích được: chức danh 99%, kinh nghiệm 98% (có ngày 97%), học vấn 99%, kỹ năng 99%.
- Ánh xạ 24 ngành LiveCareer → 16 ngành VietJobs ở `scripts/data/mappings/livecareer_to_vj.json`.
- `livecareer/parse_gold.jsonl`: nhãn chuẩn lấy từ HTML để chấm bộ trích xuất PDF.
- Hạn chế: tiếng Anh, một mẫu trình bày duy nhất; tên công ty và thành phố đã bị che sẵn.

**Bitfest** (`scripts/data/process_bitfest.py`)
- 9.544 dòng thực chất là 344 CV × 28 JD. Bỏ cột `responsibilities` phía CV (trùng 100% với JD → rò rỉ nhãn) và cột địa chỉ.
- Chia theo CV (275/34/35) để không CV nào nằm ở hai split. Thêm `score_rank_in_jd`, `score_z_in_jd` để đánh giá xếp hạng theo từng JD (điểm trung bình mỗi JD lệch 0,49–0,80).
- **165/344 CV (48%) nghi trùng với LiveCareer** → `bitfest/overlap_livecareer.csv`. Loại chúng khỏi tập test khi dùng cả hai bộ.

**DataTurks** (`scripts/data/process_dataturks.py`)
- Sửa offset (end inclusive → exclusive, căn lại 218 span lệch), bỏ span chồng lấn, nhãn rác; bỏ 4 văn bản trùng → **216 văn bản, 3.374 span**.
- Ẩn danh tên, email, URL, SĐT và tính lại offset (đã kiểm tra 0 span lệch).

## 3. CV tiếng Việt giả lập

`scripts/data/synth_cv_vi.py` + `scripts/data/render_cv_docs.py`. **Toàn bộ thông tin cá nhân là bịa** (email `@example.com`, SĐT `0900 000 xxx`, công ty ghép từ danh sách từ trung tính).

- Mỗi ngành tối đa 300 JD "neo"; CV kế thừa split của JD neo → không rò rỉ sang test. 100 CV tách riêng làm split `demo`.
- Ba mức phù hợp, gán ngẫu nhiên, không phụ thuộc giới tính:

| Mức | Số CV | Phủ kỹ năng JD (TB) | Mô tả |
|---|---|---|---|
| strong | 1.843 | 96% | đủ bậc học, kinh nghiệm |
| partial | 1.590 | 25% | thiếu kỹ năng / một bậc học / kinh nghiệm |
| weak | 1.160 | 2% | trái ngành |

- Gạch đầu dòng kinh nghiệm lấy từ mô tả của JD **khác** cùng ngành, không bao giờ lấy từ JD neo.
- 27.558 cặp CV–JD, mỗi CV 6 cặp. Nhãn:
  - JD neo: strong = 3, partial = 2, weak = 1.
  - 2 JD cùng ngành: 2 nếu tiêu đề giống và CV đáp ứng yêu cầu, ngược lại 1.
  - 3 JD khác ngành: 0, trong đó có 1 "hard negative" trùng từ trong tiêu đề.
- **Đây là nhãn yếu theo cách sinh.** Đánh giá cuối cùng nên dùng `pairs/synthetic_vi_manual_sample.csv` (300 cặp, cột `manual_label` theo thang 0–3, bộ N3 ở mục 6; bản gọn: `pairs/synthetic_vi_manual_labels.csv`). Phân bố {0: 95, 1: 47, 2: 67, 3: 91}; so với nhãn sinh: khớp đúng 64%, lệch ≤1 bậc 99,3%, Spearman 0,86 — nhãn sinh hay chấm 1 cho cặp thực tế là 0 (33 cặp) và 2 cho cặp đáng 3 (29 cặp).
- 600 CV (gồm 100 demo) được xuất ra DOCX + PDF với 3 mẫu (classic / sidebar / modern) kèm gold JSON. Đọc ngược bằng `readers.py` phủ 97,5% token; phần thiếu chỉ là tên tiêu đề mục, dấu tiếng Việt giữ nguyên.

## 4. Dùng cho bài toán nào

| Bài toán | Huấn luyện | Đánh giá |
|---|---|---|
| Trích xuất thông tin CV | — | LiveCareer `parse_gold`, DataTurks NER, gold JSON của CV giả lập (DOCX/PDF tiếng Việt) |
| Phân loại ngành CV | LiveCareer (24 hoặc 16 ngành) | LiveCareer test |
| Matching / xếp hạng CV–JD | CV giả lập + VietJobs, Bitfest | Bitfest test (Spearman/NDCG theo JD), CV thật và mẫu 300 cặp (N3) |
| Demo | — | 100 CV `demo` (DOCX/PDF) |

## 5. Cấu trúc thư mục và dựng lại

```
data/raw/kaggle/<owner>__<slug>/   dữ liệu Kaggle gốc (không sửa)
data/jd/VietJobs.csv               VietJobs gốc
data/processed/
  vietjobs/    jobs_clean.parquet, skills_by_category.csv, province_map.csv, *_stats.json
  cv/          livecareer.jsonl, bitfest.jsonl, synthetic_vi.jsonl
  pairs/       bitfest.csv, synthetic_vi.csv, synthetic_vi_manual_sample.csv, synthetic_vi_manual_labels.csv, real_vi.csv
  livecareer/  parse_gold.jsonl     bitfest/ jds.parquet, overlap_livecareer.csv
  ner/         dataturks.jsonl      synthetic_vi/ docs/*.docx|pdf|json, *_stats.json
```

```
pip install -c constraints.txt -r requirements.txt
python scripts/data/run_all.py              # tải → xử lý → sinh CV → xuất DOCX/PDF → kiểm tra
python scripts/data/validate_processed.py   # chỉ kiểm tra schema, tham chiếu chéo, rò rỉ split
```

Mọi script dùng seed 42; chạy lại cho cùng kết quả. Riêng `render_cv_docs.py` cần font Windows (Arial/Times/Tahoma); trên máy khác truyền `--font-dir`.

## Kiểm tra chất lượng (`scripts/data/audit_data.py` -> `reports/data_audit.json`)

- VietJobs: 198/3.542 JD test (5,6%) gần trùng một JD train (TF-IDF cosine >= 0,9, tin đăng lại với lời văn khác). Danh sách ở `vietjobs/test_near_dup_train.csv`; `tdai.data.load_jds()` có cột `near_dup_train`. **Loại các JD này khi chấm phân loại JD.** Ảnh hưởng tới matching nhỏ: 108/2.106 cặp synthetic test và 8/210 cặp real_vi.
- CV synthetic: test không trùng train (0%); CV không chép nguyên câu từ JD neo (trùng 8-gram trung bình 0,18%), tức là không có lối tắt sao chép.
- LiveCareer: 0,4% CV test gần trùng train; 23 CV không trích được kỹ năng; lớp nhỏ nhất có 18 CV train.
- Bitfest: không CV nào nằm ở hai split.
- PII: không còn email hay SĐT nào trong văn bản CV thật, Bitfest và LiveCareer đã xử lý.
- Lớp hiếm: VietJobs test có ngành chỉ 14–25 JD (nông nghiệp, nhóm khác, ngôn ngữ), nên macro-F1 sẽ dao động. Nhãn 3 ở real_vi chỉ có 6 cặp, nên báo cáo nDCG/Spearman thay vì độ chính xác từng nhãn.

## 6. Nguồn nhãn

Các thực nghiệm ở chương 4 dùng chín bộ nhãn, ký hiệu N1–N9. Nguồn của từng bộ được lưu ở cột `label_source` của dữ liệu cặp và trường `label_source` trong `reports/*.json`; các bảng ở `reports/tables.md` dẫn chiếu theo ký hiệu này.

| Ký hiệu | Bộ nhãn | Quy mô | Cách gán | Dùng cho |
|---|---|---|---|---|
| N1 | Mức phù hợp CV–JD theo cách sinh (`synthetic_design`) | 27.558 cặp | Suy ra từ quy tắc sinh CV tổng hợp (mục 3) | Huấn luyện, hiệu chỉnh và đánh giá so khớp trên CV tổng hợp |
| N2 | Điểm khớp Bitfest (`bitfest_score`) | 9.544 cặp | Điểm gốc của bộ dữ liệu | So khớp tiếng Anh |
| N3 | Mức phù hợp CV–JD thang 0–3 (`llm_annotation`) | 210 cặp CV thật, 300 cặp CV tổng hợp | Gán tự động bằng mô hình ngôn ngữ lớn (Claude) theo thang chấm cố định ở `data_schema.md` | Đánh giá so khớp trên CV thật và trên mẫu 300 cặp |
| N4 | Mức phù hợp do người chấm (`manual`) | 100 cặp lấy mẫu phân tầng từ N3 | Một người chấm độc lập, không thấy nhãn N3 (`scripts/eval/label_review.py`) | Kiểm tra chất lượng N3 |
| N5 | Thông tin cấu trúc của CV thật | 14 CV | Bản nháp gán bằng mô hình ngôn ngữ lớn | Đánh giá trích xuất trên CV thật |
| N6 | Đúng/sai của cảnh báo câu chữ phân biệt đối xử | 150 cảnh báo (30 mỗi loại) | Mô hình ngôn ngữ lớn đánh giá theo tiêu chí cố định, căn cứ BLLĐ 2019 Điều 3 khoản 8 | Độ chính xác của bước kiểm tra tin |
| N7 | Câu hỏi kiểm thử chatbot kèm ý định | 200 câu, 8 ý định (dev 96 / test 104) | Câu hỏi và nhãn ý định sinh bằng mô hình ngôn ngữ lớn | Nhận dạng ý định của chatbot chế độ cơ bản (luật chỉnh trên dev; test chỉ để báo cáo) |
| N8 | Nhóm ngành của tin từ trang việc làm ngoài | Các tin của ảnh chụp có danh mục gốc ánh xạ được (`reports/sources.json`) | Danh mục gốc do nguồn gán (Freelancer, Jobicy, Remotive, Himalayas), ánh xạ sang 16 nhóm VietJobs theo bảng cố định `CATEGORY_MAP` (`backend/app/services/sources.py`); danh mục mơ hồ không ánh xạ | Độ chính xác kNN nhóm ngành trên tin ngoài; P@K nhóm ngành của hướng 2 |
| N9 | Câu hỏi huấn luyện chatbot kèm ý định | 204 câu, 8 ý định (`backend/app/data/chat_intents.jsonl`, kèm 96 câu dev của N7) | Câu hỏi và nhãn ý định sinh bằng mô hình ngôn ngữ lớn; đã bỏ câu trùng hoặc gần trùng phần test của N7 | Huấn luyện và chọn cách nhận dạng ý định của chatbot chế độ cơ bản |

**Cơ sở phương pháp.** Dùng mô hình ngôn ngữ lớn để gán nhãn là cách làm phổ biến khi không đủ người chấm: Gilardi và cộng sự (2023) cho thấy chất lượng gán nhãn văn bản của LLM ngang hoặc hơn người gán nhãn qua dịch vụ cộng đồng; Thomas và cộng sự (2024) dùng LLM gán mức liên quan cho đánh giá truy hồi thông tin và đạt độ đồng thuận gần với người chấm. Đồ án giữ hai điều kiện: thang chấm và tiêu chí được cố định trước khi gán; mô hình chỉ sinh nhãn đánh giá và câu hỏi mẫu để huấn luyện bộ nhận dạng ý định (N9), không tham gia chấm điểm trong hệ thống. Tài liệu: mục 4–5 ở `references.md`.

**Kiểm tra và hạn chế.** Đối chiếu N3 với N4 (`reports/human_review.json`, mục "Đối chiếu nhãn người với nhãn tự động" ở `reports/tables.md`) cho độ đồng thuận thấp, chủ yếu vì nhãn người dồn về mức 2–3 (người chấm theo tiêu chí chung "có thể phù hợp"); do đó N4 không dùng làm thước đo xếp hạng và kết quả này được nêu như một hạn chế. N5, N6, N7 chưa được người kiểm tra toàn bộ; N6 xem và sửa được trên `scripts/eval/label_jd_check.py`, sau đó chạy lại `eval_jd_check.py --review`. Các kết quả trên N3, N5, N6, N7 là ước lượng dựa trên nhãn tự động và có thể mang thiên lệch của mô hình gán nhãn. N8 phụ thuộc cách nguồn tự phân loại tin (một dự án Freelancer có thể mang nhiều danh mục; lấy danh mục xuất hiện nhiều nhất) và vào bảng ánh xạ, nên chỉ là nhãn xấp xỉ.
