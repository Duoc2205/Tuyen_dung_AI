# tuyen-dung-ai — Hệ thống tuyển dụng thông minh ứng dụng AI phân tích hồ sơ ứng viên

Đồ án tốt nghiệp (Trường Đại học Đại Nam). Hệ thống web có 3 phân hệ, mỗi vai trò chỉ thấy dữ liệu của mình:

- **Ứng viên**: tải CV (PDF / Word / ảnh scan). Hệ thống ẩn danh CV, trích xuất kỹ năng, kinh nghiệm, học vấn (theo quy tắc;
  bằng LLM kèm câu trích dẫn khi có khóa API), gợi ý việc làm có giải thích, gợi ý nhóm ngành (kNN) và cho thử thêm kỹ năng.
  Ứng viên ứng tuyển, theo dõi hồ sơ (việc cần làm, lịch phỏng vấn, thư mời) và hỏi trợ lý về CV và các việc đã được gợi ý.
- **Nhà tuyển dụng**:
  - đăng tin, có kiểm tra câu chữ phân biệt đối xử;
  - xem ứng viên đã xếp hạng kèm giải thích, ẩn danh tới vòng phỏng vấn;
  - tìm ứng viên tiềm năng (người tự cho phép tìm thấy hồ sơ, bản ẩn danh, xếp bằng thuật toán) và mời ứng tuyển — ứng viên tự quyết định;
  - quy trình tuyển dụng có hướng dẫn: phỏng vấn nhiều vòng, phòng phỏng vấn theo các bước, phiếu đánh giá, thư mời nhận việc,
    từ chối kèm thư;
  - báo cáo tuyển dụng.
- **Quản trị**: người dùng (khóa, cấp mật khẩu tạm, xóa tài khoản theo yêu cầu), tin tuyển dụng, nhóm ngành, thống kê,
  nguồn việc làm ngoài.
- **Việc làm từ trang ngoài**: lấy thêm việc toàn thời gian / bán thời gian / freelance từ Freelancer.com, Jobicy, Remotive, Himalayas
  qua API công khai — theo khung giờ cố định trong ngày, và tự tìm thêm theo từ khóa tổng hợp từ CV (không gửi CV ra ngoài);
  ứng viên cũng tự bấm tìm thêm cho một CV (chỉ gửi tối đa 3 từ khóa — nhóm ngành và tên kỹ năng — xem trước trước khi gửi).
  Mức phù hợp vẫn do thuật toán tính; ứng tuyển trên trang gốc. Bấm một nhóm ngành để mở ra các lĩnh vực con.

Nguyên tắc thiết kế:
- LLM chỉ đọc CV và diễn giải. So khớp, xếp hạng là **thuật toán** trên đặc trưng đã trích xuất (BM25 + Sentence Transformers,
  kỹ năng, kinh nghiệm, học vấn).
- Thông tin cá nhân được che trước khi xử lý và trước khi gửi LLM (NĐ 13/2023/NĐ-CP).
- Hệ thống chỉ **hỗ trợ**, không tự quyết định tuyển hay loại.

Công nghệ: Python 3.12 (sentence-transformers `intfloat/multilingual-e5-small`, BM25, underthesea, scikit-learn), FastAPI +
SQLAlchemy + JWT + python-socketio, PostgreSQL + pgvector, React + TypeScript + Tailwind + shadcn/ui + Recharts, Docker Compose,
pytest / Playwright / Locust, GitHub Actions.

## Cấu trúc

```
src/tdai/          thư viện AI dùng chung: đọc CV, ẩn danh, trích xuất (quy tắc / LLM + trích dẫn), embedding, BM25,
                   chấm điểm, nhóm ngành, thước đo — backend import từ đây
scripts/data/      pipeline dữ liệu (VietJobs, CV Kaggle, CV tổng hợp, CV thật có đồng ý) + kiểm tra
scripts/eval/      thực nghiệm -> reports/*.json; make_tables.py -> reports/tables.md (bảng số liệu chương 4)
backend/app/       FastAPI: routers/ (auth, jobs, cvs, applications, interviews, match, chat, admin, notifications),
                   services/ (cv_pipeline, scoring, recommend, pipeline, report, automation, chat, llm...)
frontend/src/      React: pages/ (candidate, recruiter, interview, reports, admin, chat...), components/, lib/api.ts
tests/             pytest (đơn vị + API, tests/backend cần Postgres), tests/load (Locust); frontend/e2e (Playwright)
docs/              plan.md (đối chiếu đề cương), design.md, diagrams/ (draw.io + PNG), demo.md, deploy.md, data.md,
                   screenshots/ (ảnh giao diện từ dữ liệu demo hư cấu)
reports/           kết quả thực nghiệm và kiểm thử (JSON, CSV, Markdown)
data/              dữ liệu (không commit); data/private/ chứa CV thật — tuyệt đối không chia sẻ
```

## Cài đặt

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -c constraints.txt -r requirements-dev.txt -r backend/requirements.txt   # Windows; constraints.txt khóa phiên bản
.venv/Scripts/python.exe -m pip install -e .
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
Không có `ANTHROPIC_API_KEY`: CV được phân tích bằng bộ quy tắc, trợ lý trả lời ở chế độ cơ bản (từ kết quả thuật toán, không gọi LLM).

Kiểm thử: `pytest` (đơn vị + tích hợp API), `cd frontend && npx playwright test` (e2e),
`locust -f tests/load/locustfile.py` (hiệu năng). CI chạy đủ pytest với PostgreSQL và dữ liệu hư cấu (`tests/fixtures/`).
Kịch bản kiểm thử chức năng 3 phân hệ, gồm bảo mật và ma trận phân quyền: `scripts/eval/eval_functional.py --e2e` ->
[reports/functional.md](reports/functional.md) (hiện 53/53 đạt).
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

Spearman toàn cục trên mẫu 300 cặp (synthetic_vi/manual, nhãn N3): rule 0.687.
Phân loại ngành (TF-IDF + LinearSVC): synthetic_vi macro-F1 0.990 (dễ vì sinh từ JD cùng ngành), LiveCareer macro-F1 0.657.


## So khớp CV–JD (`reports/matching.json`, `scripts/eval/eval_matching.py`)

nDCG@3 / P@3 / Spearman (nguồn nhãn N1–N3: `docs/data.md` mục 6):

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

Trọng số đặt tay còn kém lọc từ khóa trên CV thật; sau hiệu chỉnh bộ chấm điểm vượt lọc từ khóa theo nDCG@3 và Spearman trên mọi tập (P@3 trên synthetic gần như bằng nhau vì mỗi CV chỉ có ít tin phù hợp), đạt yêu cầu của đề cương.

## Thời gian phân tích CV (`reports/latency.json`, `scripts/eval/eval_latency.py`)

30 CV tổng hợp mỗi định dạng, CPU (không GPU); trung vị mili-giây mỗi bước, chưa gồm trích xuất LLM:

| Định dạng | Đọc file | Ẩn danh | Trích xuất (quy tắc) | Embedding | Nhóm ngành (kNN 28k tin) | Tổng (p50 / p95) |
|---|---|---|---|---|---|---|
| PDF | 58 | 1 | 4 | 106 | 2 | 184 / 352 |
| DOCX | 23 | 1 | 3 | 104 | 2 | 138 / 241 |
| Ảnh scan (OCR Tesseract) | 1 415 | 1 | 3 | 96 | 2 | 1 534 / 2 530 |

Khởi động một lần (nạp mô hình, từ điển): khoảng 17 giây. Phân tích chạy nền và báo kết quả qua Socket.IO, nên người dùng không phải chờ trên trang.

## Kiểm thử tải (`reports/load/locust_stats.csv`, `tests/load/locustfile.py`)

Bản Docker Compose trên máy dev (CPU, 36.307 tin đang mở: 35.439 tin VietJobs, 862 tin từ trang ngoài), chạy nóng 30 giây rồi đo
50 người dùng đồng thời (tăng 5 người/giây) trong 2 phút: 3 250 yêu cầu, **0 lỗi**, trung vị 28 ms, p95 320 ms, khoảng 27,2 yêu cầu/giây.
Ba nhóm người dùng tự tạo dữ liệu:
- khách duyệt tin (29 người);
- ứng viên tự đăng ký, tải CV DOCX rồi dùng gợi ý và ứng tuyển (14 người);
- nhà tuyển dụng đăng tin, kiểm tra tin nháp, rồi xử lý hồ sơ mà nhóm ứng viên nộp vào: xếp hạng, chi tiết, lịch sử,
  chuyển "Đang xem xét", hẹn phỏng vấn, lịch phỏng vấn, báo cáo (7 người).

Dọn dữ liệu sau khi đo: `backend/scripts/cleanup_test_data.py --apply`.

| API | Số yêu cầu | Trung vị (ms) | p95 (ms) |
|---|---|---|---|
| Tìm tin tuyển dụng `/api/jobs?q` | 789 | 65 | 140 |
| Chi tiết tin `/api/jobs/{id}` | 490 | 7 | 28 |
| Việc tương tự `/api/jobs/{id}/similar` (pgvector) | 490 | 220 | 350 |
| Gợi ý việc làm `/api/match/jobs` (pgvector + chấm điểm) | 140 | 130 | 200 |
| Gợi ý có lọc: freelance, bán thời gian, việc từ trang ngoài | 69 | 28 | 78 |
| Hỏi chatbot, chế độ cơ bản `/api/chat/{cv_id}` | 57 | 120 | 380 |
| Kỹ năng nên bổ sung `/api/match/skill-gains` (chấm lại 8 phương án) | 33 | 180 | 550 |
| Kiểm tra tin trước khi đăng `/api/jobs/check` | 33 | 360 | 650 |
| Quy trình NTD: xếp hạng, chi tiết, lịch sử, xem xét, hẹn phỏng vấn, lịch, báo cáo | 222 | 8–60 | 18–76 |
| Ứng tuyển, đơn của tôi, thông báo, tin và tổng quan NTD | 302 | 7–56 | 26–89 |
| **CV DOCX: tải lên -> phân tích xong** (đọc, ẩn danh, trích xuất, embedding, nhóm ngành) | 14 | 1 300 | 2 559 |
| Đăng nhập / đăng ký (bcrypt) | 42 | 300–310 | 580–870 |

Lần đo này lộ ra lỗi: tác vụ nền (phân tích CV, tính vector cho tin mới, báo việc cho ứng viên) giữ kết nối CSDL trong lúc
chạy mô hình. Khi 7 tin mới và 14 CV được xử lý cùng lúc, pool kết nối bị cạn và các yêu cầu khác lỗi sau 30 giây. Đã sửa:
- phần nặng chạy ngoài phiên CSDL;
- giới hạn 2 lượt chạy mô hình cùng lúc (`EMBED_CONCURRENCY`);
- pool 10 + 20 kết nối.

Sau khi sửa: 0 lỗi, trung vị 93 ms, p95 960 ms. Lần đo thứ hai cho thấy các API ghi dữ liệu dạng `async def` (ứng tuyển,
phỏng vấn, thư mời, xử lý hàng loạt, tải CV) chạy truy vấn CSDL ngay trên vòng sự kiện, chặn mọi yêu cầu khác. Chuyển chúng
sang hàm đồng bộ (threadpool) và gửi thông báo bằng `BackgroundTasks` đưa về trung vị 26 ms, p95 300 ms.
Lần đo thứ ba (đã có việc làm từ trang ngoài, bảng trên) lộ ra PostgreSQL quét cả bảng khi tìm từ khóa phổ biến ("kế toán") dù có chỉ mục
`trgm`; đặt `random_page_cost=1.1` cho ổ SSD: tìm tin p95 560 -> 140 ms.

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
| kNN embedding gốc (k=30, sim^4) | .684 / .926 | .432 / .625 | 1.0 / 1.0 |
| kNN + hiệu chỉnh cỡ nhóm (k=50, sim^16, α=0,75) | .781 / .957 | .415 / .661 | 1.0 / 1.0 |
| **kNN + hiệu chỉnh + dời tâm CV tiếng Anh** (dùng trong hệ thống) | .781 / .957 | **.472 / .702** | 1.0 / 1.0 |
| kNN embedding + từ khóa TF-IDF (β=0,4) | .823 / .963 | .427 / .593 | .929 / 1.0 |
| TF-IDF + LinearSVC học trên CV synthetic train | **.989 / 1.0** | .052 / .254 | 1.0 / 1.0 |

Tham số kNN dò trên tập val (`scripts/eval/tune_industry.py` -> `reports/industry_tuning.json`, 400 cấu hình), test chỉ đo một lần.
Hiệu chỉnh cỡ nhóm (chia phiếu cho (số JD của nhóm / trung bình)^α) bù việc VietJobs lệch nhóm ~40 lần: trên synthetic_vi
Top-1 tăng 9,7 điểm (KTC95% [5,7; 13,7], McNemar p < 0,001); trên LiveCareer Top-1 giảm 1,6 điểm không có ý nghĩa (p = 0,64) nhưng Top-3 tăng 3,6 điểm.
**CV tiếng Anh**: mô hình đa ngữ đặt CV tiếng Anh và JD tiếng Việt ở hai vùng lệch nhau, nên vector CV được dời nửa khoảng cách giữa hai tâm
trước khi tìm láng giềng (`tdai.industry.align`; không dùng nhãn, chọn trên val bằng `scripts/eval/tune_industry_en.py`). LiveCareer test: Top-1 tăng 5,6 điểm
(KTC95% [1,6; 9,7], McNemar p = 0,013), Top-3 tăng 4,0 điểm (p = 0,087). Ánh xạ tuyến tính học từ nhãn CV tiếng Anh cao hơn trên cùng nguồn (.573, λ = 10) nhưng
không dùng: ở ngành chưa gặp nó không hơn bản không dời (46,4%), học mạnh hơn (λ = 1) thì tụt xuống 35,1% và ở tin tiếng Anh từ nguồn độc lập tụt từ 55,6% xuống 45,0% (`reports/industry_en.json`).
Bản kết hợp từ khóa nhỉnh hơn ở Top-1 tiếng Việt nhưng kém ở Top-3/tiếng Anh và cần chỉ mục TF-IDF riêng, nên hệ thống dùng bản chỉ embedding (chạy thẳng trên pgvector).

Nhận xét: bộ phân loại học trên CV tổng hợp gần như "thuộc lòng" phân phối synthetic nhưng sụp đổ khi gặp CV khác nguồn/ngôn ngữ; kNN theo JD đã biết không cần CV có nhãn và tổng quát hóa tốt hơn hẳn (Top-3 .702 so với .254 trên LiveCareer). real_vi chỉ có 14 CV cùng một ngành nên chưa đủ để kết luận.
