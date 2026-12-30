from io import BytesIO

from fastapi import APIRouter, Depends, Request, UploadFile
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from typing import Literal
from redis import Redis

from app.core.config import settings
from app.core.errors import AppError
from app.core.db import get_db
from app.core.models import Job, Result, User
from app.modules.auth.deps import get_current_user
from app.modules.jobs.corrections import latest_corrections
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


class ExtractIn(BaseModel):
    job_id: int = Field(ge=1, le=2_147_483_647)
    doc_type: Literal["invoice", "receipt", "vehicle_registration", "cccd"]


@router.post("/extract")
def extract_structured(
    data: ExtractIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Trich truong hoa don/phieu thu/dang ky xe/CCCD tu mot job OCR da hoan tat."""
    job = db.get(Job, data.job_id)
    if job is None or (job.user_id != user.id and user.role != "admin"):
        raise AppError(404, "JOB_NOT_FOUND", "Không tìm thấy công việc")
    if job.status != "done" or job.type not in ("ocr", "ocr_en", "hand"):
        raise AppError(409, "JOB_NOT_READY", "Chỉ trích xuất được công việc OCR đã hoàn tất")
    rows = db.scalars(select(Result).where(Result.job_id == job.id).order_by(Result.page, Result.id)).all()
    if not rows:
        raise AppError(409, "NO_OCR_TEXT", "Công việc không có nội dung OCR để trích xuất")
    corrections = latest_corrections(db, job.id)
    text = "\n".join(corrections.get(row.id, row.content) for row in rows)
    from app.modules.ocr.extractor import extract_document
    result = extract_document(text, data.doc_type)
    # Luu tren ban ghi dau tien de giu lien ket voi job va khong tao bang phu.
    rows[0].structured_json = result
    db.commit()
    return {"job_id": job.id, "result_id": rows[0].id, **result}
