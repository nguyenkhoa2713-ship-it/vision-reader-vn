from dataclasses import dataclass


@dataclass
class Detection:
    content: str
    confidence: float | None = None
    page: int = 1
    bbox: list | None = None  # [x, y, rộng, cao]
    time_seconds: float | None = None


class ModelError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
