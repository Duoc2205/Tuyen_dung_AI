"""Cấu hình đọc từ biến môi trường / file .env ở gốc repo."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    app_env: str = "dev"  # "prod" khi triển khai VPS: bật kiểm tra cấu hình an toàn lúc khởi động
    database_url: str = "postgresql+psycopg://tdai:tdai_dev@localhost:5432/tdai"
    jwt_secret: str = "dev-secret-change-me"  # BẮT BUỘC đổi khi triển khai
    jwt_expire_minutes: int = 60 * 24
    upload_dir: Path = ROOT / "uploads"
    max_upload_mb: int = 10
    max_cvs_per_user: int = 10      # số CV tối đa mỗi ứng viên lưu (mỗi file tới max_upload_mb)
    login_max_failures: int = 5     # sai mật khẩu bấy nhiêu lần trong login_lock_minutes -> khóa tạm email đó
    login_lock_minutes: int = 15
    # origin của giao diện (dev: vite :5173; docker: nginx :80). Triển khai VPS: CORS_ORIGINS='["https://ten-mien"]'
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost"]
    admin_email: str | None = None      # tài khoản quản trị tạo lúc khởi động (nếu chưa có admin)
    admin_password: str | None = None
    anthropic_api_key: str | None = None
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "low"          # hỏi đáp ngắn: effort thấp đủ dùng, rẻ và nhanh
    chat_history_turns: int = 10     # số lượt hội thoại gần nhất gửi kèm
    llm_extract: bool = True         # có khóa API -> trích xuất CV bằng LLM kèm trích dẫn; lỗi -> quay về quy tắc
    llm_extract_effort: str = "low"
    job_alert_min_score: float = 0.6  # tin mới đạt điểm phù hợp (thuật toán) từ mức này -> báo cho ứng viên
    job_alert_max: int = 50           # tối đa số ứng viên được báo cho một tin
    embed_model: str = "intfloat/multilingual-e5-small"
    embed_concurrency: int = 2          # số lượt chạy mô hình embedding cùng lúc (CPU)
    db_pool_size: int = 10              # kết nối CSDL thường trực (+ db_max_overflow khi cao điểm)
    db_max_overflow: int = 20
    automation_interval: int = 300   # giây giữa hai lượt tự động hóa (nhắc phỏng vấn, đóng tin quá hạn, sàng lọc sơ bộ); 0 = tắt
    warm_up: bool = True  # nạp sẵn mô hình khi khởi động (WARM_UP=false để tắt)
    embed_dim: int = 384
    # việc làm từ nguồn ngoài (services/sources): Freelancer.com, Jobicy, Remotive, Himalayas — API công khai, ghi nguồn, ứng tuyển trên trang gốc
    external_sync: bool = False          # bật trong docker-compose; tắt khi chạy pytest/CI (không gọi mạng)
    external_sync_hours: str = "7,19"    # giờ Việt Nam đồng bộ mỗi ngày (cố định, theo lịch)
    external_skill_queries: int = 6      # số kỹ năng phổ biến trong CV dùng để tự tìm thêm việc (hướng 2)
    external_min_candidates: int = 2     # kỹ năng phải có ở CV của ít nhất từng này ứng viên mới thành từ khóa (không lộ CV riêng ai)
    external_cv_search_daily: int = 3    # số lượt ứng viên tự bấm "Tìm thêm việc" cho CV mỗi ngày (gửi <= 3 từ khóa: nhóm ngành + kỹ năng)
    external_close_after_days: int = 3   # tin không còn thấy ở nguồn sau từng này ngày -> đóng

    def production_problems(self) -> list[str]:
        """Các cấu hình mặc định/yếu không được phép khi APP_ENV=prod."""
        p = []
        if self.jwt_secret == "dev-secret-change-me" or len(self.jwt_secret) < 32:
            p.append("JWT_SECRET phải đổi, dài ít nhất 32 ký tự")
        if "tdai_dev" in self.database_url:
            p.append("POSTGRES_PASSWORD đang là mật khẩu dev")
        if self.admin_password and (self.admin_password in ("Admin@12345", "doi-mat-khau-nay") or len(self.admin_password) < 10):
            p.append("ADMIN_PASSWORD đang là mặc định hoặc quá ngắn (< 10 ký tự)")
        if any("localhost" in o for o in self.cors_origins):
            p.append("CORS_ORIGINS phải là tên miền thật (https://...)")
        return p


settings = Settings()
