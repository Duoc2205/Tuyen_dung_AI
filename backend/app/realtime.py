"""Socket.IO: thông báo thời gian thực (CV phân tích xong, có ứng viên mới/xếp hạng mới).

Client kết nối kèm token: io(URL, {auth: {token}}) -> được đưa vào phòng "user:<id>".
"""
import socketio

from .config import settings

def allowed_origin(origin, environ=None) -> bool:
    """Cho kết nối từ các origin cấu hình (CORS_ORIGINS) hoặc cùng origin với trang (frontend và Socket.IO cùng sau nginx).
    Chỉ so danh sách thì trình duyệt mở bằng tên khác (vd. "localhost." có dấu chấm cuối, IP máy) bị từ chối ->
    Socket.IO kết nối lại liên tục và giữ chỗ kết nối HTTP, làm các thao tác khác phải chờ."""
    if not origin or origin in settings.cors_origins:
        return True
    env = environ or {}
    scheme = env.get("HTTP_X_FORWARDED_PROTO", env.get("wsgi.url_scheme", "http")).split(",")[0].strip()
    return origin == f"{scheme}://{env.get('HTTP_HOST', '')}"


sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=allowed_origin)


@sio.event
async def connect(sid, environ, auth):
    """Từ chối kết nối khi token sai/hết hạn, tài khoản bị khóa hoặc token cấp trước lần đổi mật khẩu (như API)."""
    from starlette.concurrency import run_in_threadpool

    from .db import SessionLocal
    from .security import user_from_token

    def check() -> int | None:
        with SessionLocal() as db:
            u = user_from_token(str((auth or {}).get("token") or ""), db)
            return u.id if u else None
    uid = await run_in_threadpool(check)
    if uid is None:
        return False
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
