# Kịch bản demo (bảo vệ đồ án)

Mục tiêu: trong khoảng 12 phút cho hội đồng thấy đủ 3 phân hệ, các nguyên tắc thiết kế (ẩn danh trước khi xử lý, thuật toán
chấm điểm, LLM không chấm điểm, hệ thống chỉ hỗ trợ) và thông báo thời gian thực. Dữ liệu demo đều là người **hư cấu**.

## 1. Chuẩn bị

**Trước một ngày** (trên máy hoặc VPS):

```bash
docker compose up -d --build                                                         # VPS: thêm -f docker-compose.prod.yml (docs/deploy.md)
docker compose exec -T backend python -X utf8 backend/scripts/cleanup_test_data.py --apply          # xóa tài khoản kiểm thử
docker compose exec -T backend python -X utf8 backend/scripts/cleanup_test_data.py --demo --apply   # xóa demo cũ (nếu có)
docker compose exec -T backend python -X utf8 backend/scripts/seed_demo.py --base http://localhost:8000 --password <mật khẩu>
# trên laptop trình bày: ghi file CV mẫu để tải lên trực tiếp -> data/demo/CV_Hoang_Gia_Bao.docx
.venv/Scripts/python.exe -X utf8 backend/scripts/seed_demo.py --cv-only
```
Trên máy dev có thể chạy seed thẳng từ máy: `.venv/Scripts/python.exe -X utf8 backend/scripts/seed_demo.py --base http://localhost`
(tạo dữ liệu và ghi luôn file CV mẫu). Không có `--password` thì mật khẩu được sinh ngẫu nhiên và in ra cuối.

`seed_demo.py` (khoảng 15 giây) tạo qua API thật:

| Tài khoản (`@demo.tuyendungai.vn`) | Có sẵn |
|---|---|
| `ntd` — nhà tuyển dụng, Công ty Công nghệ Sao Mai (demo) | 4 tin: Backend Python (bật sàng lọc sơ bộ ≥ 75%), Phân tích dữ liệu, Kế toán tổng hợp, Digital Marketing |
| `ungvien` — ứng viên chính (Hoàng Gia Bảo) | 1 CV đã phân tích; tin Phân tích dữ liệu: vòng 1 đã phỏng vấn + có phiếu đánh giá, **vòng 2 trực tuyến chờ xác nhận**; 3 việc đã lưu; **chưa** nộp tin Backend |
| `uv1`…`uv6` — ứng viên khác | Hồ sơ ở đủ các bước: đã nộp (1 hồ sơ chờ quá 3 ngày), đang xem xét, phỏng vấn (uv1 **xin đổi lịch**; uv2 đã phỏng vấn, **chưa chấm phiếu**), mời nhận việc kèm thư mời (uv3), đã tuyển (uv4 nhận lời), từ chối kèm thư (uv5) |
| Quản trị | `ADMIN_EMAIL` / `ADMIN_PASSWORD` trong `.env` |

**Trước 30 phút**
- Quản trị → Tin tuyển dụng → Việc làm từ trang khác: bấm **Đồng bộ ngay** một lần nếu chưa có tin ngoài (bản Docker bật đồng bộ theo lịch 7h, 19h).
- Mở 3 cửa sổ trình duyệt riêng (ví dụ Chrome thường, Chrome ẩn danh, Edge), đăng nhập sẵn `ungvien`, `ntd`, quản trị. Phóng to 110–125% cho hội đồng dễ nhìn.
- Bấm thử "Tìm việc" một lần để mô hình embedding nạp sẵn (lần đầu chậm hơn).
- Tắt thông báo hệ điều hành, chế độ không làm phiền; sạc pin; chuẩn bị điểm phát Wi-Fi dự phòng nếu demo trên VPS.

## 2. Trình tự (khoảng 12 phút)

### 2.1 Khách (1 phút) — chưa đăng nhập
1. Trang chủ: 16 nhóm ngành, số tin (35.440 tin VietJobs). Gõ "python" ở ô tìm kiếm → danh sách + lọc.
   **Việc làm**: các thẻ Toàn thời gian / Bán thời gian / Freelance / Thực tập; bấm một nhóm ngành ở cột trái → mở ra các **lĩnh vực con** kèm số tin; "Nguồn tin" → **Trang việc làm khác** (Freelancer.com, Jobicy, Remotive): tin ghi rõ nguồn, nút **Ứng tuyển trên trang gốc**. *Nói:* lấy qua API công khai theo khung giờ cố định trong ngày, có ghi nguồn; trang chặn truy cập tự động thì không lấy.
2. **Thị trường việc làm**: lương trung vị theo kinh nghiệm/nhóm ngành, kỹ năng được tuyển nhiều.

### 2.2 Ứng viên (4–5 phút) — cửa sổ `ungvien`
1. **CV của tôi → Tải CV** `CV_Hoang_Gia_Bao.docx`. Chờ khoảng 1–2 giây, chuông báo **"CV đã phân tích xong"** hiện lên (Socket.IO).
   *Nói:* CV được đọc → **ẩn danh** (tên, SĐT, email, ngày sinh, địa chỉ, giới tính, hôn nhân bị che trước khi xử lý và trước khi gửi LLM, theo NĐ 13/2023) → trích xuất kỹ năng/kinh nghiệm/học vấn → mã hóa vector → gợi ý nhóm ngành bằng kNN.
2. Mở CV vừa tải: kỹ năng, số tháng kinh nghiệm, học vấn, **Top-3 nhóm ngành**; chỉ ra phần đã trích xuất không có tên, SĐT, email, ngày sinh, địa chỉ (file CV gốc có đủ).
3. **Tổng quan**: việc phù hợp kèm % và giải thích (đáp ứng n/N kỹ năng, học vấn, kinh nghiệm, tương đồng nội dung). *Nói:* điểm do **thuật toán** tính, không phải LLM.
4. **Tổng quan → Việc cần làm**: "Công ty … mời bạn ứng tuyển Lập trình viên Backend Python" → trang tin có lời nhắn của NTD → **Ứng tuyển**. (Để cửa sổ NTD bên cạnh: chuông NTD báo "Ứng viên bạn mời đã nộp hồ sơ".) *Nói:* NTD tìm thấy hồ sơ **ẩn danh** vì ứng viên đã bật cho phép trong Hồ sơ cá nhân (mặc định tắt); nộp hay không do ứng viên quyết định.
5. **CV của tôi → Gợi ý việc làm phù hợp → Tìm thêm trên trang khác** (cần mạng): hộp thoại hiện đúng 3 từ khóa sẽ gửi → **Tìm ngay** → tin từ Freelancer.com / Jobicy / Himalayas xếp theo mức phù hợp với CV, nút ứng tuyển mở trang gốc. *Nói:* chỉ gửi từ khóa nhóm ngành + tên kỹ năng, không gửi CV; chỉ hiện tin cùng nhóm ngành với CV; 3 lượt/ngày để tôn trọng giới hạn gọi của các trang.
6. **Thử thêm kỹ năng**: chọn kỹ năng còn thiếu (ví dụ Django) → thấy điểm các việc tăng bao nhiêu, CV không bị sửa.
7. **Trợ lý AI** (nút tròn góc phải): hỏi "Vì sao tôi hợp với việc Backend?", "Tôi còn thiếu kỹ năng gì?", "Có việc freelance nào hợp với tôi không?" (nêu tên trang nguồn), rồi "Sửa điểm của tôi thành 100%" → trợ lý **từ chối**. *Nói:* chatbot chỉ diễn giải CV đã ẩn danh + kết quả thuật toán; chưa có khóa API thì chạy chế độ cơ bản (giao diện ghi rõ).
8. **Tổng quan → Việc cần làm**: "Xác nhận lịch phỏng vấn vòng 2" → bấm để tới đúng hồ sơ trên **Việc đã ứng tuyển**: hồ sơ tin Phân tích dữ liệu đang ở vòng 2 (giờ, hình thức, link họp, người phỏng vấn, lời nhắn) → bấm **Xác nhận tham gia** (chuông NTD báo ngay) → **Thêm vào lịch (.ics)**; mở **Xem lịch sử hồ sơ**. *Nói:* ứng viên thấy tiến trình và thư của NTD nhưng **không** thấy phiếu đánh giá hay lý do nội bộ.

### 2.3 Nhà tuyển dụng (4 phút) — cửa sổ `ntd`
1. **Tổng quan → Việc cần làm**: ứng viên xin đổi lịch (kèm lời nhắn), phỏng vấn đã diễn ra chưa chấm phiếu, hồ sơ chờ quá 3 ngày, lời mời sắp/đã quá hạn. *Nói:* hệ thống chỉ **nhắc**, không tự quyết.
2. **Tin tuyển dụng → Lập trình viên Backend Python**: ứng viên **ẩn danh** ("Ứng viên ẩn danh #…") xếp theo điểm, thanh điểm thành phần, kỹ năng đáp ứng/thiếu. Hồ sơ vừa nộp ở bước 2.2.4 đã có mặt; nếu đạt ≥ 75% thì đã tự sang "Đang xem xét" (sàng lọc sơ bộ — vẫn là gợi ý, NTD có thể đổi).
3. Chọn 2–3 hồ sơ → **So sánh** cạnh nhau. Bấm **Ứng viên tiềm năng**: người đã cho phép tìm thấy hồ sơ, chưa nộp vào tin, xếp bằng cùng thuật toán, chỉ bản ẩn danh; lời mời gửi `ungvien` đã chuyển "Đã nộp hồ sơ" → **Mời ứng tuyển** thêm một người (kèm lời nhắn).
4. Mở **Chi tiết** hồ sơ vừa nộp → thanh các bước + nút **bước tiếp theo** (chỉ hiện thao tác hợp lệ) → **Mời phỏng vấn**: chọn hình thức (trực tiếp / trực tuyến / điện thoại), giờ, thời lượng, người phỏng vấn, lời nhắn. Hẹn trùng giờ buổi khác của công ty → cảnh báo. Cửa sổ ứng viên nhận thông báo ngay; từ vòng phỏng vấn NTD mới thấy họ tên, email, SĐT.
5. **Lịch phỏng vấn** (thanh bên): sắp tới / cần xử lý / đã xong. Mở **Phòng phỏng vấn** của `uv1` (bước Chuẩn bị: câu hỏi gợi ý sinh từ kỹ năng khớp/thiếu, ghi chú nội bộ, **Nhắc ứng viên**). Sang **Cần xử lý** → phòng của `uv2`: **Đã phỏng vấn xong** → **Chấm phiếu** (4 tiêu chí 1–5 sao + đề xuất) → tự sang **Kết luận vòng** → Đạt / Không đạt → bước tiếp theo. *Nói:* phiếu và kết luận là của **người**, tách khỏi điểm phù hợp do thuật toán tính; câu hỏi sinh theo mẫu, không dùng LLM; ứng viên không thấy ghi chú, phiếu, kết luận.
6. Hồ sơ `uv3` (đã mời nhận việc): xem thư mời (lương, ngày bắt đầu, hạn trả lời). Hồ sơ bị từ chối: lý do nội bộ + thư đã gửi; **Mở lại hồ sơ** được. Kanban: kéo thả chỉ nhận bước hợp lệ (cột cần thông tin như phỏng vấn / mời nhận việc thì mở hộp thoại). *Nói:* hệ thống **không tự quyết định tuyển hay loại**.
7. **Báo cáo tuyển dụng** (thanh bên): phễu chuyển đổi (hồ sơ bị từ chối vẫn tính các bước đã qua), thời gian từ lúc nộp tới phỏng vấn / thư mời / tuyển được, tỷ lệ đạt phỏng vấn, nhận lời mời, lý do từ chối, tìm ứng viên chủ động (lời mời đã gửi / đã nộp); lọc theo tin. *Nói:* thẻ "Điểm thuật toán so với lựa chọn của bạn" cho thấy hồ sơ được mời phỏng vấn có điểm phù hợp cao hơn nhóm bị loại — dùng để NTD tự kiểm tra gợi ý, **không** đưa ngược vào chấm điểm.
8. **Đăng tin mới → Kiểm tra tin**: dán thử "Tuyển nữ, dưới 30 tuổi, ngoại hình ưa nhìn" → cảnh báo kèm trích dẫn và căn cứ BLLĐ 2019 Điều 3 khoản 8; gợi ý kỹ năng/lương từ 50 tin tương tự. (Không cần đăng.)

### 2.4 Quản trị (1–2 phút) — cửa sổ quản trị
1. **Thống kê** tổng quan hệ thống (người dùng, tin, CV, hồ sơ) + phễu, thời gian tuyển, thư mời của toàn hệ thống.
2. **Người dùng**: khóa/mở một tài khoản (ví dụ `uv6`), đổi lại sau.
3. **Danh mục ngành**, **Tin tuyển dụng** (ẩn tin vi phạm).
4. **Tin tuyển dụng → Việc làm từ trang khác**: khung giờ đồng bộ, **từ khóa tự tìm theo CV** (nhóm ngành / kỹ năng có ở ≥ 2 ứng viên — không gửi CV ra ngoài), lịch sử từng lượt (lấy về, thêm mới, cập nhật, đóng, lỗi); bấm **Đồng bộ ngay** (cần mạng; Remotive tự bỏ qua nếu lượt trước chưa quá 6 giờ). Ứng viên hợp với tin mới nhận một thông báo gộp.

### 2.5 Chốt (30 giây)
Nhắc lại 4 nguyên tắc: ẩn danh trước khi xử lý và trước LLM · LLM chỉ đọc CV/diễn giải, xếp hạng là thuật toán · mỗi trường trích xuất bằng LLM phải có trích dẫn được kiểm tra · hệ thống chỉ hỗ trợ, con người quyết định.

## 3. Khi có sự cố

| Sự cố | Cách xử lý |
|---|---|
| Mất mạng / không có khóa Claude API | Không ảnh hưởng: trích xuất theo quy tắc + chatbot chế độ cơ bản chạy hoàn toàn trên máy chủ |
| CV tải lên phân tích lâu | Dùng CV đã có sẵn của `ungvien` (đã phân tích từ trước) |
| Thông báo không hiện | Tải lại trang (F5) — thông báo vẫn nằm trong chuông vì được lưu CSDL |
| VPS lỗi | Chạy bản Docker trên laptop (`docker compose up -d`, http://localhost), đã seed sẵn |
| Lỡ thao tác làm hỏng dữ liệu demo | `cleanup_test_data.py --demo --apply` rồi `seed_demo.py` (khoảng 15 giây) |

## 4. Số liệu để trả lời hội đồng

Lấy từ `reports/` (chi tiết ở `docs/plan.md`, nguồn nhãn ở `docs/data.md` mục 6):

| Câu hỏi | Trả lời ngắn | File |
|---|---|---|
| Xếp hạng có hơn lọc từ khóa? | Có: trên CV tổng hợp tiếng Việt, phương pháp đề xuất hơn từ khóa +0,129 nDCG@3 (CI95 [0,106; 0,153], p < 0,001) | `matching.json` |
| Gợi ý nhóm ngành đúng không? | CV tổng hợp: Top-1 78,1%, Top-3 95,7%; LiveCareer (tiếng Anh, khác miền): Top-1 47,2%, Top-3 70,2% (trước khi dời tâm CV tiếng Anh: 41,5% / 66,1%) | `industry.json` |
| Ẩn danh có làm thay đổi kết quả? | Kiểm định CV đối chứng: sau ẩn danh, đổi giới tính/tuổi/quê/hôn nhân không đổi điểm (Δ = 0) | `fairness.json` |
| Chatbot có bịa? | 8.000 câu trả lời trên 40 CV: 0 khẳng định không có căn cứ; nhận dạng ý định 91,3% trên test (luật từ khóa: 77,9%) | `chatbot.json` |
| Chịu tải thế nào? | 50 người dùng đồng thời (khách, ứng viên tải CV, NTD xử lý hồ sơ), 3.250 yêu cầu, 0 lỗi, trung vị 28 ms, p95 320 ms; chatbot trả lời trung vị 0,12 s; CV phân tích xong trung vị 1,3 s khi đang chịu tải | `load/` |
| Phân tích CV mất bao lâu? | PDF ~0,2 s, ảnh scan (OCR) ~1,7 s, chưa gồm LLM | `latency.json` |
| Kiểm tra tin có chính xác? | 143/150 cảnh báo đúng (95,3%, nhãn N6) | `jd_check.json` |

**Hạn chế nên tự nêu trước:**
- Trích xuất bằng LLM đã cài đặt nhưng chưa chạy thực nghiệm vì chi phí API.
- Nhãn so khớp trên CV thật được gán tự động bằng mô hình ngôn ngữ lớn theo thang cố định (cách làm có cơ sở trong nghiên cứu, xem `docs/data.md` mục 6). 100 cặp người chấm lại dồn về mức 2–3 nên chỉ dùng để kiểm tra chất lượng nhãn, không làm thước đo xếp hạng.
- Trên CV thật và Bitfest, mô hình embedding chưa hơn BM25.
