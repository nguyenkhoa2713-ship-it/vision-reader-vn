"""API nhan dang va kiem tra bien so Viet Nam."""
import base64
from io import BytesIO
from pathlib import Path as FilePath
from tempfile import TemporaryDirectory

from fastapi import APIRouter, Depends, Request, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from redis import Redis

from app.core.config import settings
from app.core.errors import AppError
from app.core.redis import get_redis
from app.modules.auth.deps import get_current_user
from app.modules.files.validation import inspect_file
from app.modules.jobs.service import ERROR_MESSAGES
from app.modules.jobs.types import ModelError
from app.modules.plate.rules import normalize

router = APIRouter(prefix="/plate", tags=["plate"])
MAX_PER_MINUTE = 20


class PlateValidateIn(BaseModel):
    plate: str = Field(min_length=3, max_length=30)


@router.post("/validate")
def validate_plate(data: PlateValidateIn, _user=Depends(get_current_user)):
    normalized = normalize(data.plate)
    return {
        "input": data.plate,
        "normalized": normalized,
        "valid_format": normalized is not None,
        "province_code": normalized[:2] if normalized else None,
        "message": "Biển số có định dạng phù hợp" if normalized else "Không nhận diện được định dạng biển số Việt Nam",
    }


@router.post("/recognize")
def recognize_plate(
    request: Request,
    file: UploadFile,
    include_crop: bool = False,
    _user=Depends(get_current_user),
    redis: Redis = Depends(get_redis),
):
    """Nhan JPG/PNG va tra bien so, bbox, confidence; khong luu file tai len."""
    user_id = getattr(_user, "id", "unknown")
    key = f"plate-recognize:{user_id}:{request.client.host if request.client else 'unknown'}"
    redis.set(key, 0, ex=60, nx=True)
    if redis.incr(key) > MAX_PER_MINUTE:
        raise AppError(429, "TOO_MANY_REQUESTS", "Bạn thử quá nhiều lần, vui lòng đợi một phút")
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if not data:
        raise AppError(400, "EMPTY_FILE", "File rỗng")
    if len(data) > limit:
        raise AppError(413, "FILE_TOO_LARGE")
    kind = inspect_file(data)
    if kind.mime not in ("image/jpeg", "image/png"):
        raise AppError(415, "UNSUPPORTED_TYPE", "Nhận dạng biển số chỉ nhận ảnh JPG hoặc PNG")

    from app.modules.plate import engine

    try:
        with TemporaryDirectory() as folder:
            path = FilePath(folder) / f"image.{kind.extension}"
            path.write_bytes(data)
            model_name, detections = engine.run(path)
        crops = []
        if include_crop:
            with Image.open(BytesIO(data)) as original:
                upright = ImageOps.exif_transpose(original).convert("RGB")
                for item in detections:
                    if not item.bbox:
                        crops.append(None)
                        continue
                    x, y, w, h = item.bbox
                    crop = upright.crop((max(0, x), max(0, y), min(upright.width, x + w), min(upright.height, y + h)))
                    buffer = BytesIO()
                    crop.save(buffer, format="JPEG", quality=85)
                    crops.append("data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"))
        else:
            crops = [None] * len(detections)
    except ModelError as exc:
        status = 503 if exc.code == "MODEL_NOT_AVAILABLE" else 400
        raise AppError(status, exc.code, ERROR_MESSAGES.get(exc.code, "Không thể chạy mô hình nhận dạng"))
    except AppError:
        raise
    except Exception:
        raise AppError(503, "PLATE_MODEL_FAILED", "Mô hình nhận dạng biển số hiện không khả dụng")

    return {
        "model": model_name,
        "count": len(detections),
        "items": [
            {
                "plate": item.content,
                "raw_text": item.raw or item.content,
                "valid_format": normalize(item.content) is not None,
                "confidence": item.confidence,
                "bbox": item.bbox,
                "time_seconds": item.time_seconds,
                "crop_base64": crop,
            }
            for item, crop in zip(detections, crops)
        ],
    }
