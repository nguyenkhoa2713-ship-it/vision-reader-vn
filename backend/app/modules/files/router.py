import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, UploadFile
from fastapi import Path as PathParam
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import File, User
from app.modules.auth.deps import get_api_user, get_current_user
from app.modules.files.validation import MP4, FileKind, inspect_file, inspect_video

router = APIRouter(prefix="/files", tags=["files"])


class FileOut(BaseModel):
    id: int
    original_name: str
    type: str
    size: int
    created_at: datetime


def clean_name(name: str | None) -> str:
    """Tên gốc chỉ để hiển thị, không bao giờ dùng làm đường dẫn lưu."""
    name = (name or "").replace("\\", "/").split("/")[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[:255] or "khong-ten"


@router.post("", response_model=FileOut, status_code=201)
def upload_file(
    file: UploadFile,
    user: User = Depends(get_api_user),
    db: Session = Depends(get_db),
):
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise AppError(413, "FILE_TOO_LARGE", f"File tối đa {settings.max_upload_mb} MB")
    if not data:
        raise AppError(400, "EMPTY_FILE", "File rỗng")
    return save(db, user, file.filename, data, inspect_file(data))


@router.post("/video", response_model=FileOut, status_code=201)
def upload_video(file: UploadFile, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    max_bytes = settings.max_video_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise AppError(413, "FILE_TOO_LARGE", f"Video tối đa {settings.max_video_mb} MB")
    inspect_video(data)
    return save(db, user, file.filename, data, MP4)


def save(db: Session, user: User, filename: str | None, data: bytes, kind: FileKind) -> File:
    folder = Path(settings.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{kind.extension}"
    record = File(
        user_id=user.id,
        path=stored_name,  # tương đối so với UPLOAD_DIR
        original_name=clean_name(filename),
        type=kind.mime,
        size=len(data),
    )
    try:
        (folder / stored_name).write_bytes(data)
        db.add(record)
        db.commit()
    except Exception:
        (folder / stored_name).unlink(missing_ok=True)  # không để lại file mồ côi
        raise
    db.refresh(record)
    return record


@router.get("/{file_id}/content", response_class=FileResponse)
def file_content(
    file_id: int = PathParam(ge=1, le=2_147_483_647),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.scalar(select(File).where(File.id == file_id, File.user_id == user.id))
    not_found = AppError(404, "FILE_NOT_FOUND", "Không tìm thấy file")
    if record is None:
        raise not_found
    return send_file(record)


def send_file(record: File) -> FileResponse:
    path = Path(settings.upload_dir) / record.path
    if not path.is_file():
        raise AppError(404, "FILE_NOT_FOUND", "Không tìm thấy file")
    return FileResponse(
        path,
        media_type=record.type,
        filename=record.original_name,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )
