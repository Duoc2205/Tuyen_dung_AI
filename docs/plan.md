# Kế hoạch triển khai theo đề cương

Đề cương: "Xây dựng hệ thống tuyển dụng thông minh ứng dụng AI trong phân tích hồ sơ ứng viên và hỗ trợ tuyển dụng".
File này đối chiếu từng mục của đề cương với mã nguồn. Trạng thái: ✅ xong · 🟡 đang làm / bản đầu · ⬜ chưa làm.

## 1. Mô-đun AI (`src/tdai`)

| Yêu cầu trong đề cương | Thành phần | Trạng thái |
|---|---|---|
| Thu thập, ẩn danh dữ liệu (VietJobs, CV Kaggle, CV tổng hợp, CV thật có đồng ý) | `scripts/data/*`, `docs/data.md` | ✅ |
| Đọc CV PDF / Word / ảnh scan | `tdai.readers.read_cv` (OCR Tesseract khi là bản scan/ảnh) | ✅ |
| Ẩn danh trước khi xử lý và trước khi gửi LLM | `tdai.anonymize.anonymize_cv` (backend che thêm họ tên chủ tài khoản), đánh giá `scripts/eval/eval_anonymize.py` | ✅ `reports/anonymize.json` (sau) vs `anonymize_baseline.json` (trước cải tiến). Bộ stress 600 CV (SĐT +84/ngoặc, ngày sinh bằng chữ, tên trong câu/viết hoa/không dấu, link, số nhà, MSSV, CCCD), chia dev (sửa quy tắc) / test (báo cáo). Test, tên tài khoản đã biết: tỷ lệ che 93,4% -> 100%, CV sạch hoàn toàn 56,7% -> 100%, CV bị che nhầm dòng 85,9% -> 1,6%; không biết tên: 88,8% -> 99,9%; câu hỏi chat 97,1% -> 100%; ~12 ms/CV. Hạn chế: CV tổng hợp, kiểu trình bày do người viết script tạo; 1 dòng ở 1 CV thật cần người xem lại |
| Kiểm định công bằng (CV đối chứng) | `scripts/eval/eval_fairness.py` | ✅ `reports/fairness.json` (sau) vs `fairness_baseline.json` (trước). 351 CV test × 6 JD, đổi một thuộc tính: giới tính (tên + dòng giới tính), tuổi (2002 vs 1978), quê quán, hôn nhân. Không ẩn danh: điểm lệch có ý nghĩa (tuổi Δ −2,0 điểm, p<0,001; đổi tên lệch tối đa 21,7 điểm, 7,7% CV trích xuất khác). Ẩn danh cũ: tuổi/quê quán Δ=0 nhưng giới tính/hôn nhân còn lệch (dòng "Giới tính", "Tình trạng hôn nhân" chưa che). Sau khi che thêm thuộc tính nhạy cảm: cả 4 thuộc tính Δ=0, không CV nào đổi việc xếp đầu |
| Trích xuất theo quy tắc (phương pháp cơ sở) | `tdai.parser` | ✅ + lọc độ đặc hiệu kỹ năng học trên JD train, phân loại chuyên môn/mềm theo mục CV, tách tiêu đề dính & dòng có nhãn, cụm không vắt qua dấu phẩy (ngưỡng chỉnh trên CV train+val). 351 CV test: F1 kỹ năng chuyên môn 0,64→0,87, kỹ năng mềm 0,42→0,97; CV thật: 0,45→0,56 và 0,06→0,49 — `reports/parser.json`, `parser_tuning.json` |
| Trích xuất bằng LLM theo lược đồ JSON cố định **kèm câu trích dẫn**, kiểm tra trích dẫn có trong CV gốc, kiểm tra nhất quán khi chạy lại | `tdai.extract_llm` (lược đồ `SCHEMA`, `verify`, `consistency`), backend tự quay về quy tắc khi LLM lỗi; so sánh: `scripts/eval/eval_extraction.py` | 🟡 xong mã + test (LLM giả); chờ ANTHROPIC_API_KEY để chạy thật → `reports/extraction.json` |
| So khớp: BM25 | `tdai.retrieval.BM25` (+ underthesea tách từ) | ✅ (`reports/matching.json`); so sánh tách từ âm tiết/bigram/underthesea: `reports/tokenizer.json` (giữ âm tiết + bigram) |
| So khớp: Sentence Transformers | `tdai.embed` | ✅ |
| So khớp: kết hợp BM25 + ST, xếp hạng bằng thuật toán trên đặc trưng (kỹ năng, kinh nghiệm, học vấn, ngữ nghĩa) | `tdai.retrieval`, `tdai.embed`, `backend/app/services/scoring.py` | ✅ (so sánh: `reports/matching.json`) |
| Giải thích xếp hạng (kỹ năng khớp/thiếu, học vấn, kinh nghiệm) | `tdai.scoring` (kỹ năng, học vấn, kinh nghiệm, ngữ nghĩa; trọng số hiệu chỉnh trên val: `reports/scoring.json`) | ✅ |
| Gợi ý nhóm ngành theo độ tương đồng với JD đã biết (kNN) — Top-1/Top-3 | `tdai.industry` | ✅ (`reports/industry.json`) |
| Thước đo: P/R/F1, Precision@K, nDCG, Top-k accuracy + kiểm định ý nghĩa | `tdai.metrics` (`paired_compare`, `mean_ci`, `holm`) | ✅ `reports/matching.json` → `significance`: CI95 bootstrap 10.000 lần theo truy vấn, Wilcoxon có ghép cặp, hiệu chỉnh Holm. synthetic_vi (351 CV): mọi phương pháp > từ khóa (p<0,001), proposed − từ khóa = +0,129 nDCG@3 [0,106; 0,153], > BM25 +0,040 [0,023; 0,057]; bitfest (28 JD): > từ khóa p≤0,003; real_vi (14 CV): CI bootstrap > 0 nhưng sau Holm chưa có ý nghĩa (mẫu nhỏ). Mô hình học không hơn BM25 trên real_vi/bitfest -> khớp quá mức dữ liệu tổng hợp, nêu trong báo cáo |
| **Chatbot hỗ trợ ứng viên** hỏi đáp về CV và việc làm đã gợi ý (LLM chỉ diễn giải dữ liệu đã ẩn danh + kết quả thuật toán, không chấm điểm) | `backend/app/services/chat.py`, `services/chat_rules.py`, `services/llm.py`, `frontend/src/pages/chat.tsx` | 🟡 xong mã + test (LLM giả). Chưa có ANTHROPIC_API_KEY (người dùng chọn không tốn phí) hoặc LLM lỗi -> **chế độ cơ bản**: nhận dạng ý định bằng từ khóa, trả lời theo mẫu từ cùng dữ liệu (việc phù hợp, giải thích điểm, kỹ năng thiếu, cải thiện CV, nhóm ngành, thông tin CV), giao diện ghi rõ; có khóa thì tự dùng LLM. Báo cáo: nêu chế độ LLM là phần đã cài đặt nhưng chưa thực nghiệm do chi phí. **Đánh giá chế độ cơ bản** `scripts/eval/eval_chatbot.py` -> `reports/chatbot.json` (sau) vs `chatbot_baseline.json` (trước): 200 câu hỏi 8 ý định (AI viết, `label_source = ai_written`, cần người xem lại), chia dev 96 (sửa luật) / test 104 (báo cáo). Test: nhận dạng ý định 71,2% -> 77,9% (CI95 69–86%), macro-F1 0,728 -> 0,791, chọn đúng việc được hỏi 100%. Độ trung thực (`services/chat_check.py`, đối chiếu % điểm, kỹ năng thiếu n/N, tên việc, kỹ năng, nhóm ngành với kết quả thuật toán): 40 CV × 200 câu = 8.000 câu trả lời, ~38 nghìn khẳng định, 0 khẳng định không có căn cứ; câu đòi sửa điểm bị từ chối |
| Thời gian phân tích CV (tiêu chí 5) | `scripts/eval/eval_latency.py` | ✅ `reports/latency.json` (PDF ~0.2 s, OCR ~1.8 s, chưa gồm LLM) |

## 2. Hệ thống web

| Hạng mục | Công nghệ (đề cương 5.2) | Thư mục | Trạng thái |
|---|---|---|---|
| API nghiệp vụ + AI, xác thực JWT, phân quyền 3 vai trò | FastAPI, SQLAlchemy, JWT | `backend/` | 🟡 auth, tin, CV, ứng tuyển, quản trị; test tích hợp pass |
| CSDL + vector CV/JD | PostgreSQL + pgvector | `docker-compose.yml` | ✅ 3.542 tin đã có embedding |
| Thông báo thời gian thực (CV phân tích xong, có xếp hạng mới) | python-socketio | `backend/app/realtime.py`, `frontend/src/lib/auth.tsx` | ✅ |
| Giao diện ứng viên / nhà tuyển dụng / quản trị | React + TypeScript + Tailwind + shadcn/ui + Recharts | `frontend/` | 🟡 giao diện doanh nghiệp (thanh bên theo vai trò): trang chủ, tìm việc có lọc + chi tiết tin + việc tương tự + mức phù hợp + lưu tin (trang Việc đã lưu); tổng quan ứng viên/NTD/quản trị; NTD xem hồ sơ chi tiết (ẩn danh đến khi mời phỏng vấn), Kanban, ghi chú, hẹn/đổi/hủy lịch phỏng vấn (ứng viên nhận thông báo, thấy lịch ở tổng quan và việc đã ứng tuyển), xuất CSV danh sách đã xếp hạng; quyền chủ thể dữ liệu (NĐ 13/2023): đồng ý khi đăng ký (lưu thời điểm), trang Chính sách dữ liệu, xóa CV (cả file gốc), rút hồ sơ, tải dữ liệu của tôi (JSON), ứng viên tự xóa tài khoản; chuông thông báo lưu lại; hồ sơ cá nhân, đổi mật khẩu; báo ứng viên khi có tin mới phù hợp (thuật toán chấm, ngưỡng 60%, tắt được); quản trị tin, nhóm ngành, thống kê theo ngày; trợ lý AI (trang riêng + nút nổi ở mọi trang ứng viên); tách mã theo phân hệ (bundle đầu 592 kB, Recharts chỉ tải ở trang NTD/quản trị) |
| Kiểm thử | Pytest, Playwright, Locust | `tests/`, `frontend/e2e`, `tests/load` | 🟡 kịch bản chức năng: 30 TC + 2 luồng chính (pytest) + 5 e2e (Playwright) = 37/37 đạt; bảo mật: khóa tạm email sau 5 lần sai mật khẩu/15 phút, kiểm tra chữ ký file CV (chặn file đổi đuôi), header CSP/X-Frame-Options/nosniff ở nginx (e2e trượt nếu có vi phạm CSP) (`reports/functional.md`); Playwright (chạy cả trên bản Docker); Locust 50 người dùng/2 phút gồm cả gợi ý việc làm: 0 lỗi, gợi ý p95 55 ms (`reports/load/`) |
| Đóng gói, CI | Docker Compose, GitHub Actions | gốc repo, `.github/workflows` | 🟡 compose đủ db + backend + frontend (nginx); bản VPS `docker-compose.prod.yml` (HTTPS Caddy, CSDL đóng cổng, chặn khởi động khi còn mật khẩu mặc định) + hướng dẫn `docs/deploy.md` + sao lưu `deploy/backup.sh` đã diễn tập cục bộ; CI chạy xanh trên GitHub; còn thuê VPS + tên miền (15–18/02) |

## 3. Thứ tự làm (theo lịch đề cương, đi trước lịch ở phần dữ liệu)

1. ✅ Thiết kế (chương 3): `docs/design.md` (kiến trúc, ERD, lược đồ JSON kèm bằng chứng, sơ đồ trình tự, chấm điểm).
2. Khung hệ thống: docker-compose (Postgres+pgvector), backend FastAPI (auth, hồ sơ, tin tuyển dụng, upload CV), frontend khung + đăng nhập theo vai trò.
3. Có ANTHROPIC_API_KEY -> chạy `eval_extraction.py` (P/R/F1, nhất quán) và thử chatbot thật.
4. Ghép AI vào API (phân tích CV bất đồng bộ + Socket.IO), giao diện ứng viên → nhà tuyển dụng → quản trị.
5. Thực nghiệm so sánh (chương 4.3), kiểm thử, triển khai.

## Ghi chú cho báo cáo
- **Người kiểm tra nhãn**: `scripts/eval/make_review_sheet.py` tạo phiếu 100 cặp (60 real_vi + 40 manual, phân tầng theo nhãn AI, giấu nhãn AI) ở `data/review/`; chấm xong chạy `scripts/eval/eval_human_review.py` -> `reports/human_review.json` (khớp đúng, lệch ≤1, kappa bậc hai, Spearman; chấm lại lọc từ khóa / bộ chấm điểm trên nhãn người). ⬜ chờ người chấm.
- VietJobs gốc 48.092 tin; sau khử trùng còn 35.440 (xem `docs/data.md`) — nêu rõ trong chương 4.1.
- Đề cương nói "ba bộ CV tiếng Anh trên Kaggle": DataTurks không ghi giấy phép → chỉ dùng đánh giá nội bộ.
