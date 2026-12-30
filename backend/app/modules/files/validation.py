"""Xác định loại file từ nội dung thật, không tin đuôi file hay Content-Type."""
from dataclasses import dataclass
from io import BytesIO
from tempfile import TemporaryDirectory
from pathlib import Path

import cv2
from PIL import Image
from pypdf import PdfReader
from pypdf.errors import DependencyError

from app.core.config import settings
from app.core.errors import AppError


@dataclass
class FileKind:
    mime: str
    extension: str


JPEG = FileKind("image/jpeg", "jpg")
PNG = FileKind("image/png", "png")
PDF = FileKind("application/pdf", "pdf")
MP4 = FileKind("video/mp4", "mp4")


def corrupt() -> AppError:
    return AppError(400, "CORRUPT_FILE", "File bị hỏng, không đọc được")


def encrypted() -> AppError:
    return AppError(400, "PDF_ENCRYPTED", "PDF có mật khẩu hoặc bị mã hóa, vui lòng gỡ rồi tải lại")


def check_image(data: bytes, image_format: str) -> None:
    too_big = AppError(400, "IMAGE_TOO_LARGE", "Ảnh có kích thước quá lớn")
    try:
        with Image.open(BytesIO(data), formats=[image_format]) as image:
            # Kích thước đọc từ phần đầu file, kiểm tra trước khi giải nén cả ảnh
            if image.width * image.height > settings.max_image_pixels:
                raise too_big
            image.load()
    except AppError:
        raise
    except Image.DecompressionBombError:
        raise too_big
    except Exception:
        raise corrupt()


def check_pdf(data: bytes) -> None:
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise encrypted()
        pages = len(reader.pages)
    except AppError:
        raise
    except DependencyError:  # PDF mã hóa AES
        raise encrypted()
    except Exception:
        raise corrupt()
    if pages == 0:
        raise corrupt()
    if pages > settings.max_pdf_pages:
        raise AppError(400, "TOO_MANY_PAGES", f"PDF tối đa {settings.max_pdf_pages} trang")


def inspect_file(data: bytes) -> FileKind:
    if data.startswith(b"\xff\xd8\xff"):
        check_image(data, "JPEG")
        return JPEG
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        check_image(data, "PNG")
        return PNG
    if data.startswith(b"%PDF-"):
        check_pdf(data)
        return PDF
    raise AppError(415, "UNSUPPORTED_TYPE", "Chỉ nhận file JPG, PNG hoặc PDF")


def inspect_video(data: bytes) -> None:
    if data[4:8] != b"ftyp":
        raise AppError(415, "UNSUPPORTED_TYPE", "Chỉ nhận video MP4 hoặc MOV")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "video.mp4"
        path.write_bytes(data)
        video = cv2.VideoCapture(str(path))
        fps, frames = video.get(cv2.CAP_PROP_FPS), video.get(cv2.CAP_PROP_FRAME_COUNT)
        readable = video.read()[0]
        video.release()
    if not readable or fps <= 0 or frames <= 0:
        raise corrupt()
    if frames / fps > settings.max_video_seconds + 0.5:
        raise AppError(400, "VIDEO_TOO_LONG", f"Video tối đa {settings.max_video_seconds} giây")
