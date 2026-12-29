"""Mọi lỗi trả về cùng một dạng: code, message, request_id."""
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

logger = logging.getLogger("app")

MESSAGES = {
    401: "Bạn cần đăng nhập",
    403: "Bạn không có quyền",
    404: "Không tìm thấy",
    405: "Phương thức không được hỗ trợ",
    413: "Dữ liệu gửi lên quá lớn",
    422: "Dữ liệu không hợp lệ",
    429: "Bạn thử quá nhiều lần, vui lòng đợi vài phút",
    500: "Lỗi hệ thống",
    503: "Dịch vụ tạm gián đoạn",
}


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str | None = None):
        self.status, self.code, self.message = status, code, message


def error_response(request: Request, status: int, code: str | None = None, message: str | None = None):
    request_id = getattr(request.state, "request_id", "")
    body = {
        "code": code or f"HTTP_{status}",
        "message": message or MESSAGES.get(status, "Yêu cầu không thực hiện được"),
        "request_id": request_id,
    }
    return JSONResponse(body, status_code=status, headers={"X-Request-ID": request_id})


def register_error_handling(app: FastAPI) -> None:
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            # xử lý tại đây để phản hồi 500 vẫn đi qua CORS
            logger.exception("request_id=%s", request.state.request_id)
            response = error_response(request, 500, "INTERNAL_ERROR")
        response.headers["X-Request-ID"] = request.state.request_id
        # không ghi query string, header hay nội dung để tránh lộ dữ liệu người dùng
        logger.info(
            "%s %s -> %s %.0fms request_id=%s", request.method, request.url.path,
            response.status_code, (time.perf_counter() - start) * 1000, request.state.request_id,
        )
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        response = error_response(request, exc.status_code)
        response.headers.update(exc.headers or {})
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return error_response(request, 422, "VALIDATION_ERROR")

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        return error_response(request, exc.status, exc.code, exc.message)

    @app.exception_handler(RedisError)
    @app.exception_handler(OperationalError)
    async def service_down(request: Request, exc: Exception):
        logger.error("request_id=%s", request.state.request_id, exc_info=exc)
        return error_response(request, 503, "SERVICE_UNAVAILABLE")
