"""Đăng ký địa chỉ webhook. Chỉ người đăng nhập bằng mật khẩu mới đổi được."""
import secrets

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import User, Webhook
from app.modules.auth.deps import get_current_user
from app.modules.jobs.webhook import public_address

router = APIRouter(prefix="/webhook", tags=["webhook"])


class HookIn(BaseModel):
    url: str = Field(min_length=1, max_length=500)


class HookOut(BaseModel):
    url: str | None


class NewHookOut(BaseModel):
    url: str
    secret: str


@router.get("", response_model=HookOut)
def show(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    hook = db.get(Webhook, user.id)
    return HookOut(url=hook.url if hook else None)


@router.put("", response_model=NewHookOut)
def save(data: HookIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    url = data.url.strip()
    try:
        public_address(url)
    except ValueError as exc:
        raise AppError(400, "BAD_WEBHOOK_URL", str(exc))
    secret = secrets.token_hex(32)
    db.merge(Webhook(user_id=user.id, url=url, secret=secret))
    db.commit()
    return NewHookOut(url=url, secret=secret)


@router.delete("", status_code=204)
def remove(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if hook := db.get(Webhook, user.id):
        db.delete(hook)
        db.commit()
    return Response(status_code=204)
