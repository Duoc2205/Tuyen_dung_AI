"""Chống dò mật khẩu: khóa tạm đăng nhập theo email sau nhiều lần sai liên tiếp.

Đếm trong bộ nhớ (backend chạy 1 tiến trình uvicorn); khởi động lại thì xóa bộ đếm — chấp nhận được cho quy mô đồ án.
Theo email (không theo IP) nên không chặn nhầm nhiều người dùng chung mạng / kiểm thử tải qua cùng một IP.
"""
import threading
import time
from collections import defaultdict, deque

from .config import settings

_fails: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


def _prune(q: deque, now: float):
    while q and now - q[0] > settings.login_lock_minutes * 60:
        q.popleft()


def locked_for(email: str) -> int:
    """Số giây còn bị khóa (0 = được thử đăng nhập)."""
    now = time.monotonic()
    with _lock:
        q = _fails.get(email)
        if not q:
            return 0
        _prune(q, now)
        if len(q) < settings.login_max_failures:
            return 0
        return max(1, int(settings.login_lock_minutes * 60 - (now - q[0])))


def record_failure(email: str):
    now = time.monotonic()
    with _lock:
        q = _fails[email]
        _prune(q, now)
        q.append(now)


def reset(email: str):
    with _lock:
        _fails.pop(email, None)
