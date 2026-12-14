"""Cấu hình đọc từ biến môi trường / file .env ở gốc repo."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://tdai:tdai_dev@localhost:5432/tdai"
    jwt_secret: str = "dev-secret-change-me"  # BẮT BUỘC đổi khi triển khai
    jwt_expire_minutes: int = 60 * 24
    upload_dir: Path = ROOT / "uploads"
    max_upload_mb: int = 10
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
    embed_model: str = "intfloat/multilingual-e5-small"
    embed_dim: int = 384


settings = Settings()
