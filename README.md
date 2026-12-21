# tuyen-dung-ai — Hệ thống tuyển dụng ứng dụng AI cho thị trường Việt Nam

Đồ án tốt nghiệp: trích xuất thông tin CV (parsing), phân loại ngành nghề CV và ghép CV–JD (matching).

## Cấu trúc

```
src/tdai/          thư viện lõi: nạp dữ liệu (data.py), thước đo (metrics.py), baseline (baseline.py)
scripts/data/      pipeline dữ liệu: tải Kaggle, xử lý VietJobs/LiveCareer/Bitfest/DataTurks,
                   sinh CV tiếng Việt, nạp + ẩn danh CV thật, kiểm tra (validate_processed.py)
scripts/eval/      chấm mô hình trên các tập đánh giá -> reports/
backend/           API FastAPI (làm sau khi có mô hình)
frontend/          giao diện demo React + Vite (làm sau khi có mô hình)
notebooks/         EDA, thử nghiệm
tests/             pytest
reports/           kết quả đánh giá (JSON, hình) dùng cho báo cáo
docs/              design.md + diagrams/ (thiết kế, sơ đồ draw.io), data.md (thẻ dữ liệu), data_schema.md (hợp đồng schema)
data/              dữ liệu (không commit); data/private/ chứa CV thật — tuyệt đối không chia sẻ
```

## Cài đặt

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
```
OCR CV scan cần Tesseract với gói ngôn ngữ `vie` + `eng`.

## Chạy

```bash
python -X utf8 scripts/data/run_all.py            # dựng lại toàn bộ data/processed (xem docs/data.md)
python -X utf8 scripts/data/validate_processed.py # kiểm tra schema, split, rò rỉ
python -X utf8 scripts/eval/eval_baselines.py     # baseline -> reports/baselines.json
python -m pytest                                  # test
```

### Hệ thống web

```bash
cp .env.example .env    # hoặc tự tạo: ADMIN_EMAIL, ADMIN_PASSWORD, JWT_SECRET, ANTHROPIC_API_KEY (tùy chọn)
docker compose up -d --build                                                   # db + backend + frontend -> http://localhost
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build  # VPS (HTTPS) — xem docs/deploy.md
docker compose exec backend python -X utf8 backend/scripts/seed_vietjobs.py --split all --embed   # nạp 35.440 tin VietJobs + vector
```
Dev không dùng Docker cho backend/frontend: `docker compose up -d db`, rồi
`uvicorn app.main:asgi --app-dir backend --port 8000` và `cd frontend && npm run dev` (http://localhost:5173).
Không có `ANTHROPIC_API_KEY`: CV được phân tích bằng bộ quy tắc, chatbot báo tạm thời không khả dụng.

Kiểm thử: `pytest` (đơn vị + tích hợp API), `cd frontend && npx playwright test` (e2e),
`locust -f tests/load/locustfile.py` (hiệu năng, cài bằng `pip install -r requirements-dev.txt`).
Kịch bản kiểm thử chức năng 3 phân hệ (21 TC + 2 luồng chính + 3 e2e, hiện 26/26 đạt): `scripts/eval/eval_functional.py --e2e` -> [reports/functional.md](reports/functional.md).
Kiểm thử e2e/Locust tạo tài khoản `@example.com`; trước khi demo dọn bằng `backend/scripts/cleanup_test_data.py --apply`.
Dữ liệu demo (tài khoản hư cấu cho 3 phân hệ): `backend/scripts/seed_demo.py` — kịch bản trình bày ở `docs/demo.md`.
Bảng số liệu chương 4: `scripts/eval/make_tables.py` -> `reports/tables.md`; ảnh giao diện: `docs/screenshots/` (`frontend/scripts/screenshots.mjs`).

## Baseline hiện tại (`reports/baselines.json`)

| Tập | Mô hình | nDCG@3 | MRR | Spearman |
|---|---|---|---|---|
| synthetic_vi/test (351 CV) | rule | 0.726 | 0.675 | 0.394 |
| synthetic_vi/test | gbdt | 0.810 | 0.773 | 0.550 |
| real_vi (14 CV thật × 15 JD) | rule | 0.788 | 0.836 | 0.623 |
| real_vi | gbdt (học từ synthetic) | 0.762 | 0.762 | 0.585 |
| bitfest/test (EN, 28 JD) | rule | 0.621 | 0.866 | 0.119 |
| bitfest/test | gbdt | 0.719 | 0.878 | 0.227 |

Spearman toàn cục trên 300 cặp gán tay (synthetic_vi/manual): rule 0.687.
Phân loại ngành (TF-IDF + LinearSVC): synthetic_vi macro-F1 0.990 (dễ vì sinh từ JD cùng ngành), LiveCareer macro-F1 0.657.


## So khớp CV–JD (`reports/matching.json`, `scripts/eval/eval_matching.py`)

nDCG@3 / P@3 / Spearman (nhãn do LLM gán, xem `docs/data.md`):

| Phương pháp | synthetic_vi/test | real_vi (CV thật) | bitfest/test (EN) |
|---|---|---|---|
| keyword (độ phủ kỹ năng) | .694 / .266 / .433 | .684 / .571 / .545 | .595 / .738 / −.014 |
| TF-IDF | .785 / .269 / .511 | .774 / .524 / .676 | .767 / .881 / .311 |
| BM25 | .783 / .270 / .492 | .787 / .619 / .661 | .763 / .845 / .312 |
| Sentence Transformers (e5-small) | .802 / .271 / .550 | **.839 / .691 / .764** | **.818 / .917** / .330 |
| Kết hợp BM25 + ST (α=0.5) | .807 / .271 / .552 | .812 / .667 / .760 | .800 / .893 / **.370** |
| GBDT trên toàn bộ đặc trưng | **.823 / .270 / .586** | .755 / .548 / .694 | .743 / .821 / .299 |

Nhận xét: mọi phương pháp ngữ nghĩa đều hơn lọc từ khóa. GBDT tốt nhất trên dữ liệu cùng phân phối với tập học (synthetic) nhưng tụt trên CV thật → quá khớp với dữ liệu tổng hợp; ST/kết hợp ổn định hơn nên hệ thống dùng điểm kết hợp có trọng số giải thích được (`backend/app/services/scoring.py`).


## Bộ chấm điểm của hệ thống (`reports/scoring.json`, `scripts/eval/tune_scoring.py`)

Hàm `tdai.scoring.score_cv_job` mà backend dùng: trung bình có trọng số của kỹ năng, ngữ nghĩa, học vấn, kinh nghiệm.
Mốc co giãn cosine lấy từ train, trọng số dò lưới trên val; test và CV thật không dùng để chọn tham số.

| Cấu hình | synthetic_vi/test nDCG@3 / P@3 | real_vi nDCG@3 / P@3 | manual Spearman |
|---|---|---|---|
| Lọc từ khóa | 0.698 / 0.270 | 0.740 / 0.595 | 0.644 |
| Trọng số đặt tay 0.4/0.3/0.15/0.15 | 0.722 / 0.255 | 0.650 / 0.571 | 0.691 |
| **Đã hiệu chỉnh 0.1/0.7/0.1/0.1** (đang dùng) | 0.799 / 0.271 | 0.848 / 0.714 | 0.866 |

Trọng số đặt tay còn kém lọc từ khóa trên CV thật; sau hiệu chỉnh bộ chấm điểm vượt lọc từ khóa theo nDCG@3 và Spearman trên mọi tập (P@3 trên synthetic gần như bằng nhau vì mỗi CV chỉ có ít tin phù hợp), đạt yêu cầu của đề cương. Nhãn do LLM gán — xem `docs/data.md`.

## Thời gian phân tích CV (`reports/latency.json`, `scripts/eval/eval_latency.py`)

30 CV tổng hợp mỗi định dạng, CPU (không GPU); trung vị mili-giây mỗi bước, chưa gồm trích xuất LLM:

| Định dạng | Đọc file | Ẩn danh | Trích xuất (quy tắc) | Embedding | Nhóm ngành (kNN 28k tin) | Tổng (p50 / p95) |
|---|---|---|---|---|---|---|
| PDF | 63 | 1 | 2 | 131 | 3 | 218 / 297 |
| DOCX | 27 | 1 | 2 | 129 | 3 | 159 / 230 |
| Ảnh scan (OCR Tesseract) | 1 704 | 1 | 2 | 134 | 3 | 1 842 / 2 781 |

Khởi động một lần (nạp mô hình, từ điển): khoảng 16 giây. Phân tích chạy nền và báo kết quả qua Socket.IO, nên người dùng không phải chờ trên trang.

## Kiểm thử tải (`reports/load/locust_stats.csv`, `tests/load/locustfile.py`)

Bản Docker Compose trên máy dev (CPU, 35.440 tin trong CSDL), 50 người dùng đồng thời (tăng 5 người/giây), 2 phút:
3 140 yêu cầu, **0 lỗi**, trung vị 29 ms, p95 350 ms, khoảng 26,4 yêu cầu/giây.
Ba nhóm người dùng tự tạo dữ liệu: khách duyệt tin (4 phần), ứng viên tự đăng ký + tải CV DOCX rồi dùng gợi ý (2 phần),
nhà tuyển dụng kiểm tra tin nháp (1 phần). Dọn dữ liệu sau khi đo: `backend/scripts/cleanup_test_data.py --apply`.

| API | Số yêu cầu | Trung vị (ms) | p95 (ms) | Lớn nhất (ms) |
|---|---|---|---|---|
| Tìm tin tuyển dụng `/api/jobs?q` | 777 | 66 | 150 | 428 |
| Chi tiết tin `/api/jobs/{id}` | 454 | 8 | 32 | 265 |
| Việc tương tự `/api/jobs/{id}/similar` (pgvector) | 454 | 220 | 370 | 537 |
| Gợi ý việc làm `/api/match/jobs` (pgvector + chấm điểm) | 212 | 140 | 250 | 509 |
| Kỹ năng nên bổ sung `/api/match/skill-gains` (chấm lại 8 phương án) | 65 | 470 | 730 | 987 |
| Kiểm tra tin trước khi đăng `/api/jobs/check` | 69 | 350 | 590 | 951 |
| Thị trường việc làm, trang chủ, danh mục (có bộ đệm) | 522 | 5–6 | 14–24 | 643 |
| Ứng tuyển, đơn của tôi, thông báo, tổng quan NTD | 489 | 8–21 | 21–67 | 89 |
| **CV DOCX: tải lên -> phân tích xong** (đọc, ẩn danh, trích xuất, embedding, nhóm ngành) | 14 | 1 098 | 1 098 | 1 098 |
| Đăng nhập / đăng ký (bcrypt) | 42 | 290–350 | 400–530 | 549 |

"Kỹ năng nên bổ sung" trước khi gộp mã hóa 8 phương án vào một lần gọi mô hình: trung vị 1 300 ms, p95 3 700 ms (cùng kịch bản).

## Tách từ tiếng Việt cho BM25 (`reports/tokenizer.json`, `scripts/eval/eval_tokenizer.py`)

Chỉ mục BM25 dựng trên 1 856 JD của các tập đánh giá (cùng tập cho cả ba cách, để idf so sánh được):

| Cách tách | nDCG@3 BM25 / hybrid (synthetic test) | nDCG@3 BM25 / hybrid (real_vi) | P@1 BM25 (real_vi) | Spearman BM25 / hybrid (manual) | ms/văn bản |
|---|---|---|---|---|---|
| Âm tiết đơn | .763 / .797 | **.816 / .830** | .857 | .745 / .838 | 0,16 |
| Âm tiết + bigram (đang dùng) | .785 / **.809** | .807 / .810 | .857 | **.785 / .838** | 0,13 |
| Tách từ underthesea | **.787 / .809** | .775 / .794 | .714 | .778 / .835 | 68 |

Bigram âm tiết cho kết quả ngang tách từ underthesea trên synthetic, tốt hơn trên CV thật (chỉ 14 CV nên chênh lệch chưa chắc chắn), nhanh hơn khoảng 500 lần -> giữ âm tiết + bigram; underthesea dùng làm đối chứng.

## Gợi ý nhóm ngành (`reports/industry.json`, `scripts/eval/eval_industry.py`)

Top-1 / Top-3 accuracy:

| Phương pháp | synthetic_vi/test (351) | livecareer/test (EN, 248) | real_vi (14, đều IT) |
|---|---|---|---|
| kNN embedding gốc (k=30, sim^4) | .684 / .926 | **.432** / .625 | 1.0 / 1.0 |
| **kNN + hiệu chỉnh cỡ nhóm** (k=50, sim^16, α=0,75 — dùng trong hệ thống) | .781 / .957 | .415 / **.661** | 1.0 / 1.0 |
| kNN embedding + từ khóa TF-IDF (β=0,4) | .823 / .963 | .427 / .593 | .929 / 1.0 |
| TF-IDF + LinearSVC học trên CV synthetic train | **.989 / 1.0** | .052 / .254 | 1.0 / 1.0 |

Tham số kNN dò trên tập val (`scripts/eval/tune_industry.py` -> `reports/industry_tuning.json`, 400 cấu hình), test chỉ đo một lần.
Hiệu chỉnh cỡ nhóm (chia phiếu cho (số JD của nhóm / trung bình)^α) bù việc VietJobs lệch nhóm ~40 lần: trên synthetic_vi
Top-1 tăng 9,7 điểm (KTC95% [5,7; 13,7], McNemar p < 0,001); trên LiveCareer Top-1 giảm 1,6 điểm không có ý nghĩa (p = 0,64) nhưng Top-3 tăng 3,6 điểm.
Bản kết hợp từ khóa nhỉnh hơn ở Top-1 tiếng Việt nhưng kém ở Top-3/tiếng Anh và cần chỉ mục TF-IDF riêng, nên hệ thống dùng bản chỉ embedding (chạy thẳng trên pgvector).

Nhận xét: bộ phân loại học trên CV tổng hợp gần như "thuộc lòng" phân phối synthetic nhưng sụp đổ khi gặp CV khác nguồn/ngôn ngữ; kNN theo JD đã biết không cần CV có nhãn và tổng quát hóa tốt hơn hẳn (Top-3 .625 so với .254 trên LiveCareer). real_vi chỉ có 14 CV cùng một ngành nên chưa đủ để kết luận.
