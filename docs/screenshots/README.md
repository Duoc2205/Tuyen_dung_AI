# Ảnh màn hình giao diện (chương 4 — Xây dựng hệ thống)

Sinh bằng `frontend/scripts/screenshots.mjs` từ dữ liệu demo (người hư cấu, `backend/scripts/seed_demo.py`), khung 1440 px.
Mọi họ tên, email, SĐT trong ảnh là hư cấu; hồ sơ phía nhà tuyển dụng hiện "Ứng viên ẩn danh #…" cho tới vòng phỏng vấn, đúng như hệ thống.

| Ảnh | Phân hệ | Nội dung | Mục báo cáo gợi ý |
|---|---|---|---|
| 01-khach-trang-chu | Khách | Trang chủ: tìm kiếm, 16 nhóm ngành, việc mới | 4.2 Giao diện chung |
| 02-khach-tim-viec | Khách | Tìm việc có lọc | 4.2 |
| 03-khach-linh-vuc-con | Khách | Bấm một nhóm ngành: các lĩnh vực con kèm số tin | 4.2 |
| 04-khach-viec-trang-ngoai | Khách | Việc làm từ trang khác (Freelancer.com, Jobicy, Remotive, Himalayas), lọc hình thức | 4.2 Mở rộng theo GVHD |
| 05-khach-chi-tiet-tin-ngoai | Khách | Chi tiết tin từ trang khác: ghi nguồn, thù lao gốc, nút ứng tuyển trên trang gốc | 4.2 |
| 06-khach-chi-tiet-tin | Khách | Chi tiết tin + việc tương tự | 4.2 |
| 07-khach-thi-truong | Khách | Thị trường việc làm (lương, kỹ năng, địa điểm) | 4.2 |
| 08-khach-dang-nhap | Khách | Đăng nhập (quên mật khẩu: liên hệ quản trị) | 4.2 |
| 09-ungvien-tong-quan | Ứng viên | Tổng quan: việc cần làm (xác nhận lịch phỏng vấn vòng 2, lời mời ứng tuyển của NTD), việc phù hợp, kỹ năng nên bổ sung, nhóm ngành | 4.2 Phân hệ ứng viên |
| 10-ungvien-cv-da-phan-tich | Ứng viên | CV đã phân tích (thông tin trích xuất, đã ẩn danh) | 4.2 |
| 11-ungvien-goi-y-theo-linh-vuc | Ứng viên | Gợi ý theo CV: chọn nhóm ngành hợp với CV → lĩnh vực con, hình thức, nguồn tin | 4.2 |
| 12-ungvien-tim-them-trang-khac | Ứng viên | Tìm thêm việc cho CV trên trang khác: xem trước đúng từ khóa sẽ gửi (nhóm ngành + kỹ năng, ≤ 3 từ khóa), số lượt còn lại | 4.2 Mở rộng theo GVHD |
| 13-ungvien-muc-phu-hop | Ứng viên | Mức phù hợp có giải thích trên trang tin; lời mời ứng tuyển của NTD (nộp hay không do ứng viên) | 4.2 |
| 14-ungvien-da-ung-tuyen | Ứng viên | Việc đã ứng tuyển: lời mời ứng tuyển đang chờ, tiến trình, lịch phỏng vấn vòng 2 (xác nhận / xin đổi lịch / .ics) | 4.2 |
| 15-ungvien-viec-da-luu | Ứng viên | Việc đã lưu | 4.2 |
| 16-ungvien-thu-them-ky-nang | Ứng viên | Thử thêm kỹ năng (điểm tăng theo thuật toán) | 4.2 |
| 17-ungvien-tro-ly-ai | Ứng viên | Trợ lý AI (chế độ cơ bản, trả lời từ kết quả thuật toán) | 4.2 Chatbot |
| 18-ntd-tong-quan | Nhà tuyển dụng | Tổng quan: việc cần làm (xin đổi lịch, chờ chấm phiếu, hồ sơ tồn), phễu, lịch sắp tới | 4.2 Phân hệ NTD |
| 19-ntd-tin-cua-toi | Nhà tuyển dụng | Quản lý tin | 4.2 |
| 20-ntd-ung-vien-xep-hang | Nhà tuyển dụng | Ứng viên xếp hạng kèm giải thích (ẩn danh) | 4.2 |
| 21-ntd-ung-vien-tiem-nang | Nhà tuyển dụng | Ứng viên tiềm năng của một tin: chỉ người đã cho phép tìm thấy hồ sơ, bản ẩn danh, xếp bằng thuật toán, trạng thái lời mời ứng tuyển | 4.2 |
| 22-ntd-chi-tiet-ho-so | Nhà tuyển dụng | Chi tiết hồ sơ: các bước, thao tác hợp lệ, 2 vòng phỏng vấn + phiếu đánh giá, lịch sử hồ sơ | 4.2 |
| 23-ntd-lich-phong-van | Nhà tuyển dụng | Lịch phỏng vấn của công ty (sắp tới / cần xử lý / đã xong) | 4.2 |
| 24-ntd-phong-phong-van | Nhà tuyển dụng | Phòng phỏng vấn, bước Chuẩn bị: thông tin buổi, nhắc ứng viên, bộ câu hỏi gợi ý từ kỹ năng khớp/thiếu, ghi chú nội bộ | 4.2 |
| 25-ntd-ket-luan-vong | Nhà tuyển dụng | Phòng phỏng vấn, bước Kết luận vòng: Đạt / Không đạt và bước tiếp theo | 4.2 |
| 26-ntd-bao-cao | Nhà tuyển dụng | Báo cáo tuyển dụng: phễu dựng từ nhật ký hồ sơ, thời gian tới từng mốc, phỏng vấn, thư mời, lý do từ chối, điểm thuật toán so với lựa chọn của NTD, tìm ứng viên chủ động | 4.2 |
| 27-ntd-hen-phong-van | Nhà tuyển dụng | Hộp thoại hẹn phỏng vấn (hình thức, thời lượng, người phỏng vấn, lời nhắn) | 4.2 |
| 28-ntd-phieu-danh-gia | Nhà tuyển dụng | Phiếu đánh giá phỏng vấn 4 tiêu chí (người chấm, tách khỏi điểm thuật toán) | 4.2 |
| 29-ntd-kiem-tra-tin | Nhà tuyển dụng | Kiểm tra tin trước khi đăng: cảnh báo câu chữ phân biệt, so với tin tương tự | 4.2 |
| 30-admin-thong-ke | Quản trị | Thống kê hệ thống (kèm phễu, thời gian tuyển, thư mời toàn hệ thống) | 4.2 Phân hệ quản trị |
| 31-admin-nguoi-dung | Quản trị | Quản lý người dùng: khóa/mở, cấp mật khẩu tạm, xóa tài khoản theo yêu cầu | 4.2 |
| 32-admin-tin-tuyen-dung | Quản trị | Quản lý tin (lọc tin của nhà tuyển dụng) | 4.2 |
| 33-admin-nguon-viec-ngoai | Quản trị | Việc làm từ trang khác: lịch đồng bộ, từ khóa tự tìm (≥ 2 ứng viên), số tin từng nguồn, Đồng bộ ngay | 4.2 Mở rộng theo GVHD |
| 34-admin-danh-muc | Quản trị | Danh mục nhóm ngành | 4.2 |

Chụp lại (cần hệ thống đang chạy + dữ liệu demo):

```bash
.venv/Scripts/python.exe -X utf8 backend/scripts/seed_demo.py --base http://localhost   # in ra mật khẩu chung
cd frontend && DEMO_PASSWORD=<mật khẩu> node scripts/screenshots.mjs                   # quản trị: ADMIN_EMAIL/ADMIN_PASSWORD trong .env
```

Ảnh 12 chỉ mở hộp thoại xem trước (không gọi trang ngoài, không tốn lượt); ảnh 17 gửi một câu hỏi cho trợ lý nếu hội thoại đang trống; ảnh 28 chọn sẵn vài sao (không lưu); ảnh 29 thêm tạm câu "Ưu tiên nam, tuổi từ 22 đến 30." vào hộp thoại sửa tin để thấy cảnh báo rồi đóng, không lưu.
