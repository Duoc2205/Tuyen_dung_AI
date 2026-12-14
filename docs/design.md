# Thiết kế hệ thống (tư liệu cho Chương 3)

Tài liệu mô tả thiết kế **đúng như mã nguồn hiện tại**; khi mã đổi thì cập nhật file này. Sơ đồ viết bằng Mermaid
(GitHub hiển thị trực tiếp; đưa vào báo cáo thì vẽ lại bằng draw.io theo đề cương).

## 3.1 Yêu cầu của ba nhóm người dùng

| Nhóm | Chức năng | API chính |
|---|---|---|
| Ứng viên | Đăng ký/đăng nhập; tải CV (PDF, DOCX, ảnh scan ≤ 10 MB); xem thông tin trích xuất kèm trích dẫn; gợi ý việc làm và nhóm ngành; ứng tuyển; theo dõi trạng thái; hỏi đáp chatbot | `/api/cvs`, `/api/match/jobs`, `/api/applications`, `/api/chat/{cv_id}` |
| Nhà tuyển dụng | Đăng/sửa/đóng tin; xem danh sách ứng viên đã xếp hạng kèm giải thích; cập nhật trạng thái hồ sơ, ghi chú | `/api/jobs`, `/api/applications/job/{id}`, `PATCH /api/applications/{id}` |
| Quản trị viên | Quản lý người dùng (khóa/mở), danh mục nhóm ngành, thống kê | `/api/admin/*` |

Phân quyền theo vai trò bằng JWT (`security.require(*roles)`); mỗi vai trò chỉ thấy dữ liệu của mình
(ứng viên chỉ thấy CV/đơn của mình; nhà tuyển dụng chỉ thấy ứng viên nộp vào tin của công ty mình). Không cho tự đăng ký admin.

Yêu cầu phi chức năng:
- **Bảo vệ dữ liệu cá nhân** (NĐ 13/2023/NĐ-CP): chỉ lưu và xử lý bản CV đã ẩn danh; không gửi PII cho LLM.
- **Thời gian phản hồi**: phân tích CV chạy nền, báo kết quả qua Socket.IO. Đo bằng Locust (`reports/load/`).
- **Giải thích được**: mọi điểm số có thành phần và lý do; mọi thông tin trích xuất bằng LLM có trích dẫn.
- **Hệ thống chỉ hỗ trợ**: không tự loại hay tuyển ứng viên.

## 3.2 Kiến trúc và cơ sở dữ liệu

```mermaid
flowchart LR
  U[Trình duyệt<br/>React + shadcn/ui] -->|HTTP /api, WebSocket /socket.io| N[nginx]
  N --> B[FastAPI + python-socketio]
  B --> DB[(PostgreSQL 17<br/>+ pgvector)]
  B --> AI[Thư viện tdai<br/>đọc CV, ẩn danh, trích xuất,<br/>embedding, BM25, kNN, chấm điểm]
  AI -->|chỉ văn bản đã ẩn danh| LLM[Claude API]
  AI --> M[Sentence Transformers<br/>multilingual-e5-small]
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
  users { int id PK; string email UK; string password_hash; string role; bool is_active; int company_id FK }
  jobs { int id PK; string title; string category FK; json skills; string edu_min; int exp_months; text requirements; vector embedding; bool is_open }
  cvs { int id PK; int owner_id FK; text text_anonymized; json parsed; string parse_method; string parse_status; json category_suggestions; vector embedding }
  applications { int id PK; int job_id FK; int cv_id FK; int candidate_id FK; string status; float score; json score_breakdown; text note }
  chat_messages { int id PK; int user_id FK; int cv_id FK; string role; text content }
```

- `vector(384)` (pgvector) lưu embedding CV và tin; truy vấn láng giềng gần nhất bằng khoảng cách cosine.
- `applications` có ràng buộc duy nhất (job_id, candidate_id). Trạng thái: submitted → reviewing → interview → offered / rejected / hired.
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
  AI->>AI: embedding CV; kNN trên 30 tin gần nhất -> top-3 nhóm ngành
  AI->>DB: lưu parsed, embedding, category_suggestions (done)
  API--)FE: Socket.IO "cv_parsed"
  UV->>FE: xem gợi ý việc làm
  FE->>API: GET /api/match/jobs?cv_id=
  API->>DB: 100 tin gần nhất theo cosine (pgvector)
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

**Gợi ý nhóm ngành** (`tdai.industry.IndustryKNN`):
- lấy k tin đã biết gần CV nhất theo cosine;
- mỗi láng giềng bỏ phiếu cho nhóm ngành của nó với trọng số sim^p;
- trả top-3 nhóm ngành kèm tỉ lệ.

Đánh giá bằng Top-1/Top-3 accuracy (`reports/industry.json`).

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
- Lịch sử hội thoại lưu theo CV, gửi kèm 10 lượt gần nhất.

## 3.5 Giao diện ba phân hệ

| Phân hệ | Trang | Tệp |
|---|---|---|
| Chung | Đăng nhập, đăng ký (chọn vai trò), danh sách việc làm (tìm theo từ khóa, nhóm ngành, phân trang) | `pages/Auth.tsx`, `pages/candidate.tsx` |
| Ứng viên | CV của tôi (tải lên, trạng thái phân tích thời gian thực, kỹ năng + trích dẫn, nhóm ngành, gợi ý việc làm, ứng tuyển); Đơn ứng tuyển; Trợ lý AI | `pages/candidate.tsx`, `pages/chat.tsx` |
| Nhà tuyển dụng | Tin của tôi (đăng/sửa/đóng); Ứng viên của tin (xếp hạng, thanh điểm, kỹ năng khớp/thiếu, đổi trạng thái, ghi chú) | `pages/recruiter.tsx` |
| Quản trị | Bảng thống kê (Recharts), quản lý người dùng | `pages/admin.tsx` |

Kiểm thử giao diện: `frontend/e2e/flow.spec.ts` (Playwright) đi hết luồng nhà tuyển dụng đăng tin → ứng viên tải CV → gợi ý → ứng tuyển
→ nhà tuyển dụng xem xếp hạng, và kiểm tra phân quyền.
