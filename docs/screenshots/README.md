# Ảnh màn hình giao diện (chương 4 — Xây dựng hệ thống)

Sinh bằng `frontend/scripts/screenshots.mjs` từ dữ liệu demo (người hư cấu, `backend/scripts/seed_demo.py`), khung 1440 px.
Mọi họ tên, email, SĐT trong ảnh là hư cấu; hồ sơ phía nhà tuyển dụng hiện "Ứng viên ẩn danh #…" đúng như hệ thống.

| Ảnh | Phân hệ | Nội dung | Mục báo cáo gợi ý |
|---|---|---|---|
| 01-khach-trang-chu | Khách | Trang chủ: tìm kiếm, 16 nhóm ngành, việc mới | 4.2 Giao diện chung |
| 02-khach-tim-viec | Khách | Tìm việc có lọc | 4.2 |
| 03-khach-chi-tiet-tin | Khách | Chi tiết tin + việc tương tự | 4.2 |
| 04-khach-thi-truong | Khách | Thị trường việc làm (lương, kỹ năng, địa điểm) | 4.2 |
| 05-khach-dang-nhap | Khách | Đăng nhập | 4.2 |
| 06-ungvien-tong-quan | Ứng viên | Tổng quan: việc phù hợp, lịch phỏng vấn, kỹ năng nên bổ sung, nhóm ngành | 4.2 Phân hệ ứng viên |
| 07-ungvien-cv-da-phan-tich | Ứng viên | CV đã phân tích (thông tin trích xuất, đã ẩn danh) | 4.2 |
| 08-ungvien-muc-phu-hop | Ứng viên | Mức phù hợp có giải thích trên trang tin | 4.2 |
| 09-ungvien-da-ung-tuyen | Ứng viên | Việc đã ứng tuyển, trạng thái | 4.2 |
| 10-ungvien-viec-da-luu | Ứng viên | Việc đã lưu | 4.2 |
| 11-ungvien-thu-them-ky-nang | Ứng viên | Thử thêm kỹ năng (điểm tăng theo thuật toán) | 4.2 |
| 12-ungvien-tro-ly-ai | Ứng viên | Trợ lý AI (chế độ cơ bản, trả lời từ kết quả thuật toán) | 4.2 Chatbot |
| 13-ntd-tong-quan | Nhà tuyển dụng | Tổng quan tuyển dụng | 4.2 Phân hệ NTD |
| 14-ntd-tin-cua-toi | Nhà tuyển dụng | Quản lý tin | 4.2 |
| 15-ntd-ung-vien-xep-hang | Nhà tuyển dụng | Ứng viên xếp hạng kèm giải thích (ẩn danh) | 4.2 |
| 16-ntd-chi-tiet-ho-so | Nhà tuyển dụng | Chi tiết hồ sơ ứng viên ở vòng phỏng vấn | 4.2 |
| 17-ntd-kiem-tra-tin | Nhà tuyển dụng | Kiểm tra tin trước khi đăng: cảnh báo câu chữ phân biệt, so với tin tương tự | 4.2 |
| 18-admin-thong-ke | Quản trị | Thống kê hệ thống | 4.2 Phân hệ quản trị |
| 19-admin-nguoi-dung | Quản trị | Quản lý người dùng | 4.2 |
| 20-admin-tin-tuyen-dung | Quản trị | Quản lý tin | 4.2 |
| 21-admin-danh-muc | Quản trị | Danh mục nhóm ngành | 4.2 |

Chụp lại (cần hệ thống đang chạy + dữ liệu demo):

```bash
.venv/Scripts/python.exe -X utf8 backend/scripts/seed_demo.py --base http://localhost   # in ra mật khẩu chung
cd frontend && DEMO_PASSWORD=<mật khẩu> node scripts/screenshots.mjs                   # quản trị: ADMIN_EMAIL/ADMIN_PASSWORD trong .env
```

Ảnh 12 gửi một câu hỏi cho trợ lý nếu hội thoại đang trống; ảnh 17 thêm tạm câu "Ưu tiên nam, tuổi từ 22 đến 30." vào hộp thoại sửa tin để thấy cảnh báo rồi đóng, không lưu.
