"""Chặn yêu cầu quá lớn ngay khi đang nhận, trước khi FastAPI ghi file tạm ra đĩa.

Cần thiết vì FastAPI đọc hết file gửi lên rồi mới kiểm tra đăng nhập.
"""
from fastapi import Request
from starlette.exceptions import HTTPException

from app.core.config import settings
from app.core.errors import error_response

OVERHEAD = 64 * 1024  # phần đầu mục của multipart, ngoài nội dung file


class LimitBodySize:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        max_mb = settings.max_video_mb if scope["path"] == "/files/video" else settings.max_upload_mb
        limit = max_mb * 1024 * 1024 + OVERHEAD
        request = Request(scope)

        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > limit:
            return await error_response(request, 413)(scope, receive, send)

        received = 0

        async def limited_receive():
            # Phòng khi client không khai Content-Length
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise HTTPException(413)
            return message

        await self.app(scope, limited_receive, send)
