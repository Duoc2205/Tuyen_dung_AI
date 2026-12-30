# Thiết kế hệ thống (tư liệu cho Chương 3)

Tài liệu mô tả thiết kế **đúng như mã nguồn hiện tại**; khi mã đổi thì cập nhật file này. Sơ đồ dưới đây viết bằng Mermaid
(GitHub hiển thị trực tiếp); bản draw.io để đưa vào báo cáo (12 sơ đồ: ca sử dụng, tuần tự, trạng thái, ERD, kiến trúc)
ở [`docs/diagrams/`](diagrams/README.md), sinh từ `scripts/docs/make_diagrams.py`.

## 3.1 Yêu cầu của ba nhóm người dùng

| Nhóm | Chức năng | API chính |
|---|---|---|
| Ứng viên | Đăng ký/đăng nhập; tải CV (PDF, DOCX, ảnh scan ≤ 10 MB); xem thông tin trích xuất kèm trích dẫn; gợi ý việc làm và nhóm ngành (lọc gợi ý theo nhóm ngành hợp với CV → lĩnh vực con, hình thức làm việc, nguồn tin); thử thêm kỹ năng (điểm thay đổi thế nào, kỹ năng nên bổ sung); lưu tin; ứng tuyển, rút hồ sơ; theo dõi tiến trình + lịch sử hồ sơ; xác nhận / xin đổi lịch phỏng vấn, tải .ics; xem thư mời (lương, ngày bắt đầu, hạn) và nhận lời / từ chối; hỏi đáp chatbot; SĐT liên hệ tùy chọn; tải về / xóa dữ liệu của mình | `/api/cvs`, `/api/match/jobs`, `/api/match/what-if`, `/api/match/skill-gains`, `/api/applications`, `POST /api/applications/{id}/offer`, `POST /api/interviews/{id}/respond`, `GET /api/interviews/{id}/ics`, `GET /api/applications/{id}/timeline`, `/api/chat/{cv_id}`, `/api/auth/me/data` |
| Nhà tuyển dụng | Đăng/sửa/đóng tin (hạn nộp, ngưỡng sàng lọc sơ bộ tùy chọn); kiểm tra tin trước khi đăng; xem ứng viên đã xếp hạng kèm giải thích (danh sách / Kanban); so sánh 2–3 ứng viên; quy trình có hướng dẫn (chỉ bước chuyển hợp lệ): phỏng vấn nhiều vòng (hình thức, thời lượng, người phỏng vấn, cảnh báo trùng lịch), phiếu đánh giá phỏng vấn, thư mời nhận việc có hạn, từ chối kèm lý do + thư, mở lại; lịch phỏng vấn công ty; việc cần làm; lịch sử hồ sơ; xem xét / từ chối hàng loạt; ghi chú; xuất CSV | `/api/jobs`, `POST /api/jobs/check`, `/api/applications/job/{id}`, `PATCH /api/applications/{id}`, `POST /api/applications/bulk-status`, `POST /api/applications/{id}/interviews`, `PATCH/DELETE /api/interviews/{id}`, `PUT /api/interviews/{id}/scorecard`, `GET /api/interviews/calendar`, `PUT /api/applications/{id}/offer-letter`, `/api/applications/job/{id}/export` |
| Quản trị viên | Quản lý người dùng (khóa/mở, cấp mật khẩu tạm khi quên mật khẩu, xóa tài khoản theo yêu cầu), tin tuyển dụng (ẩn tin vi phạm), danh mục nhóm ngành, thống kê | `/api/admin/*` |
| Khách (không đăng nhập) | Trang chủ, tìm việc, xem tin + việc tương tự, thị trường việc làm (lương theo kinh nghiệm/nhóm ngành, kỹ năng tuyển nhiều) | `/api/jobs`, `/api/jobs/overview`, `/api/jobs/market` |

Phân quyền theo vai trò bằng JWT (`security.require(*roles)`); mỗi vai trò chỉ thấy dữ liệu của mình
(ứng viên chỉ thấy CV/đơn của mình; nhà tuyển dụng chỉ thấy ứng viên nộp vào tin của công ty mình). Không cho tự đăng ký admin.
Quyền của NTD đi theo công ty: tài khoản NTD không gắn công ty bị chặn ở mọi API NTD (tin VietJobs nhập về không có công ty,
tránh khớp nhầm khi so `company_id`). Token mang `iat`; `security.user_from_token` (dùng chung cho API và Socket.IO) từ chối
token sai/hết hạn, tài khoản bị khóa, token cấp trước lần đổi mật khẩu gần nhất (`users.password_changed_at`) — đổi mật khẩu
là đăng xuất mọi phiên cũ, phiên hiện tại nhận token mới. Kiểm thử tự động: TC42 gọi 45 API gắn tài nguyên bằng tài khoản
không sở hữu (109 lần) và kiểm tra dữ liệu không đổi.

**Hỗ trợ tài khoản** (`routers/admin.py`, TC44). Hệ thống không gửi email nên quên mật khẩu đi qua quản trị: quản trị cấp
mật khẩu tạm (sinh ngẫu nhiên, chỉ hiện một lần, mọi phiên cũ mất hiệu lực, gỡ khóa tạm do nhập sai), người dùng đổi lại ở
trang Hồ sơ. Xóa tài khoản theo yêu cầu (NĐ 13/2023): ứng viên tự xóa được, hoặc quản trị xóa hộ (xóa hẳn cùng CV, hồ sơ,
lời mời, hội thoại); tài khoản NTD do quản trị xóa — họ tên, email, SĐT bị xóa và tài khoản bị khóa, còn tin và lịch sử
tuyển dụng thuộc công ty được giữ. Ràng buộc dữ liệu: nhóm ngành phải có thật, lương tối thiểu không lớn hơn tối đa, tin
đang mở không có hạn nộp đã qua (mở lại tin quá hạn phải chọn hạn mới — cả NTD lẫn quản trị); mỗi ứng viên lưu tối đa
10 CV (`MAX_CVS_PER_USER`); CV còn "đang phân tích" khi backend khởi động lại được chuyển sang lỗi để phân tích lại.

**Không chặn vòng sự kiện.** Các API ghi dữ liệu rồi báo thời gian thực (ứng tuyển, phỏng vấn, thư mời, xử lý hàng loạt, mời
ứng viên, tải CV) là hàm đồng bộ (FastAPI chạy trong threadpool); thông báo gửi qua `BackgroundTasks` sau khi trả kết quả.
Trước đây chúng là `async def` nên truy vấn CSDL chạy ngay trên vòng sự kiện và chặn mọi yêu cầu khác lẫn Socket.IO;
đổi xong, kiểm thử tải cùng kịch bản: trung vị 93 -> 26 ms, p95 960 -> 300 ms.

**Tìm từ khóa dùng chỉ mục.** `/api/jobs?q` tìm `ILIKE` trên chức danh và yêu cầu, có chỉ mục `pg_trgm`. Với từ khóa phổ biến ("kế toán",
"nhân viên") PostgreSQL vẫn chọn quét cả bảng vì `random_page_cost` mặc định (4) dành cho ổ đĩa quay; đặt 1,1 trong `docker-compose.yml`
(ổ SSD) thì dùng chỉ mục: câu đếm "kế toán" 215 -> 40 ms, tìm tin khi chịu tải p95 560 -> 140 ms (`reports/load/`).

Yêu cầu phi chức năng:
- **Bảo vệ dữ liệu cá nhân** (NĐ 13/2023/NĐ-CP): chỉ lưu và xử lý bản CV đã ẩn danh; không gửi PII cho LLM.
- **Thời gian phản hồi**: phân tích CV chạy nền, báo kết quả qua Socket.IO. Đo bằng Locust (`reports/load/`).
- **Giải thích được**: mọi điểm số có thành phần và lý do; mọi thông tin trích xuất bằng LLM có trích dẫn.
- **Hệ thống chỉ hỗ trợ**: không tự loại hay tuyển ứng viên. Tự động hóa (mục 3.4) chỉ đẩy hồ sơ đạt ngưỡng sang "Đang xem xét", nhắc lịch, đóng tin quá hạn.

## 3.2 Kiến trúc và cơ sở dữ liệu

```mermaid
flowchart LR
  U[Trình duyệt<br/>React + shadcn/ui] -->|HTTP /api, WebSocket /socket.io| N[nginx]
  N --> B[FastAPI + python-socketio]
  B --> DB[(PostgreSQL 17<br/>+ pgvector)]
  B --> AI[Thư viện tdai<br/>đọc CV, ẩn danh, trích xuất,<br/>embedding, BM25, kNN, chấm điểm]
  AI -->|chỉ văn bản đã ẩn danh| LLM[Claude API]
  AI --> M[Sentence Transformers<br/>multilingual-e5-small]
  B -->|theo khung giờ: từ khóa tổng hợp, không gửi CV| X[API việc làm công khai<br/>Freelancer.com, Jobicy, Remotive, Himalayas]
```

- Triển khai: Docker Compose gồm 3 dịch vụ `db`, `backend`, `frontend` (nginx phục vụ giao diện và chuyển tiếp `/api`, `/socket.io`).
- Thư viện AI `src/tdai` dùng chung cho backend và các script thực nghiệm, nên số liệu chương 4 là của đúng mã đang chạy.

```mermaid
erDiagram
  companies ||--o{ users : "nhân viên tuyển dụng"
  companies ||--o{ jobs : "đăng"
  categories ||--o{ jobs : "thuộc nhóm"
  users ||--o{ cvs : "sở hữu"
  users ||--o{ applications : "ứng tuyển"
  jobs ||--o{ applications : "nhận"
  cvs ||--o{ applications : "dùng"
  cvs ||--o{ chat_messages : "ngữ cảnh"
  users ||--o{ notifications : "nhận"
  users ||--o{ saved_jobs : "lưu"
  jobs ||--o{ saved_jobs : "được lưu"
  users { int id PK; string email UK; string password_hash; string role; bool is_active; int company_id FK; string phone; bool job_alerts; datetime consent_at }
  jobs { int id PK; string title; string category FK; string subcategory; string work_type; json skills; string edu_min; int exp_months; text requirements; vector embedding; bool is_open; date deadline; float auto_review_min; string source; string source_id; string external_url; string org_name; string pay_text; datetime seen_at }
  source_syncs { int id PK; string source; string trigger; json queries; int fetched; int created; int updated; int closed; string error; datetime started_at }
  cvs { int id PK; int owner_id FK; text text_anonymized; json parsed; string parse_method; string parse_status; json category_suggestions; vector embedding }
  applications { int id PK; int job_id FK; int cv_id FK; int candidate_id FK; string status; float score; json score_breakdown; text note; datetime interview_at; datetime interview_reminded_at; float offer_salary; date offer_start; date offer_deadline; text offer_message; string offer_response; string reject_reason }
  interviews { int id PK; int application_id FK; int round; datetime at; int duration_min; string mode; string location; string interviewer; text message; string status; string candidate_response; json scorecard; text notes; string result; datetime reminded_at }
  application_events { int id PK; int application_id FK; string actor; string type; json data; bool public; datetime created_at }
  notifications { int id PK; int user_id FK; string type; json data; bool read }
  chat_messages { int id PK; int user_id FK; int cv_id FK; string role; text content }
```

- `vector(384)` (pgvector) lưu embedding CV và tin; truy vấn láng giềng gần nhất bằng khoảng cách cosine.
- `applications` có ràng buộc duy nhất (job_id, candidate_id). Trạng thái: submitted → reviewing → interview → offered → hired, hoặc rejected ở bất kỳ bước nào trước hired; chỉ các bước chuyển trong `services/pipeline.py` (`FLOW`) hợp lệ — sai thì 409 (vào "interview" phải hẹn lịch, vào "offered" phải gửi thư mời; rejected → reviewing là mở lại). Mỗi hồ sơ có nhiều vòng `interviews` (phiếu đánh giá của người phỏng vấn nằm trong vòng, ứng viên không thấy) và nhật ký `application_events` (`public = false` là nội bộ: lý do từ chối, phiếu đánh giá).
  Từ "offered", ứng viên tự trả lời: nhận lời -> hired (`offer_response = accepted`), từ chối -> rejected (`declined`); NTD được báo.
- Ẩn danh khi sàng lọc: NTD chỉ thấy họ tên, email, SĐT (nếu ứng viên tự thêm) khi hồ sơ ở interview / offered / hired.
- File CV gốc lưu trên đĩa với tên ngẫu nhiên (uuid); CSDL chỉ lưu `text_anonymized`.

## 3.3 Lược đồ JSON trích xuất CV kèm bằng chứng

Định nghĩa: `tdai.extract_llm.SCHEMA` (structured output của Claude API). Mỗi giá trị là cặp `{value, evidence}`,
trong đó `evidence` là đoạn chép nguyên văn từ CV.

```json
{
  "title":            {"value": "Java Developer", "evidence": "JAVA DEVELOPER"},
  "technical_skills": [{"value": "spring boot", "evidence": "Kỹ năng: Java, Spring Boot, MySQL"}],
  "soft_skills":      [{"value": "làm việc nhóm", "evidence": "• Làm việc nhóm"}],
  "languages":        [{"value": "tiếng anh", "evidence": "TOEIC 750"}],
  "education_level":  {"value": "dai_hoc", "evidence": "Đại học Bách Khoa, Kỹ sư CNTT"},
  "experience":       [{"title": "Backend Developer", "start": "2023-03", "end": "present",
                        "evidence": "03/2023 - nay: Backend Developer tại Công ty ABC"}]
}
```

Kiểm tra sau khi LLM trả về (`tdai.extract_llm.verify`):
1. **Trích dẫn phải có thật**: chuẩn hóa cả trích dẫn và CV (NFC, chữ thường, bỏ ký tự trang trí, gộp khoảng trắng) rồi so khớp chuỗi con;
   cho phép lược bằng "…". Giá trị không có bằng chứng bị **loại** và ghi vào `dropped`.
2. `education_level` thuộc tập cố định `EDU_LEVELS`; ngoại ngữ chuẩn hóa về tên tiếng Việt.
3. **Số tháng kinh nghiệm do code tính** = hợp các khoảng thời gian đã kiểm chứng (không để LLM tự cộng).
4. **Nhất quán**: `consistency()` so hai lần chạy trên cùng CV (Jaccard theo trường).

Dự phòng: không có khóa API, hoặc LLM lỗi, thì dùng bộ trích xuất theo quy tắc `tdai.parser` (cùng khóa đầu ra, `parse_method = rule`).

## 3.4 Quy trình xử lý CV, so khớp, xếp hạng, gợi ý nhóm ngành

```mermaid
sequenceDiagram
  actor UV as Ứng viên
  participant FE as Giao diện
  participant API as FastAPI
  participant AI as tdai
  participant LLM as Claude API
  participant DB as PostgreSQL
  UV->>FE: tải CV
  FE->>API: POST /api/cvs (multipart)
  API->>DB: lưu CV (pending)
  API-->>FE: 201 (xử lý nền)
  API->>AI: đọc file (pdfplumber / python-docx / Tesseract OCR)
  AI->>AI: ẩn danh (tên, email, SĐT, URL, ngày sinh, MSSV, số nhà + họ tên chủ tài khoản)
  AI->>LLM: văn bản ĐÃ ẨN DANH + lược đồ JSON
  LLM-->>AI: JSON {value, evidence}
  AI->>AI: kiểm tra trích dẫn, loại giá trị không có bằng chứng
  AI->>AI: embedding CV; kNN trên 50 tin gần nhất (hiệu chỉnh cỡ nhóm) -> top-3 nhóm ngành
  AI->>DB: lưu parsed, embedding, category_suggestions (done)
  API--)FE: Socket.IO "cv_parsed"
  UV->>FE: xem gợi ý việc làm
  FE->>API: GET /api/match/jobs?cv_id=[&category&subcategory&work_type&origin]
  API->>DB: 100 tin gần nhất theo cosine (pgvector), bộ lọc nằm trong cùng truy vấn
  API->>AI: chấm điểm lại từng tin (score_cv_job)
  API-->>FE: top-k kèm thành phần điểm và lý do
```

**Chấm điểm CV–tin** (`tdai.scoring.score_cv_job`): đây là thuật toán, không dùng LLM.
- Thành phần:
  - kỹ năng: tỉ lệ kỹ năng của tin có trong CV;
  - ngữ nghĩa: cosine embedding, co giãn về [0, 1];
  - học vấn: đạt mức tối thiểu hay không;
  - kinh nghiệm: tỉ lệ số tháng so với yêu cầu, tối đa 1.
- Tổng điểm là trung bình có trọng số; thành phần nào thiếu dữ liệu thì bỏ và chuẩn hóa lại trọng số.
- Trọng số và mốc co giãn được chọn trên train/val bằng `scripts/eval/tune_scoring.py` (`reports/scoring.json`).
- Giải thích trả kèm: kỹ năng khớp / còn thiếu, đạt học vấn, kinh nghiệm x/y tháng, mức tương đồng.

**Xếp hạng ứng viên cho nhà tuyển dụng**: khi ứng tuyển, hệ thống tính và lưu `score` và `score_breakdown`.
Danh sách ứng viên của một tin được sắp theo `score` và báo cho nhà tuyển dụng qua Socket.IO.

**Gợi ý nhóm ngành** (`tdai.industry.IndustryKNN`, cấu hình `TUNED`):
- CV tiếng Anh (chữ có dấu riêng của tiếng Việt < 3%): dời vector CV nửa khoảng cách từ tâm CV tiếng Anh tới tâm JD (`align`), bù độ lệch giữa hai ngôn ngữ trong mô hình đa ngữ; CV tiếng Việt giữ nguyên;
- lấy k = 50 tin đã biết gần CV nhất theo cosine (pgvector);
- mỗi láng giềng bỏ phiếu cho nhóm ngành của nó với trọng số sim^16;
- hiệu chỉnh cỡ nhóm: phiếu của nhóm c nhân (n_c / n̄)^(−0,75), với n_c là số tin của nhóm (VietJobs lệch ~40 lần giữa nhóm đông nhất và ít nhất);
- trả top-3 nhóm ngành kèm tỉ lệ.

k, số mũ, α dò trên tập val (`scripts/eval/tune_industry.py`), mức dời tâm chọn bằng `tune_industry_en.py`; đánh giá Top-1/Top-3 trên test (`reports/industry.json`).

**Thử thêm kỹ năng** (`routers/match.py`, không LLM): tạo bản sao CV có thêm kỹ năng X, mã hóa lại vector, chấm lại các việc đang
được gợi ý bằng cùng `score_cv_job`, trả điểm trước/sau. "Kỹ năng nên bổ sung": lấy các kỹ năng còn thiếu hay gặp nhất ở việc được gợi ý,
thử từng kỹ năng (mã hóa mọi phương án trong một lần gọi mô hình) và xếp theo mức tăng điểm trung bình. Không sửa CV thật.

**Kiểm tra tin trước khi đăng** (`tdai.jd_check`, `services/job_check.py`): luật tìm câu chữ có thể phân biệt đối xử (giới tính, tuổi,
hôn nhân/thai sản, dân tộc/tôn giáo, ngoại hình, hộ khẩu) kèm trích dẫn và căn cứ BLLĐ 2019 (Điều 3 khoản 8, Điều 8); kiểm tra tin
còn thiếu gì; lấy 50 tin gần nhất theo vector để gợi ý kỹ năng, mức lương (p25/trung vị/p75), kinh nghiệm, nhóm ngành; đếm số ứng viên phù hợp.

**Tự động hóa quy trình** (`services/automation.py`, chạy nền 5 phút/lần; không bao giờ tự từ chối hay tự tuyển):
- sàng lọc sơ bộ: tin có `auto_review_min` thì hồ sơ mới đạt ngưỡng chuyển "Đang xem xét", báo ứng viên;
- nhắc lịch phỏng vấn trước 24 giờ cho cả ứng viên và NTD (`interview_reminded_at` chống nhắc lặp; đổi lịch thì nhắc lại);
- đóng tin quá hạn nộp (`deadline`), báo NTD; API chặn nộp hồ sơ vào tin quá hạn;
- lời mời nhận việc quá hạn trả lời: báo cả ứng viên và NTD (`offer_expired_at` chống báo lặp), **không** tự đổi trạng thái — NTD gia hạn hoặc kết thúc.

**Quy trình tuyển dụng có hướng dẫn** (`services/pipeline.py`, `routers/interviews.py`, `components/pipeline.tsx`): NTD không chọn trạng thái tùy ý mà bấm "bước tiếp theo" theo trạng thái hiện tại (`FLOW`); bước cần thông tin thì mở hộp thoại tương ứng — hẹn phỏng vấn (kiểm tra giờ tương lai, trùng lịch ±thời lượng với buổi khác của công ty, có thể vẫn hẹn), gửi thư mời (lương, ngày bắt đầu, hạn ≥ hôm nay; không gửi khi còn vòng chưa diễn ra), từ chối (lý do nội bộ + thư mẫu gửi ứng viên, tùy chọn). Phiếu đánh giá phỏng vấn (4 tiêu chí 1–5 + đề xuất) chỉ chấm được sau giờ phỏng vấn, là đánh giá của người — không trộn vào điểm phù hợp do thuật toán tính. "Việc cần làm" xếp ưu tiên: ứng viên xin đổi lịch > lời mời quá hạn > chờ chấm phiếu > chờ kết luận vòng > lời mời sắp hết hạn > hồ sơ chờ quá 3 ngày.

**Phòng phỏng vấn** (`pages/interview.tsx`, `/recruiter/applications/{id}/interviews/{iid}`): mỗi buổi đi theo 4 bước của người phỏng vấn,
trang tự mở bước nên làm theo tình trạng buổi. (1) Chuẩn bị: thông tin buổi, phản hồi ứng viên, nhắc ứng viên (`POST /api/interviews/{id}/remind`,
tối đa 1 lần/giờ), đổi lịch / hủy, bộ câu hỏi gợi ý sinh **theo mẫu** từ kết quả so khớp (kỹ năng khớp → kiểm chứng, kỹ năng thiếu → khả năng bù đắp,
chênh lệch kinh nghiệm/học vấn, câu hỏi thái độ) — không dùng LLM, kèm nhắc không hỏi thông tin phân biệt; (2) Phỏng vấn: vào phòng họp, đánh dấu câu
đã hỏi, điểm danh sau giờ hẹn (`POST /api/interviews/{id}/attendance`: đã phỏng vấn / ứng viên vắng mặt — ứng viên được báo); (3) Đánh giá: phiếu;
(4) Kết luận vòng (`PUT /api/interviews/{id}/result`: Đạt / Không đạt, nội bộ) rồi NTD tự chọn bước tiếp (hẹn vòng sau, gửi thư mời, từ chối kèm thư —
vắng mặt thì lý do "Vắng mặt"). Ghi chú người phỏng vấn (`PUT /api/interviews/{id}/notes`) luôn ở cột phải. Ghi chú, phiếu, kết luận không trả cho ứng viên.

**Báo cáo tuyển dụng** (`services/report.py`, `GET /api/applications/recruiter/report?job_id=&days=`, `pages/reports.tsx`):
thống kê lại các thao tác đã ghi, lọc theo tin và theo ngày nộp. Phễu chuyển đổi dựng lại **bước xa nhất** mỗi hồ sơ đã tới từ
nhật ký `application_events` + các vòng `interviews` + `offered_at` (hồ sơ bị từ chối ở vòng phỏng vấn vẫn được tính đã tới
"Phỏng vấn"), kèm tỷ lệ so với tổng và so với bước trước; thời gian (trung vị số ngày) từ lúc nộp tới lần phản hồi đầu của NTD,
lịch phỏng vấn, thư mời, nhận lời; phỏng vấn (số buổi theo tình trạng, tỷ lệ xác nhận, vắng mặt, kết luận Đạt, điểm phiếu trung bình,
đề xuất); thư mời (tỷ lệ nhận lời, chờ, quá hạn, lương trung vị); hồ sơ kết thúc theo lý do nội bộ và bước dừng; **điểm thuật toán
so với lựa chọn của NTD** (điểm trung bình của nhóm được mời phỏng vấn / bị từ chối trước phỏng vấn / đang chờ, tỷ lệ hồ sơ được mời
nằm trong top 3 xếp hạng của tin). Báo cáo chỉ đọc: không đổi trạng thái, không đưa ngược vào chấm điểm. Quản trị xem cùng số liệu
cho toàn hệ thống trong `GET /api/admin/stats` (khóa `pipeline`). Báo cáo của NTD có thêm khóa `sourcing` (lời mời ứng tuyển:
đã gửi, đã nộp, không quan tâm, chờ; tỷ lệ nộp; trung vị số ngày từ lời mời tới khi nộp).

**Tìm ứng viên tiềm năng + lời mời ứng tuyển** (`routers/talent.py`, bảng `invitations`, `components/talent.tsx`):
- Ứng viên tự bật "cho phép nhà tuyển dụng tìm thấy hồ sơ" trong Hồ sơ cá nhân (`users.discoverable`, **mặc định tắt** — chỉ xử lý
  khi có đồng ý, NĐ 13/2023); tắt lúc nào cũng được.
- `GET /api/talent/job/{id}`: pgvector lấy 300 CV gần tin nhất (chỉ ứng viên đã bật, còn hoạt động, CV đã phân tích), bỏ người đã nộp
  vào tin, chấm lại bằng `score_cv_job` (cùng thuật toán với hồ sơ ứng tuyển), mỗi người lấy CV điểm cao nhất. Trả bản ẩn danh: điểm có
  giải thích, kỹ năng, số tháng kinh nghiệm, học vấn, ngoại ngữ, nhóm ngành gần nhất — không có họ tên, email, SĐT, văn bản CV; mã tham
  chiếu là số CV.
- `POST /api/talent/job/{id}/invite`: chỉ tin đang mở của công ty mình, ứng viên còn cho phép, chưa nộp, chưa mời (unique
  `job_id, candidate_id`), tối đa 50 lời mời/tin; ứng viên nhận thông báo `job_invite`.
- Ứng viên thấy lời mời ở Việc cần làm, trang tin (biểu ngữ) và trang Việc đã ứng tuyển; **tự quyết định**: nộp hồ sơ (lời mời chuyển
  "đã nộp", nhật ký hồ sơ ghi "từ lời mời", NTD được báo) hoặc "Không quan tâm" (NTD chỉ thấy trạng thái). Hồ sơ nộp từ lời mời đi
  theo quy trình thường, vẫn ẩn danh tới vòng phỏng vấn. Tải dữ liệu của tôi có lời mời; xóa tài khoản xóa lời mời.

**Việc làm từ trang việc làm ngoài** (mở rộng theo GVHD; `services/sources.py`, `tdai/taxonomy.py`, TC45, `reports/sources.json`):
- Nguồn: Freelancer.com, Jobicy, Remotive, Himalayas (chỉ tin nhận ứng viên ở Việt Nam, `country=VN`) — API công khai, không cần khóa. Trang chặn truy cập tự động (vlance.vn) không dùng.
- **Hướng 1 — đồng bộ theo lịch**: vòng tự động hóa (5 phút/lần) kiểm tra khung giờ `EXTERNAL_SYNC_HOURS` (mặc định 7h, 19h giờ VN);
  mỗi khung chạy một lượt nền (khóa không chặn: không chạy chồng). Quản trị có thể bấm "Đồng bộ ngay" (`POST /api/admin/sources/sync`).
  Mỗi nguồn có khoảng cách tối thiểu giữa hai lượt thành công (Remotive ≥ 6 giờ, 1 lần gọi/lượt; Himalayas ≥ 2 giờ vì nguồn cache kết quả); lỗi của một nguồn được ghi
  vào `source_syncs` và không ảnh hưởng nguồn khác.
- **Hướng 2 — tự tìm theo CV**: `pick_queries` đếm theo người trên CV đã phân tích của ứng viên đang hoạt động: 2 nhóm ngành phổ biến
  nhất (đổi sang từ khóa tiếng Anh) + kỹ năng chữ Latin phổ biến, bỏ kỹ năng chung chung, **chỉ giữ mục có ở ≥ 2 ứng viên** — từ khóa
  gửi đi không truy ngược được một người cụ thể; không gửi CV ra ngoài. Mức phù hợp của tin tìm được vẫn tính bằng `score_cv_job`.
- **Ứng viên tự tìm cho một CV** (`GET/POST /api/match/external/{cv_id}`, `sources.search_for_cv`): hộp thoại cho xem trước
  đúng từ khóa sẽ gửi (`cv_queries`: từ khóa nhóm ngành top-1 + tên kỹ năng của CV có trong từ điển, tối đa 3), ứng viên bấm
  "Tìm ngay" thì Freelancer.com, Jobicy, Himalayas được gọi song song (mỗi từ khóa một lần, không lượt chung). Tin lưu chung
  bảng `jobs`; kết quả chỉ giữ tin cùng nhóm ngành với CV (`CV_SEARCH_GATE`, như gợi ý thường), xếp bằng `score_cv_job` với chính CV
  đó. Cách chọn từ khóa (chỉ kỹ năng / nhóm ngành + kỹ năng) và có lọc hay không được chọn trên CV val (`eval_sources.py` mục 6:
  kỹ năng chung như "project management" kéo về tin của ngành khác). 3 lượt/người/ngày
  (đếm trong bộ nhớ, một tiến trình uvicorn; mọi nguồn lỗi thì trả lượt); 429 khi hết lượt. Không giữ kết nối CSDL lúc gọi mạng;
  `source_syncs` ghi trigger `cv`, không lưu từ khóa, không tính vào khoảng cách tối thiểu của lượt đồng bộ.
- Chuẩn hóa (`norm_*`) về cột của bảng `jobs`: `source`, `source_id` (khóa chống trùng), `external_url`, `org_name`, `pay_text`,
  `work_type`, `source_category`, `deadline`, `seen_at`. Tin thiếu danh sách kỹ năng: tìm trong mô tả bằng từ điển của bộ đọc CV.
  Chạy mô hình ngoài phiên CSDL: mã hóa vector, nhóm ngành = danh mục gốc ánh xạ được (`CATEGORY_MAP`) hoặc kNN trên tin nội bộ
  (tin ngoài không làm láng giềng cho kNN), lĩnh vực con theo `tdai.taxonomy`.
- Vòng đời: tin có hạn nộp đóng khi quá hạn (như tin nội bộ); tin không có hạn đóng khi không còn thấy ở nguồn quá 3 ngày; thấy lại thì mở.
- **Lọc cùng nhóm ngành** (`recommend.industry_ok`): tin ngoài chỉ vào danh sách gợi ý, chatbot và báo việc của CV khi nhóm ngành
  của tin nằm trong top-3 nhóm ngành gợi ý cho CV. Lý do: tin ngoài không có yêu cầu học vấn, kinh nghiệm có cấu trúc nên điểm
  thuật toán kém phân biệt, tin tìm thêm cho ngành này dễ chen vào top-5 của ngành khác (đo ở `eval_sources.py`). Ứng viên tự chọn
  nhóm ngành thì không lọc; tin trong hệ thống không lọc.
- Sau lượt đồng bộ: ứng viên bật nhận gợi ý được báo (Socket.IO, một thông báo/người) nếu có tin mới đủ ngưỡng phù hợp.
- Ứng tuyển trên trang gốc: `POST /api/applications` với tin ngoài -> 409; giao diện hiện nút "Ứng tuyển trên …" mở trang gốc
  (`rel="noopener noreferrer"`) và ghi rõ nguồn. Thống kê tuyển dụng nội bộ (tổng quan, thị trường) không tính tin ngoài.
- **Lĩnh vực con + hình thức**: `tdai.taxonomy` — mỗi nhóm ngành có các lĩnh vực con theo từ khóa trên tiêu đề rồi kỹ năng; hình thức
  làm việc: toàn thời gian / bán thời gian, thời vụ / freelance, cộng tác viên / thực tập. `GET /api/jobs/facets` trả cây nhóm ngành ->
  lĩnh vực con kèm số tin (cache 5 phút); trang Việc làm bấm một nhóm ngành thì mở ra các lĩnh vực con.

**Dữ liệu nội bộ của NTD** không bao giờ trả cho ứng viên hay khách: schema tách bản công khai và bản nội bộ —
`ApplicationOut` (ứng viên) / `RecruiterApplicationOut` (thêm ghi chú hồ sơ, điểm phiếu, lý do từ chối),
`JobOut` (công khai) / `JobOwnerOut` (thêm ngưỡng sàng lọc sơ bộ, chỉ NTD sở hữu tin và quản trị),
`InterviewOut` bỏ `scorecard`, `notes`, `result` khi trả cho ứng viên; nhật ký hồ sơ chỉ trả dòng `public`.

**Phương pháp so sánh** (chương 4.3, `scripts/eval/eval_matching.py`, `reports/matching.json`):
- lọc từ khóa;
- TF-IDF;
- BM25 (âm tiết + bigram);
- Sentence Transformers;
- kết hợp α·BM25 + (1−α)·ST;
- GBDT trên toàn bộ đặc trưng.

**Chatbot hỗ trợ ứng viên** (`backend/app/services/chat.py`):
- Ngữ cảnh gồm CV đã ẩn danh, thông tin trích xuất, nhóm ngành gợi ý, và 5 việc làm gợi ý kèm điểm, thành phần điểm, kỹ năng khớp/thiếu.
- Câu hỏi của người dùng cũng được ẩn danh trước khi gửi.
- Lời nhắc hệ thống cấm LLM tự chấm hay sửa điểm và cấm bịa thông tin.
- Chế độ cơ bản nhận dạng ý định câu hỏi (`chat_intent.py`) bằng hồi quy logistic trên embedding e5 có sẵn; xác suất dưới 0,4 hoặc không nạp được mô hình thì dùng luật từ khóa. Yêu cầu sửa điểm luôn do luật chặn. Mô hình học lúc khởi động từ 300 câu mẫu, chạy hoàn toàn trên máy chủ (`reports/chatbot.json`).
- Hỏi việc theo hình thức (freelance, bán thời gian, thực tập, toàn thời gian) hoặc "trên trang khác" (`chat_rules.job_filter`): danh sách lọc bằng đúng bộ lọc của trang gợi ý, thứ hạng vẫn do `score_cv_job`; hỏi tiếp "vì sao việc 1" thì giữ bộ lọc của danh sách vừa hiện.
- Việc lấy từ trang ngoài được nêu tên nguồn và nhắc ứng tuyển trên trang gốc (cả hai chế độ); bộ kiểm tra căn cứ (`chat_check`) đối chiếu nguồn với đúng việc đó.
- Lịch sử hội thoại lưu theo CV, gửi kèm 10 lượt gần nhất.

## 3.5 Giao diện ba phân hệ

| Phân hệ | Trang | Tệp |
|---|---|---|
| Chung | Trang chủ (tìm nhanh, nhóm ngành, bức tranh thị trường, câu hỏi thường gặp), đăng nhập, đăng ký (chọn vai trò), tìm việc có bộ lọc, chi tiết tin + việc tương tự, thị trường việc làm, chính sách dữ liệu, hồ sơ cá nhân | `pages/home.tsx`, `pages/Auth.tsx`, `pages/candidate.tsx`, `pages/market.tsx`, `pages/privacy.tsx`, `pages/profile.tsx` |
| Ứng viên | Tổng quan (việc cần làm: thư mời cần trả lời, lời mời ứng tuyển của NTD, lịch phỏng vấn chưa xác nhận, CV đọc lỗi); CV của tôi (tải lên, trạng thái phân tích thời gian thực, kỹ năng + trích dẫn, nhóm ngành, gợi ý việc làm, ứng tuyển); Việc đã lưu; Việc đã ứng tuyển (tiến trình, lịch phỏng vấn: xác nhận / xin đổi lịch / .ics, thư mời nhận việc, thư từ chối, lịch sử hồ sơ); Thử thêm kỹ năng; Trợ lý AI (trang riêng + nút nổi) | `pages/candidate.tsx`, `pages/skills.tsx`, `pages/chat.tsx`, `components/ChatWidget.tsx` |
| Nhà tuyển dụng | Tổng quan (việc cần làm, xu hướng hồ sơ, phễu, lịch phỏng vấn); Báo cáo tuyển dụng (phễu, thời gian, phỏng vấn, thư mời, lý do từ chối, điểm thuật toán so với lựa chọn); Tin tuyển dụng (đăng/sửa/đóng, kiểm tra tin); Ứng viên của tin (danh sách, Kanban hoặc **Ứng viên tiềm năng** để mời ứng tuyển, nút bước tiếp theo, xem xét / từ chối kèm thư hàng loạt, so sánh 2–3 người, xuất CSV); Hồ sơ chi tiết (thanh các bước, CV ẩn danh, giải thích điểm, các vòng phỏng vấn + phiếu đánh giá, thư mời nhận việc, lịch sử hồ sơ, ghi chú); Lịch phỏng vấn | `pages/recruiter.tsx`, `components/pipeline.tsx`, `components/JobCheck.tsx`, `components/talent.tsx` |
| Quản trị | Thống kê (Recharts), người dùng (khóa/mở, mật khẩu tạm, xóa theo yêu cầu), tin tuyển dụng, nhóm ngành | `pages/admin.tsx` |

Bộ nhận diện (`frontend/src/index.css`): thanh bên và biểu ngữ màu "mực" (chàm thẫm, quầng sáng, lưới mờ), màu chủ đạo chàm,
điểm nhấn màu nghệ; chữ tiêu đề Be Vietnam Pro (thiết kế cho tiếng Việt), chữ nội dung Geist; mỗi nhóm ngành một màu riêng
(`categoryTone`) để dễ phân biệt khi lướt danh sách; tôn trọng `prefers-reduced-motion`.

Khi có sự cố: mỗi trang nằm trong `ErrorBoundary` (`components/ErrorBoundary.tsx`) — lỗi lúc hiển thị chỉ thay vùng nội dung
bằng thông báo + nút tải lại, thanh điều hướng vẫn dùng được; lỗi tải gói mã sau khi cập nhật phiên bản (trang đang mở trỏ tới
gói cũ) thì tự tải lại trang một lần. Lỗi dữ liệu 422 của API được backend dịch sang tiếng Việt (`app/validation.py`,
ví dụ "Mật khẩu: cần ít nhất 8 ký tự") trước khi giao diện hiện cho người dùng. Tiêu đề tab trình duyệt theo từng trang (`useTitle`).

Kiểm thử giao diện: `frontend/e2e/flow.spec.ts` (Playwright) đi hết luồng nhà tuyển dụng đăng tin → ứng viên tải CV → gợi ý → ứng tuyển
→ nhà tuyển dụng xem xếp hạng, và kiểm tra phân quyền.
