from dataclasses import dataclass


@dataclass
class Detection:
    content: str
    confidence: float | None = None
    page: int = 1
    bbox: list | None = None  # [x, y, rộng, cao]
    time_seconds: float | None = None
    raw: str | None = None  # chữ máy đọc được trước khi lọc và sửa theo định dạng (biển số)


class ModelError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
