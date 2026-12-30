# Sơ đồ thiết kế (draw.io) — Chương 3

Sơ đồ vẽ bằng draw.io theo đề cương (mục 5.2). File `.drawio` mở và sửa được bằng [app.diagrams.net](https://app.diagrams.net)
hoặc bản draw.io cài trên máy; ảnh `png/` (độ phân giải ×2) dùng để chèn thẳng vào báo cáo.

| File | Nội dung | Mục báo cáo |
|---|---|---|
| `01_usecase_tong_quat` | Ca sử dụng tổng quát: Khách, Ứng viên, Nhà tuyển dụng, Quản trị viên, Bộ hẹn giờ, Claude API | 3.1 |
| `02_usecase_ung_vien` | Phân rã ca sử dụng của ứng viên (tải CV, trích xuất kèm trích dẫn, gợi ý việc, ứng tuyển, trợ lý AI...) | 3.1 |
| `03_usecase_nha_tuyen_dung` | Phân rã ca sử dụng của nhà tuyển dụng (đăng tin, xếp hạng, so sánh, trạng thái, tự động hóa) | 3.1 |
| `04_usecase_quan_tri` | Phân rã ca sử dụng của quản trị viên | 3.1 |
| `05_tuan_tu_phan_tich_cv` | Trình tự: tải CV → đọc → ẩn danh → trích xuất → nhúng → nhóm ngành → gợi ý → thông báo Socket.IO | 3.2 |
| `06_tuan_tu_ung_tuyen_xep_hang` | Trình tự: ứng tuyển → chấm điểm thuật toán → NTD xem xếp hạng + giải thích → mời phỏng vấn | 3.2 |
| `07_tuan_tu_chatbot` | Trình tự: trợ lý AI (ẩn danh câu hỏi, có khóa Claude API / chế độ cơ bản) | 3.2 |
| `08_trang_thai_ho_so` | Sơ đồ trạng thái hồ sơ ứng tuyển (đến "Đã tuyển" / "Từ chối") | 3.3 |
| `09_erd` | Lược đồ CSDL (users, jobs, cvs, applications, notifications, ...) | 3.3 |
| `10_kien_truc` | Kiến trúc triển khai Docker Compose (Caddy, nginx, FastAPI, PostgreSQL + pgvector, Claude API) | 3.4 |
| `11_tuan_tu_dong_bo_viec_ngoai` | Trình tự: đồng bộ việc làm từ trang ngoài theo khung giờ (từ khóa tổng hợp ≥ 2 ứng viên, khoảng cách tối thiểu từng nguồn, chuẩn hóa, mã hóa + nhóm ngành, báo việc gộp) | 3.2 |
| `12_tuan_tu_tim_them_theo_cv` | Trình tự: ứng viên tự tìm thêm việc cho một CV (xem trước từ khóa, giới hạn lượt, 3 nguồn song song, lọc cùng nhóm ngành, chấm điểm thuật toán) | 3.2 |

## Sinh lại

Nội dung sơ đồ viết trong `scripts/docs/make_diagrams.py`, bám đúng mã nguồn (vai trò, API, bảng, trạng thái).
Khi mã đổi thì sửa script rồi chạy:

```bash
.venv/Scripts/python.exe -X utf8 scripts/docs/make_diagrams.py   # -> docs/diagrams/*.drawio
cd frontend && node scripts/render-diagrams.mjs                   # -> docs/diagrams/png/*.png
```

Bước xuất PNG dùng bộ hiển thị chính thức của draw.io (`viewer-static.min.js`, tải từ viewer.diagrams.net); nội dung sơ
đồ được vẽ trong trình duyệt cục bộ, không gửi lên mạng. Nếu sửa tay trong draw.io thì đừng chạy lại script (sẽ ghi đè).
