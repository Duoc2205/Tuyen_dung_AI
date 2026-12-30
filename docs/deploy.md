# Triển khai lên VPS (đề cương 5.2, lịch 15–18/02)

Mục tiêu: chạy cả hệ thống (PostgreSQL + pgvector, FastAPI, React/nginx) bằng Docker Compose trên một VPS, truy cập qua HTTPS bằng tên miền.

## 1. Yêu cầu

| Hạng mục | Tối thiểu | Ghi chú |
|---|---|---|
| VPS | 2 vCPU, 4 GB RAM, 30 GB SSD, Ubuntu 22.04/24.04 | Mô hình embedding chạy CPU (~0,5 GB RAM); OCR Tesseract tốn CPU |
| Tên miền | 1 tên miền/tên miền con trỏ bản ghi A về IP VPS | Cần cho HTTPS (Let's Encrypt). Có thể dùng tên miền miễn phí |
| Cổng mở | 22 (SSH), 80, 443 | CSDL **không** mở ra ngoài |

## 2. Cài đặt trên VPS

```bash
# Docker + Compose plugin
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER && newgrp docker
# tường lửa
sudo ufw allow OpenSSH && sudo ufw allow 80,443/tcp && sudo ufw enable

git clone https://github.com/Duoc2205/Tuyen_dung_AI.git && cd Tuyen_dung_AI
```

## 3. Dữ liệu cần mang lên

`data/` không có trong Git. Backend chỉ cần **một file** khi chạy: `data/processed/vietjobs/jobs_clean.parquet`
(~28 MB; từ điển kỹ năng cho bộ trích xuất và tin tuyển dụng để nạp demo). Từ máy dev:

```bash
ssh user@IP "mkdir -p ~/Tuyen_dung_AI/data/processed/vietjobs"
scp data/processed/vietjobs/jobs_clean.parquet user@IP:~/Tuyen_dung_AI/data/processed/vietjobs/
# (nên có) vector tin đã mã hóa lúc thực nghiệm, ~48 MB -> nạp tin không phải mã hóa lại trên CPU VPS
ssh user@IP "mkdir -p ~/Tuyen_dung_AI/data/cache/emb/intfloat__multilingual-e5-small"
scp data/cache/emb/intfloat__multilingual-e5-small/jd.npz user@IP:~/Tuyen_dung_AI/data/cache/emb/intfloat__multilingual-e5-small/
```

**Không** mang `data/private/` (CV thật, bảng ánh xạ) hay `data/review/` lên VPS.

## 4. Cấu hình `.env` trên VPS

```bash
cp .env.example .env && nano .env
```

| Biến | Giá trị |
|---|---|
| `DOMAIN` | tên miền, ví dụ `tuyendung.example.com` (không có `https://`) |
| `POSTGRES_PASSWORD` | mật khẩu mạnh, sinh bằng `openssl rand -hex 16` |
| `JWT_SECRET` | `openssl rand -hex 32` |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | tài khoản quản trị đầu tiên; mật khẩu ≥ 10 ký tự, không dùng mặc định |
| `ANTHROPIC_API_KEY` | khóa Claude API (bỏ trống -> trích xuất theo quy tắc, chatbot chế độ cơ bản không cần LLM) |

Không cần đặt `CORS_ORIGINS`: bản prod tự lấy `https://$DOMAIN`. Backend chạy `APP_ENV=prod` và **từ chối khởi động**
nếu còn khóa/mật khẩu mặc định (xem `Settings.production_problems` trong `backend/app/config.py`).

## 5. Khởi chạy

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose logs -f backend          # chờ "Application startup complete"
# nạp toàn bộ 35.440 tin VietJobs (train + val + test) + embedding: lấy từ jd.npz nếu đã chép,
# tin còn thiếu mới mã hóa lại (~1.900 tin, vài phút; không có jd.npz thì ~35k tin, có thể tới cả giờ)
docker compose exec backend python -X utf8 backend/scripts/seed_vietjobs.py --split all --embed
```

Kiểm tra: `https://DOMAIN/api/health` trả `{"status":"ok"}`, đăng nhập bằng tài khoản quản trị ở `.env`.
Lần đầu Caddy cần vài giây để lấy chứng chỉ HTTPS (tên miền phải trỏ đúng IP trước đó).

## 6. Kiểm thử sau triển khai (số liệu cho chương 4.4)

Từ máy dev (không chạy trên VPS để tránh đo lẫn tải của công cụ kiểm thử):

```bash
cd frontend && E2E_BASE_URL=https://DOMAIN E2E_ADMIN_EMAIL=... E2E_ADMIN_PASSWORD=... npx playwright test
.venv/Scripts/locust -f tests/load/locustfile.py --host https://DOMAIN --headless -u 50 -r 5 -t 2m --csv reports/load/vps
```

Kiểm thử tạo tài khoản `@example.com` (Locust tự tạo ứng viên + CV và nhà tuyển dụng); xóa sau buổi đo:
`docker compose exec -T backend python -X utf8 backend/scripts/cleanup_test_data.py --apply` (xóa cả file CV đã tải lên).

Sau đó tạo dữ liệu demo cho buổi bảo vệ (tài khoản hư cấu `@demo.tuyendungai.vn`, kịch bản ở `docs/demo.md`):
`docker compose exec -T backend python -X utf8 backend/scripts/seed_demo.py --base http://localhost:8000 --password <mật khẩu>`;
tạo lại thì xóa trước bằng `cleanup_test_data.py --demo --apply`.

## 7. Cập nhật, sao lưu, sự cố

```bash
git pull && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build   # cập nhật
sh deploy/backup.sh                                       # sao lưu CSDL + CV tải lên vào backups/ (giữ 7 bản)
crontab -e   # 0 3 * * * cd ~/Tuyen_dung_AI && sh deploy/backup.sh >> backups/backup.log 2>&1
# khôi phục: docker compose exec -T db pg_restore -U tdai -d tdai --clean < backups/db_YYYYMMDD_HHMM.dump
```

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| Backend thoát ngay, log "Cấu hình chưa an toàn" | Còn giá trị mặc định trong `.env` (log liệt kê biến cần sửa) |
| Không vào được HTTPS | Tên miền chưa trỏ về IP, hoặc cổng 80/443 bị chặn: `docker compose logs caddy` |
| CV kẹt ở "đang phân tích" | Thiếu `jobs_clean.parquet` hoặc hết RAM: `docker compose logs backend`, `free -h` |
| Trang không tự cập nhật khi CV xong | Socket.IO bị chặn; giao diện vẫn tự hỏi lại mỗi 3 giây |

## 8. Dữ liệu cá nhân (NĐ 13/2023/NĐ-CP)

- CV tải lên nằm trong volume `uploads` trên VPS; chỉ chủ CV xem được qua API. Văn bản đã **ẩn danh** trước khi phân tích và trước khi gửi Claude API.
- Demo chỉ dùng CV tổng hợp hoặc CV có đồng ý; xóa volume khi kết thúc demo: `docker compose down -v` (xóa cả CSDL).
