#!/bin/sh
# Sao lưu CSDL + CV đã tải lên (chạy trên VPS, đặt cron hằng ngày). Giữ 7 bản gần nhất.
set -e
cd "$(dirname "$0")/.."
mkdir -p backups
ts=$(date +%Y%m%d_%H%M)
docker compose exec -T db pg_dump -U tdai -Fc tdai > "backups/db_$ts.dump"
docker compose run --rm -T --no-deps -v "$PWD/backups:/backup" backend tar czf "/backup/uploads_$ts.tgz" -C /app uploads
ls -1t backups/db_*.dump | tail -n +8 | xargs -r rm --
ls -1t backups/uploads_*.tgz | tail -n +8 | xargs -r rm --
echo "Đã sao lưu: backups/db_$ts.dump, backups/uploads_$ts.tgz"
