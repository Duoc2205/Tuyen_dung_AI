# Kết quả kịch bản kiểm thử chức năng

Sinh bởi `scripts/eval/eval_functional.py` lúc 2026-12-31T06:00:21. Tổng 53 kịch bản: 53 đạt, 0 không đạt, 0 bỏ qua.

| Mã | Phân hệ | Kịch bản | Công cụ | Kết quả |
|---|---|---|---|---|
| LC01 | Luồng chính | NTD đăng tin -> ứng viên tải CV, phân tích, gợi ý việc làm + nhóm ngành, hỏi chatbot (ẩn danh), ứng tuyển -> NTD xem xếp hạng có giải thích, đổi trạng thái -> admin thống kê. | pytest | Đạt |
| LC02 | Luồng chính | Có khóa -> trích xuất LLM kèm trích dẫn; LLM lỗi -> quay về quy tắc. | pytest | Đạt |
| TC01 | Xác thực | Đăng nhập sai mật khẩu -> 401. | pytest | Đạt |
| TC02 | Xác thực | Gọi API cần đăng nhập khi chưa có/sai token -> 401. | pytest | Đạt |
| TC03 | Xác thực | Đăng ký thiếu/sai dữ liệu (email sai định dạng, mật khẩu ngắn) -> 422 kèm thông báo tiếng Việt. | pytest | Đạt |
| TC04 | Ứng viên | Tải CV sai định dạng -> 415; file rỗng -> 422; vượt 10 MB -> 413. | pytest | Đạt |
| TC05 | Ứng viên | Ứng viên khác không xem/phân tích lại/hỏi chatbot trên CV không phải của mình -> 404; NTD -> 403. | pytest | Đạt |
| TC06 | Ứng viên | CV đã phân tích có kỹ năng, nhóm ngành gợi ý, không lộ thông tin liên hệ. | pytest | Đạt |
| TC07 | Ứng viên | Ứng tuyển bằng CV người khác -> 404; tin không tồn tại -> 404; ứng tuyển hợp lệ -> 201 kèm điểm. | pytest | Đạt |
| TC08 | Phân quyền | Ứng viên không đăng tin, không xem danh sách ứng viên, không vào API quản trị -> 403. | pytest | Đạt |
| TC09 | Nhà tuyển dụng | NTD sửa tin của mình -> 200; NTD công ty khác sửa/đóng tin -> 404. | pytest | Đạt |
| TC10 | Nhà tuyển dụng | NTD xem ứng viên đã xếp hạng kèm giải thích (kỹ năng khớp/thiếu, điểm thành phần). | pytest | Đạt |
| TC11 | Nhà tuyển dụng | NTD đổi trạng thái hồ sơ (kèm ghi chú), ứng viên thấy trạng thái mới nhưng không thấy ghi chú nội bộ của NTD; công ty khác -> 404; trạng thái sai -> 422. | pytest | Đạt |
| TC12 | Nhà tuyển dụng | NTD đóng tin -> ứng viên không ứng tuyển được nữa (404). | pytest | Đạt |
| TC13 | Quản trị | Admin khóa tài khoản -> không đăng nhập được, token cũ mất hiệu lực; mở khóa -> đăng nhập lại được; admin không tự khóa mình. | pytest | Đạt |
| TC14 | Quản trị | Admin thêm/sửa danh mục nhóm ngành; vai trò khác -> 403. | pytest | Đạt |
| TC15 | Quản trị | Thống kê theo vai trò, trạng thái hồ sơ; chỉ admin xem được. | pytest | Đạt |
| TC16 | Nhà tuyển dụng | NTD sửa kỹ năng yêu cầu của tin -> điểm và giải thích của hồ sơ đã nộp được chấm lại theo yêu cầu mới. | pytest | Đạt |
| TC17 | Ứng viên | Lọc tin theo địa điểm/lương/kinh nghiệm, sắp xếp theo lương; chi tiết tin có tên công ty; tin tương tự; số liệu trang chủ; mức phù hợp CV với một tin. | pytest | Đạt |
| TC18 | Nhà tuyển dụng | NTD xem hồ sơ chi tiết (CV ẩn danh, thứ hạng); họ tên/email/SĐT chỉ hiện từ khi mời phỏng vấn; công ty khác -> 404; trang tổng quan NTD đếm đúng. SĐT do ứng viên tự thêm ở hồ sơ, sai định dạng -> 422. | pytest | Đạt |
| TC19 | Thông báo | Thông báo được lưu (ứng viên nhận khi đổi trạng thái, NTD nhận khi có ứng viên mới); đánh dấu đã đọc. | pytest | Đạt |
| TC20 | Hồ sơ cá nhân | Sửa họ tên, thông tin công ty (NTD); đổi mật khẩu: sai mật khẩu cũ -> 400, đúng -> token mới cho phiên hiện tại, phiên cũ hết hiệu lực, đăng nhập bằng mật khẩu mới. | pytest | Đạt |
| TC21 | Quản trị | Admin xem mọi tin (kể cả đã đóng), ẩn/mở lại tin; không xóa được nhóm ngành đang có tin; thống kê theo ngày. | pytest | Đạt |
| TC22 | Nhà tuyển dụng | NTD xuất danh sách ứng viên đã xếp hạng ra CSV (UTF-8 BOM); vẫn ẩn danh trước vòng phỏng vấn; công ty khác -> 404. | pytest | Đạt |
| TC23 | Ứng viên | Đăng ký phải đồng ý xử lý dữ liệu (thiếu -> 422); ứng viên rút hồ sơ (NTD nhận thông báo); không xóa được CV đang gắn hồ sơ (409), rút xong thì xóa được, file gốc bị xóa khỏi đĩa; người khác -> 404. | pytest | Đạt |
| TC24 | Ứng viên | Tải về dữ liệu của tôi (JSON: tài khoản, thời điểm đồng ý, CV, hồ sơ, hội thoại); xóa tài khoản cần đúng mật khẩu, xóa sạch CV/hồ sơ; sau đó không đăng nhập được; NTD không tự xóa được. | pytest | Đạt |
| TC25 | Ứng viên | Ứng viên lưu/bỏ lưu tin (lưu lặp không nhân bản), xem danh sách đã lưu; NTD/khách không dùng được; tin đã lưu có trong dữ liệu tải về và bị xóa theo tài khoản. | pytest | Đạt |
| TC26 | Nhà tuyển dụng | NTD hẹn lịch phỏng vấn -> hồ sơ sang "Phỏng vấn", ứng viên thấy giờ/địa điểm và nhận thông báo; dời lịch, hủy lịch; không hẹn giờ quá khứ, không hẹn cho hồ sơ đã từ chối, NTD công ty khác không hẹn được. | pytest | Đạt |
| TC27 | Ứng viên | NTD đăng tin mới -> ứng viên có CV phù hợp (thuật toán chấm) nhận thông báo "job_match" kèm điểm; ứng viên tắt báo việc trong hồ sơ thì không nhận; NTD không nhận. | pytest | Đạt |
| TC28 | Ứng viên | Chưa có khóa Claude API -> chatbot chế độ cơ bản (source = rule) trả lời theo mẫu từ kết quả thuật toán (việc phù hợp, việc theo hình thức hoặc trang ngoài, giải thích điểm, kỹ năng thiếu, nhóm ngành, thông tin CV); có khóa nhưng LLM lỗi -> cũng về chế độ cơ bản. | pytest | Đạt |
| TC29 | Ứng viên | Chatbot chế độ cơ bản nhận dạng đúng ý định câu hỏi tiếng Việt có/không dấu. | pytest | Đạt |
| TC30 | Bảo mật | Sai mật khẩu 5 lần -> email bị khóa tạm (429, kể cả khi nhập đúng), email khác không bị ảnh hưởng, đăng nhập đúng trước ngưỡng thì xóa bộ đếm; file đổi đuôi (nội dung không phải PDF/PNG) bị từ chối 415. | pytest | Đạt |
| TC31 | Trang chung | Trang chủ có số nhóm ngành, lương theo nhóm, địa điểm và kỹ năng tuyển nhiều; tin mới làm mới số liệu. | pytest | Đạt |
| TC32 | Ứng viên | Ứng viên thử thêm kỹ năng còn thiếu -> điểm được thuật toán tính lại trên bản sao CV (không sửa CV); xếp hạng kỹ năng nên bổ sung theo mức tăng điểm; không thử được trên CV người khác. | pytest | Đạt |
| TC33 | Nhà tuyển dụng | NTD kiểm tra tin trước khi đăng -> cảnh báo câu chữ phân biệt (kèm trích dẫn), gợi ý kỹ năng/lương từ tin tương tự, số ứng viên phù hợp (chỉ con số); ứng viên không dùng được chức năng này. | pytest | Đạt |
| TC34 | Trang chung | Trang thị trường việc làm (công khai): lương theo kinh nghiệm/nhóm ngành, kỹ năng, địa điểm; lọc theo nhóm ngành; tin mới làm mới số liệu. | pytest | Đạt |
| TC35 | Nhà tuyển dụng | Ứng viên nhận lời / từ chối lời mời nhận việc (NTD được báo); NTD chuyển trạng thái nhiều hồ sơ cùng lúc (chỉ hồ sơ của công ty mình). | pytest | Đạt |
| TC36 | Tự động hóa | Tự động hóa — sàng lọc sơ bộ theo ngưỡng (chỉ chuyển "Đang xem xét", không tự loại), nhắc phỏng vấn trước 24 giờ (một lần), đóng tin quá hạn nộp và chặn nộp hồ sơ. | pytest | Đạt |
| TC37 | Nhà tuyển dụng | Quy trình có kiểm soát — không nhảy bước (Đã nộp -> Đã tuyển, đổi thẳng sang Phỏng vấn/Mời nhận việc bị chặn); từ chối kèm lý do nội bộ + thư cho ứng viên (ứng viên thấy thư, không thấy lý do), hủy vòng còn chờ; mở lại hồ sơ; nhật ký hồ sơ ghi đủ các bước. | pytest | Đạt |
| TC38 | Nhà tuyển dụng | Phỏng vấn nhiều vòng — không hẹn vòng mới khi vòng trước chưa diễn ra; cảnh báo trùng lịch trong công ty (vẫn hẹn được khi xác nhận); ứng viên xác nhận / xin đổi lịch (phải nêu lý do), NTD được báo và thấy trong việc cần làm; đổi giờ thì xác nhận lại; tải lịch .ics; phiếu đánh giá chỉ sau khi diễn ra, ứng viên không thấy; lịch phỏng vấn công ty. | pytest | Đạt |
| TC40 | Nhà tuyển dụng | Các bước của người phỏng vấn trên một buổi — ghi chú nội bộ (ứng viên không thấy), nhắc ứng viên (tối đa 1 lần/giờ), chưa đến giờ thì không điểm danh / kết luận; sau giờ: đánh dấu đã phỏng vấn -> nhắc chấm phiếu -> phiếu -> nhắc kết luận -> kết luận Đạt (trạng thái hồ sơ giữ nguyên, NTD tự làm bước sau); vòng khác: ứng viên vắng mặt -> ứng viên được báo, không chấm phiếu được; kết luận / phiếu là nội bộ. | pytest | Đạt |
| TC39 | Nhà tuyển dụng | Lời mời nhận việc có nội dung (lương, ngày bắt đầu, hạn trả lời) — hạn quá khứ bị chặn, không gửi khi còn vòng phỏng vấn chưa diễn ra; ứng viên thấy nội dung; quá hạn -> tự động báo cả hai bên (trạng thái giữ nguyên), ứng viên không nhận lời được nữa; NTD gia hạn -> ứng viên nhận lời -> Đã tuyển; NTD có thể xác nhận đã nhận việc thay ứng viên. | pytest | Đạt |
| TC41 | Nhà tuyển dụng | Báo cáo tuyển dụng của NTD — phễu dựng lại từ nhật ký (hồ sơ bị từ chối vẫn tính bước đã tới), thời gian tới khi tuyển, phỏng vấn / thư mời / lý do từ chối, điểm thuật toán so với lựa chọn của NTD; chỉ dữ liệu công ty mình, chỉ đọc (không đổi hồ sơ). Quản trị thấy cùng số liệu cho toàn hệ thống. | pytest | Đạt |
| TC42 | Bảo mật | Ma trận phân quyền — mọi API gắn với một tài nguyên cụ thể được gọi bằng tài khoản không sở hữu (ứng viên khác, NTD công ty khác, sai vai trò, khách) đều bị chặn (401/403/404) và dữ liệu không đổi; NTD không gắn công ty bị chặn ở mọi API NTD (không khớp nhầm tin VietJobs không có công ty); đổi mật khẩu -> token cũ bị từ chối ở cả API và Socket.IO; tài khoản bị khóa không kết nối Socket.IO được. | pytest | Đạt |
| TC43 | Nhà tuyển dụng | Tìm ứng viên tiềm năng + lời mời ứng tuyển — chỉ ứng viên tự bật cho phép tìm thấy hồ sơ mới hiện (mặc định tắt), hồ sơ ẩn danh (không họ tên/email/văn bản CV), xếp theo điểm thuật toán, bỏ người đã nộp; NTD mời -> ứng viên nhận thông báo, thấy lời mời, tự quyết định (không quan tâm / nộp hồ sơ -> lời mời "đã ứng tuyển", NTD được báo); không mời trùng, không mời người chưa cho phép, NTD công ty khác không xem/mời được; báo cáo đếm lời mời. | pytest | Đạt |
| TC44 | Quản trị | Quy trình hỗ trợ tài khoản và ràng buộc dữ liệu — quản trị cấp mật khẩu tạm (phiên cũ mất hiệu lực) và xóa tài khoản theo yêu cầu (ứng viên: xóa hẳn; NTD: ẩn danh, giữ tin của công ty); NTD mở lại tin đã đóng phải chọn hạn nộp mới; dữ liệu tin sai -> 422 (không phải 500); giới hạn số CV; không phân tích lại CV đang phân tích; CV kẹt "đang phân tích" sau khi khởi động lại được trả về trạng thái lỗi. | pytest | Đạt |
| TC45 | Ứng viên | Việc làm từ nguồn ngoài (nguồn giả lập, không gọi mạng) — một lượt đồng bộ thêm tin kèm nguồn, link gốc, thù lao gốc, hình thức làm việc, nhóm ngành (ánh xạ danh mục gốc; không ánh xạ được thì kNN) và lĩnh vực con; bỏ tin không phải tiếng Anh/Việt; chạy lại không nhân đôi, nguồn giới hạn số lần gọi (Remotive) không bị gọi lại trong 6 giờ; tin vào bộ lọc hình thức/nguồn/lĩnh vực con, bộ đếm lĩnh vực, điểm phù hợp theo CV (thuật toán), chỉ gợi ý/báo cho CV cùng nhóm ngành (top-3), gợi ý theo CV lọc được nhóm ngành -> lĩnh vực con, hình thức, nguồn; không ứng tuyển trong hệ thống (409); không lẫn vào thống kê thị trường; từ khóa tự tìm chỉ gồm kỹ năng có ở >= 2 ứng viên; tin không còn ở nguồn quá 3 ngày -> đóng; mỗi ứng viên nhiều nhất một thông báo gộp; quản trị xem trạng thái, người khác bị chặn. | pytest | Đạt |
| TC46 | Ứng viên | Ứng viên tự tìm thêm việc cho một CV trên trang khác (nguồn giả lập, không gọi mạng) — xem trước đúng từ khóa sẽ gửi: từ khóa nhóm ngành gợi ý + tên kỹ năng có trong từ điển, tối đa 3 (kỹ năng tự ghi lạ, kỹ năng chung chung không gửi); mỗi nguồn tìm theo từ khóa gọi một lần cho mỗi từ khóa, không gọi Remotive; kết quả lưu kèm nguồn, chỉ hiện tin cùng nhóm ngành với CV, chấm bằng thuật toán, xếp giảm dần; nguồn lỗi không chặn nguồn khác, mọi nguồn lỗi thì không tính lượt; lịch sử không lưu từ khóa và không chặn lượt đồng bộ; hết lượt trong ngày -> 429; CV người khác -> 404; nhà tuyển dụng -> 403; CV không có kỹ năng -> 422. | pytest | Đạt |
| E2E01 | Giao diện (e2e) | Luồng tuyển dụng đầy đủ | playwright | Đạt |
| E2E02 | Giao diện (e2e) | Phân quyền: ứng viên không vào được trang quản trị | playwright | Đạt |
| E2E03 | Giao diện (e2e) | Quản trị: xem thống kê, khóa và mở khóa tài khoản | playwright | Đạt |
| E2E04 | Giao diện (e2e) | Ứng viên mở trợ lý AI từ nút nổi | playwright | Đạt |
| E2E05 | Giao diện (e2e) | Ứng viên tải dữ liệu của mình và tự xóa tài khoản | playwright | Đạt |
