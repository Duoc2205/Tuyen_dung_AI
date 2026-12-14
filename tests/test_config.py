"""Kiểm tra cấu hình an toàn khi triển khai (APP_ENV=prod)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.config import Settings  # noqa: E402


def test_default_config_is_rejected_in_production():
    bad = Settings(_env_file=None, admin_password="Admin@12345").production_problems()
    assert len(bad) == 4  # JWT, mật khẩu CSDL, mật khẩu admin, CORS localhost


def test_strong_config_passes():
    ok = Settings(_env_file=None, jwt_secret="x" * 40, database_url="postgresql+psycopg://tdai:Str0ngPw@db/tdai",
                  admin_password="MotMatKhauDai1", cors_origins=["https://demo.example.com"])
    assert ok.production_problems() == []
