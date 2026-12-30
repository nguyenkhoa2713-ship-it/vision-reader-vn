from io import BytesIO

from fastapi import APIRouter, Depends, Request, UploadFile
from PIL import Image
from pydantic import BaseModel
from redis import Redis

from app.core.config import settings
from app.core.errors import AppError
from app.core.redis import get_redis
from app.modules.files.validation import PDF, inspect_file
from app.modules.jobs.images import prepare
from app.modules.jobs.schemas import DIGIT_LOW_CONFIDENCE
from app.modules.jobs.service import ERROR_MESSAGES
from app.modules.jobs.types import ModelError

router = APIRouter(prefix="/ocr", tags=["ocr"])
MAX_PER_MINUTE = 30


class DigitOut(BaseModel):
    digit: int
    probabilities: list[float]
    low_confidence: bool


@router.post("/digit", response_model=DigitOut)
def try_digit(request: Request, file: UploadFile, redis: Redis = Depends(get_redis)):
    """Khách cũng dùng được: không lưu file, không lưu kết quả, giới hạn theo IP."""
    key = f"digit:{request.client.host if request.client else 'unknown'}"
    redis.set(key, 0, ex=60, nx=True)
    if redis.incr(key) > MAX_PER_MINUTE:
        raise AppError(429, "TOO_MANY_REQUESTS", "Bạn thử quá nhiều lần, đợi một phút")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise AppError(413, "FILE_TOO_LARGE")
    if inspect_file(data) == PDF:
        raise AppError(415, "UNSUPPORTED_TYPE", "Chức năng này chỉ nhận ảnh JPG hoặc PNG")

    from app.modules.ocr import digit  # nạp muộn, chỉ khi cần

    try:
        with Image.open(BytesIO(data)) as image:
            _, probabilities = digit.predict(prepare(image))
    except ModelError as exc:
        status = 503 if exc.code == "MODEL_NOT_AVAILABLE" else 400
        raise AppError(status, exc.code, ERROR_MESSAGES[exc.code])
    best = max(range(10), key=probabilities.__getitem__)
    return DigitOut(digit=best, probabilities=probabilities, low_confidence=probabilities[best] < DIGIT_LOW_CONFIDENCE)
