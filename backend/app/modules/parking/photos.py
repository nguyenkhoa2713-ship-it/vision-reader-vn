"""Ảnh lúc xe vào / ra: lưu thành file theo mã lượt gửi, quá hạn thì xóa."""
import time
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

from app.core.config import settings
from app.core.errors import AppError
from app.modules.files.validation import JPEG, PNG, inspect_file

SIDES = ("in", "out")


def folder() -> Path:
    return Path(settings.upload_dir) / "parking"


def photo_path(session_id: int, side: str) -> Path:
    return folder() / f"{session_id}_{side}.jpg"


def purge() -> None:
    oldest = time.time() - settings.parking_photo_days * 86400
    for path in folder().glob("*.jpg"):
        try:
            if path.stat().st_mtime < oldest:
                path.unlink()
        except FileNotFoundError:  # yêu cầu khác vừa xóa
            pass


def save(session_id: int, side: str, data: bytes) -> None:
    """Thu nhỏ và ghi lại thành JPEG (bỏ luôn thông tin vị trí trong ảnh gốc)."""
    if inspect_file(data) not in (JPEG, PNG):
        raise AppError(415, "UNSUPPORTED_TYPE", "Chỉ nhận ảnh JPG hoặc PNG")
    with Image.open(BytesIO(data)) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    image.thumbnail((1280, 1280))
    folder().mkdir(parents=True, exist_ok=True)
    try:
        with photo_path(session_id, side).open("xb") as target:  # không ghi đè ảnh đã có
            image.save(target, format="JPEG", quality=80)
    except FileExistsError:
        raise AppError(409, "PHOTO_EXISTS", "Lượt này đã có ảnh")


def delete(session_id: int) -> None:
    for side in SIDES:
        photo_path(session_id, side).unlink(missing_ok=True)
