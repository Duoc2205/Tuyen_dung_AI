# Kết quả kịch bản kiểm thử chức năng

Sinh bởi `scripts/eval/eval_functional.py` lúc 2026-12-15T03:35:36. Tổng 21 kịch bản: 21 đạt, 0 không đạt, 0 bỏ qua.

| Mã | Phân hệ | Kịch bản | Công cụ | Kết quả |
|---|---|---|---|---|
| LC01 | Luồng chính | NTD đăng tin -> ứng viên tải CV, phân tích, gợi ý việc làm + nhóm ngành, hỏi chatbot (ẩn danh), ứng tuyển -> NTD xem xếp hạng có giải thích, đổi trạng thái -> admin thống kê. | pytest | Đạt |
| LC02 | Luồng chính | Có khóa -> trích xuất LLM kèm trích dẫn; LLM lỗi -> quay về quy tắc. | pytest | Đạt |
| TC01 | Xác thực | Đăng nhập sai mật khẩu -> 401. | pytest | Đạt |
| TC02 | Xác thực | Gọi API cần đăng nhập khi chưa có/sai token -> 401. | pytest | Đạt |
| TC03 | Xác thực | Đăng ký thiếu/sai dữ liệu (email sai định dạng) -> 422. | pytest | Đạt |
| TC04 | Ứng viên | Tải CV sai định dạng -> 415; file rỗng -> 422; vượt 10 MB -> 413. | pytest | Đạt |
| TC05 | Ứng viên | Ứng viên khác không xem/phân tích lại/hỏi chatbot trên CV không phải của mình -> 404; NTD -> 403. | pytest | Đạt |
| TC06 | Ứng viên | CV đã phân tích có kỹ năng, nhóm ngành gợi ý, không lộ thông tin liên hệ. | pytest | Đạt |
| TC07 | Ứng viên | Ứng tuyển bằng CV người khác -> 404; tin không tồn tại -> 404; ứng tuyển hợp lệ -> 201 kèm điểm. | pytest | Đạt |
| TC08 | Phân quyền | Ứng viên không đăng tin, không xem danh sách ứng viên, không vào API quản trị -> 403. | pytest | Đạt |
| TC09 | Nhà tuyển dụng | NTD sửa tin của mình -> 200; NTD công ty khác sửa/đóng tin -> 404. | pytest | Đạt |
| TC10 | Nhà tuyển dụng | NTD xem ứng viên đã xếp hạng kèm giải thích (kỹ năng khớp/thiếu, điểm thành phần). | pytest | Đạt |
| TC11 | Nhà tuyển dụng | NTD đổi trạng thái hồ sơ (kèm ghi chú), ứng viên thấy trạng thái mới; công ty khác -> 404; trạng thái sai -> 422. | pytest | Đạt |
| TC12 | Nhà tuyển dụng | NTD đóng tin -> ứng viên không ứng tuyển được nữa (404). | pytest | Đạt |
| TC13 | Quản trị | Admin khóa tài khoản -> không đăng nhập được, token cũ mất hiệu lực; mở khóa -> đăng nhập lại được; admin không tự khóa mình. | pytest | Đạt |
| TC14 | Quản trị | Admin thêm/sửa danh mục nhóm ngành; vai trò khác -> 403. | pytest | Đạt |
| TC15 | Quản trị | Thống kê theo vai trò, trạng thái hồ sơ; chỉ admin xem được. | pytest | Đạt |
| TC16 | Nhà tuyển dụng | NTD sửa kỹ năng yêu cầu của tin -> điểm và giải thích của hồ sơ đã nộp được chấm lại theo yêu cầu mới. | pytest | Đạt |
| E2E01 | Giao diện (e2e) | Luồng tuyển dụng đầy đủ | playwright | Đạt |
| E2E02 | Giao diện (e2e) | Phân quyền: ứng viên không vào được trang quản trị | playwright | Đạt |
| E2E03 | Giao diện (e2e) | Quản trị: xem thống kê, khóa và mở khóa tài khoản | playwright | Đạt |
