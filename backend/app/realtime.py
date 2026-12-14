"""Socket.IO: thông báo thời gian thực (CV phân tích xong, có ứng viên mới/xếp hạng mới).

Client kết nối kèm token: io(URL, {auth: {token}}) -> được đưa vào phòng "user:<id>".
"""
import jwt
import socketio

from .config import settings
from .security import ALGO

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=settings.cors_origins)


@sio.event
async def connect(sid, environ, auth):
    try:
        uid = int(jwt.decode((auth or {}).get("token", ""), settings.jwt_secret, algorithms=[ALGO])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return False  # từ chối kết nối không có token hợp lệ
    await sio.enter_room(sid, f"user:{uid}")


async def notify(user_id: int, event: str, data: dict):
    """Lưu thông báo (để xem lại ở chuông thông báo) rồi đẩy thời gian thực nếu người dùng đang mở trang."""
    from starlette.concurrency import run_in_threadpool

    def save():
        from .db import SessionLocal
        from .models import Notification
        with SessionLocal() as db:
            n = Notification(user_id=user_id, type=event, data=data)
            db.add(n)
            db.commit()
            return n.id
    try:
        data = {**data, "notification_id": await run_in_threadpool(save)}
    except Exception:  # lưu lỗi không được chặn thông báo thời gian thực
        pass
    await sio.emit(event, data, room=f"user:{user_id}")
