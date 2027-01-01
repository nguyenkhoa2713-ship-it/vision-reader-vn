"""Tạo, xem, thu hồi khóa API. Phải đăng nhập bằng mật khẩu, khóa API không tự quản lý được."""
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, Path, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import ApiKey, User
from app.modules.auth.deps import get_current_user, hash_key

router = APIRouter(prefix="/api-keys", tags=["api-keys"])
MAX_KEYS = 5


class KeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)


class KeyOut(BaseModel):
    id: int
    name: str
    prefix: str
    created_at: datetime


class NewKeyOut(KeyOut):
    key: str


@router.post("", response_model=NewKeyOut, status_code=201)
def create(data: KeyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if db.scalar(select(func.count()).select_from(ApiKey).where(ApiKey.user_id == user.id)) >= MAX_KEYS:
        raise AppError(409, "TOO_MANY_KEYS", f"Mỗi tài khoản tối đa {MAX_KEYS} khóa, hãy thu hồi bớt")
    key = "vr_" + secrets.token_urlsafe(32)
    row = ApiKey(user_id=user.id, name=data.name, prefix=key[:10], key_hash=hash_key(key))
    db.add(row)
    db.commit()
    db.refresh(row)
    return NewKeyOut(id=row.id, name=row.name, prefix=row.prefix, created_at=row.created_at, key=key)


@router.get("", response_model=list[KeyOut])
def index(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.id)).all()


@router.delete("/{key_id}", status_code=204)
def revoke(key_id: int = Path(ge=1, le=2_147_483_647),
           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(ApiKey, key_id)
    if row is None or row.user_id != user.id:
        raise AppError(404, "NOT_FOUND")
    db.delete(row)
    db.commit()
    return Response(status_code=204)
