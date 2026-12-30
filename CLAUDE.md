# CLAUDE.md — tuyen-dung-ai (đồ án tốt nghiệp)

Hệ thống tuyển dụng thông minh ứng dụng AI phân tích hồ sơ ứng viên và hỗ trợ tuyển dụng (ĐH Đại Nam; đề cương nộp 15/12/2026, bảo vệ 03–08/03/2027).
**Bám sát đề cương** (bản sửa có chatbot) — đối chiếu từng mục ở `docs/plan.md`. Muốn đổi phạm vi/công nghệ thì hỏi người dùng trước.

## Phạm vi (đề cương mục 4)
- Web 3 phân hệ, mỗi vai trò chỉ thấy dữ liệu của mình:
  - **Ứng viên**: tải CV (PDF/Word/ảnh scan), nhận gợi ý việc làm + nhóm ngành, ứng tuyển, **hỏi đáp chatbot** về CV và việc đã gợi ý.
  - **Nhà tuyển dụng**: đăng tin, xem ứng viên đã xếp hạng kèm giải thích, quản lý quá trình tuyển dụng.
  - **Quản trị**: người dùng, danh mục, thống kê.
- Mở rộng theo GVHD (28/12): lấy thêm việc (toàn thời gian/bán thời gian/freelance) từ trang việc làm ngoài **qua API công khai** (Freelancer.com, Jobicy, Remotive, Himalayas — `services/sources.py`): đồng bộ theo khung giờ + tìm thêm theo từ khóa tổng hợp từ CV (≥ 2 ứng viên, không gửi CV ra ngoài) + ứng viên tự bấm tìm cho một CV (chỉ gửi ≤ 3 từ khóa: nhóm ngành gợi ý + tên kỹ năng trong từ điển, xem trước trước khi gửi, 3 lượt/ngày; chỉ hiện tin cùng nhóm ngành); xếp hạng vẫn bằng thuật toán; ứng tuyển trên trang gốc. Không vượt chống bot (vlance.vn bị loại), tôn trọng giới hạn gọi + ghi nguồn. Lĩnh vực con theo nhóm ngành: `tdai.taxonomy`.
- Ngoài phạm vi: ứng dụng di động, đăng tin/ứng tuyển hộ lên trang ngoài. Hệ thống chỉ **hỗ trợ** sàng lọc/gợi ý — không tự quyết định tuyển hay loại.
- Dữ liệu: VietJobs (đề cương ghi 48.092 tin, 16 nhóm ngành; sau khử trùng 35.440), 3 bộ CV Kaggle, CV tổng hợp từ VietJobs, CV thật có đồng ý. CV tiếng Việt + tiếng Anh, JD tiếng Việt.

## Nguyên tắc thiết kế (không vi phạm)
- LLM **chỉ** đọc CV (trích xuất theo lược đồ JSON cố định) và diễn giải kết quả. So khớp/xếp hạng là **thuật toán** trên đặc trưng đã trích xuất (kỹ năng, kinh nghiệm, học vấn, tương đồng ngữ nghĩa) — không để LLM chấm điểm CV.
- Mỗi trường LLM trích xuất phải kèm **câu trích dẫn** từ CV; kiểm tra trích dẫn có thật trong văn bản gốc, loại trường không có bằng chứng; kiểm tra nhất quán khi chạy lại trên cùng CV.
- **Ẩn danh** (tên, email, SĐT, URL, ngày sinh, tuổi, MSSV, CCCD, số nhà + giới tính, hôn nhân, dân tộc, tôn giáo... không liên quan năng lực) trước khi xử lý và **trước** khi gửi LLM (tham chiếu NĐ 13/2023/NĐ-CP).
- **Chatbot**: chỉ trả lời dựa trên CV đã ẩn danh + kết quả thuật toán (điểm, kỹ năng khớp/thiếu, nhóm ngành); không tự chấm/sửa điểm; câu hỏi người dùng cũng ẩn danh trước khi gửi.
- Gợi ý nhóm ngành = độ tương đồng CV với các JD đã biết (kNN).
- Thông báo thời gian thực (Socket.IO) khi CV phân tích xong và khi có xếp hạng mới.

## Tiêu chí đánh giá (đề cương mục 8) — số liệu phải đo được
1. Chức năng 3 phân hệ đúng theo kịch bản kiểm thử.
2. Trích xuất: P/R/F1 trên CV có nhãn (quy tắc vs LLM có kiểm tra trích dẫn) + độ nhất quán khi chạy lại.
3. Gợi ý việc làm/xếp hạng: Precision@K, nDCG; BM25 vs Sentence Transformers vs kết hợp; **phải hơn lọc từ khóa**.
4. Nhóm ngành: Top-1/Top-3 accuracy.
5. Thời gian phân tích CV, thời gian phản hồi đáp ứng demo; ẩn danh trước khi gửi LLM.

## Công nghệ (đề cương 5.2)
- AI: Python 3.12, sentence-transformers (mặc định `intfloat/multilingual-e5-small`), BM25, underthesea, scikit-learn. LLM: **Claude API** (SDK `anthropic`, key trong `.env` → `ANTHROPIC_API_KEY`, không commit; model/effort cấu hình ở `backend/app/config.py`). Dùng structured output/tool use cho JSON.
- Đọc CV: pdfplumber, python-docx, Tesseract OCR (`tdai.readers`).
- Backend: FastAPI + SQLAlchemy + JWT, python-socketio; PostgreSQL + pgvector. Frontend: React + TypeScript + Tailwind + shadcn/ui (trên Base UI) + Recharts.
- Thiết kế: Figma, draw.io (sơ đồ ca sử dụng, trình tự — `docs/diagrams/`, sinh bằng script). Kiểm thử: pytest, Playwright, Locust.
- Triển khai: Docker Compose lên VPS để demo; Git/GitHub, CI GitHub Actions.

## Cấu trúc
```
src/tdai/        thư viện AI dùng chung (readers, anonymize, parser, embed, retrieval, industry, metrics, ...) — backend import từ đây
scripts/data/    pipeline dữ liệu (run_all.py, validate_processed.py, audit_data.py)
scripts/eval/    thực nghiệm -> reports/*.json (số liệu cho chương 4)
backend/app/     FastAPI: routers/ (auth, jobs, cvs, applications, admin, match, chat), services/ (cv_pipeline, scoring, recommend, embedding, llm, chat)
frontend/src/    React: pages/ (candidate, recruiter, admin, chat), lib/api.ts
tests/           pytest (pytest.ini đặt pythonpath = src, scripts/data); tests/backend cần Postgres; tests/fixtures = tin + CV hư cấu để CI chạy tests/backend không cần data/
docs/            plan.md, design.md, diagrams/ (draw.io), data.md (thẻ dữ liệu), data_schema.md (hợp đồng schema), references.md
data/            KHÔNG commit. data/private/ = CV thật + bảng ánh xạ id: tuyệt đối không đọc ra ngoài, không gửi đi đâu
```

## Lệnh
```bash
.venv/Scripts/python.exe -X utf8 <script>               # luôn -X utf8 (Windows, tiếng Việt)
.venv/Scripts/python.exe -m pytest -q                   # tests/backend cần: docker compose up -d db
.venv/Scripts/python.exe -X utf8 scripts/data/validate_processed.py   # sau mọi thay đổi dữ liệu
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_matching.py        # so khớp
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_tokenizer.py       # tách từ BM25: âm tiết vs bigram vs underthesea (~10 phút lần đầu)
.venv/Scripts/python.exe -X utf8 scripts/eval/tune_industry.py        # dò k / trọng số / hiệu chỉnh cỡ nhóm kNN trên val -> reports/industry_tuning.json (~5 phút)
.venv/Scripts/python.exe -X utf8 scripts/eval/tune_industry_en.py     # CV tiếng Anh: dời tâm vs ánh xạ học từ nhãn -> reports/industry_en.json + src/tdai/en_shift.npy (~2 phút)
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_industry.py        # nhóm ngành trên test (gốc vs đã hiệu chỉnh vs SVM), cần chạy tune_industry, tune_industry_en trước
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_parser.py          # trích xuất theo quy tắc: baseline vs cải tiến (--tune: dò ngưỡng trên train+val)
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_extraction.py --limit 50 --runs 2   # quy tắc vs LLM (TỐN PHÍ API, có cache)
.venv/Scripts/python.exe -X utf8 -m uvicorn app.main:asgi --app-dir backend --port 8000   # backend
cd frontend && npm run dev                                            # frontend :5173 (proxy /api)
cd frontend && npx playwright test                                    # e2e (cần backend :8000); bản Docker: E2E_BASE_URL=http://localhost
.venv/Scripts/locust -f tests/load/locustfile.py --host http://localhost --headless -u 50 -r 5 -t 2m --csv reports/load/locust   # tự tạo dữ liệu; chạy nóng 30s trước khi đo, máy để yên; LOAD_CHAT=1 đo cả chatbot cơ bản; dọn bằng cleanup_test_data.py
docker compose up -d --build                                          # cả hệ thống -> http://localhost
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build  # VPS: HTTPS, APP_ENV=prod — xem docs/deploy.md
.venv/Scripts/python.exe -X utf8 scripts/eval/tune_scoring.py         # hiệu chỉnh trọng số chấm điểm (train/val) -> reports/scoring.json
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_latency.py         # thời gian phân tích CV
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_anonymize.py       # tỷ lệ lọt thông tin cá nhân + che nhầm (bộ stress dev/test)
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_fairness.py        # kiểm định công bằng bằng CV đối chứng, có/không ẩn danh (~9 phút)
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_chatbot.py        # chatbot chế độ cơ bản: nhận dạng ý định (kiểm tra chéo trên N9, báo cáo trên test N7) + độ trung thực câu trả lời (~1,5 phút)
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_sources.py --fetch   # nguồn việc ngoài: thu thập, kNN vs N8, lĩnh vực con, lợi ích hướng 2 (gọi API công khai; bỏ --fetch = chấm lại ảnh chụp cũ; --fetch-cv: ảnh chụp mục 6 tìm theo từng CV, ~400 lần gọi)
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_jd_check.py       # tỷ lệ tin VietJobs có câu chữ phân biệt (tuổi, giới tính...) + mẫu cho người chấm
.venv/Scripts/python.exe -X utf8 scripts/eval/label_jd_check.py     # xem/sửa nhãn 150 cảnh báo (nhãn N6, 127.0.0.1:8766) -> eval_jd_check.py --review
.venv/Scripts/python.exe -X utf8 scripts/eval/label_review.py        # trang chấm nhãn cho người (127.0.0.1:8765, ghi thẳng review_sheet.csv)
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_human_review.py    # sau khi người chấm data/review/review_sheet.csv
.venv/Scripts/python.exe -X utf8 scripts/eval/eval_functional.py --e2e  # kịch bản kiểm thử 3 phân hệ -> reports/functional.md (cần db + backend :8000)
.venv/Scripts/python.exe -X utf8 backend/scripts/cleanup_test_data.py --apply   # xóa tài khoản/tin do e2e, Locust tạo (chạy sau kiểm thử, trước demo)
.venv/Scripts/python.exe -X utf8 backend/scripts/seed_demo.py --base http://localhost   # dữ liệu demo bảo vệ (docs/demo.md); tạo lại: cleanup_test_data.py --demo --apply
.venv/Scripts/python.exe -X utf8 scripts/docs/make_diagrams.py         # sơ đồ draw.io chương 3 -> docs/diagrams/*.drawio
cd frontend && node scripts/render-diagrams.mjs                       # xuất PNG -> docs/diagrams/png/
.venv/Scripts/python.exe -X utf8 scripts/eval/make_tables.py          # bảng số liệu chương 4 từ reports/*.json -> reports/tables.md (chạy lại sau mỗi thực nghiệm)
.venv/Scripts/python.exe -X utf8 scripts/eval/check_repro.py --run   # chạy lại thực nghiệm tất định, so từng số với reports/ đã commit (commit reports/ trước; dừng backend cho đỡ RAM)
cd frontend && DEMO_PASSWORD=<mật khẩu seed_demo> node scripts/screenshots.mjs   # 34 ảnh giao diện từ dữ liệu demo -> docs/screenshots/ (che tài khoản ngoài demo)
```
Máy dev: Windows, GPU RTX 3050 4GB nhưng driver cũ → torch đang chạy CPU. Lệnh dài (mã hóa embedding) chạy nền.

## Lịch (đề cương mục 9)
28/12–03/01 API + đọc CV · 04–10/01 trích xuất LLM kèm trích dẫn · 11–15/01 giữa kỳ (50–60%) · 16–24/01 so khớp + giao diện ứng viên + chatbot · 25–31/01 xếp hạng + giải thích + nhóm ngành + giao diện NTD · 01–07/02 quản trị + thực nghiệm · 08–14/02 kiểm thử · 15–18/02 triển khai VPS · 22/02 nộp kiểm soát chất lượng.
Báo cáo 5 chương: 1 Tổng quan · 2 Cơ sở lý thuyết · 3 Phân tích thiết kế · 4 Xây dựng, thực nghiệm, triển khai · 5 Kết luận.

## Quy ước
- Docstring, comment, tài liệu viết **tiếng Việt**; tên biến/hàm tiếng Anh.
- Split train/val/test cố định (seed 42); không fit gì trên test. Nhãn 0–3. Các nhóm chống rò rỉ: `desc_group_id` (JD), `person_group` (CV thật); JD test gần trùng train có cờ `near_dup_train`.
- Số liệu đưa vào báo cáo phải sinh từ script trong `scripts/eval/` và lưu ở `reports/`, không ghi tay; bảng tổng hợp lấy từ `reports/tables.md` (`make_tables.py`).
- Ảnh đưa lên repo (công khai) không được có tài khoản/email thật của người dùng — chỉ dữ liệu demo hư cấu.
- Nguồn nhãn: `docs/data.md` mục 6 (N1–N9). Nhãn gán bằng LLM (N3, N5, N6, N7, N9) nêu **một lần** trong phần phương pháp, văn phong học thuật, dẫn chiếu bằng ký hiệu N*; không rải ghi chú "(do AI…)" khắp nơi, nhưng cũng không trình bày như nhãn người. `review_sheet.csv` (N4, 100 cặp) là nhãn người.
- Test gọi LLM thì thay `services.llm.complete`/`complete_json` bằng hàm giả; không gọi API thật trong pytest.
- shadcn trên Base UI: `<Button>` mặc định `type="button"` -> nút gửi form PHẢI ghi `type="submit"`.
- Phiên bản thư viện khóa ở `constraints.txt` (dev, Docker, CI cùng một bộ; số liệu `reports/` sinh từ bộ này): cài thêm / nâng cấp thì sửa ở đó, build lại image, chạy pytest.
- Không commit trừ khi người dùng yêu cầu. Không commit `data/`, `.env`, `.venv/`.
- Người dùng muốn tiết kiệm token: làm trực tiếp, không tạo workflow/agent nhiều tầng trừ khi được yêu cầu.
