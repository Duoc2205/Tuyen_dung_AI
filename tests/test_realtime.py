"""Socket.IO nhận kết nối cùng origin (mọi tên miền/cổng trang đang mở) và origin cấu hình, từ chối trang lạ."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.realtime import allowed_origin  # noqa: E402


def test_allowed_origin():
    env = lambda host: {"HTTP_HOST": host, "wsgi.url_scheme": "http"}  # noqa: E731
    assert allowed_origin("http://localhost:5173", env("x"))           # trong CORS_ORIGINS mặc định
    assert allowed_origin("http://localhost.", env("localhost."))      # cùng origin, tên có dấu chấm cuối
    assert allowed_origin("http://192.168.1.5:8080", env("192.168.1.5:8080"))
    assert not allowed_origin("http://evil.example", env("localhost"))
