import time
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field
from redis import Redis
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import Session as LoginSession
from app.core.models import ApiKey, User, Webhook
from app.core.redis import get_redis
from app.modules.auth.deps import get_current_user, get_token
from app.modules.auth.security import (DUMMY_HASH, create_token, hash_refresh, hasher,
                                       new_refresh_token)

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILS = 5  # cho mỗi cặp email + IP
MAX_IP_ATTEMPTS = 20  # cho mỗi IP, chống dò nhiều email
LOCK_SECONDS = 300
# Trình duyệt có thể tải lại trang trước khi kịp lưu refresh token mới, nên token vừa
# đổi còn dùng được thêm vài giây. Đổi lại, token bị lộ cũng dùng lại được trong lúc đó.
REFRESH_GRACE_SECONDS = 10


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class PasswordChange(BaseModel):
    old_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    email: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


def check_attempts(redis: Redis, key: str, limit: int = MAX_FAILS) -> None:
    """Đếm trước khi kiểm tra mật khẩu, để gửi dồn dập cũng không lọt."""
    redis.set(key, 0, ex=LOCK_SECONDS, nx=True)
    if redis.incr(key) > limit:
        raise AppError(429, "TOO_MANY_ATTEMPTS")


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: Credentials, request: Request,
             db: Session = Depends(get_db), redis: Redis = Depends(get_redis)):
    # chặn script tạo tài khoản hàng loạt; sau proxy thì mọi người chung một IP
    ip = request.client.host if request.client else "unknown"
    check_attempts(redis, f"register_ip:{ip}", MAX_IP_ATTEMPTS)
    user = User(email=data.email.lower(), password_hash=hasher.hash(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise AppError(409, "EMAIL_EXISTS", "Email đã tồn tại")
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenOut)
def login(data: Credentials, request: Request,
          db: Session = Depends(get_db), redis: Redis = Depends(get_redis)):
    email = data.email.lower()
    # Đếm theo email + IP: người lạ nhập sai không khóa được chủ tài khoản.
    # Không tự đọc X-Forwarded-For vì client giả được; sau proxy thì xem README.
    ip = request.client.host if request.client else "unknown"
    ip_key, key = f"login_ip:{ip}", f"login_fail:{email}:{ip}"
    check_attempts(redis, ip_key, MAX_IP_ATTEMPTS)
    check_attempts(redis, key)
    user = db.scalar(select(User).where(User.email == email))
    valid = hasher.verify(data.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid:
        raise AppError(401, "WRONG_CREDENTIALS", "Sai email hoặc mật khẩu")
    redis.delete(key)
    redis.decr(ip_key)  # lần đúng không tính vào giới hạn của IP
    if user.status != "active":
        raise AppError(403, "ACCOUNT_LOCKED", "Tài khoản đã bị khóa")
    now = datetime.now(timezone.utc)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id, LoginSession.expires_at < now))
    refresh_token = new_refresh_token()
    session = LoginSession(
        id=uuid.uuid4().hex,
        user_id=user.id,
        token_hash=hash_refresh(refresh_token),
        user_agent=request.headers.get("user-agent", "")[:255],
        expires_at=now + timedelta(days=settings.session_days),
    )
    db.add(session)
    db.commit()
    return TokenOut(
        access_token=create_token(user.id, user.password_hash, session.id),
        refresh_token=refresh_token,
    )


@router.post("/refresh", response_model=TokenOut)
def refresh(data: RefreshIn, db: Session = Depends(get_db), redis: Redis = Depends(get_redis)):
    """Đổi refresh token lấy cặp token mới. Token cũ hết hiệu lực sau REFRESH_GRACE_SECONDS."""
    invalid = AppError(401, "INVALID_REFRESH_TOKEN", "Phiên đã hết hạn, vui lòng đăng nhập lại")
    old_hash = hash_refresh(data.refresh_token)
    alive = LoginSession.expires_at > datetime.now(timezone.utc)
    grace_key = f"refresh_grace:{old_hash}"
    session = db.scalar(select(LoginSession).where(LoginSession.token_hash == old_hash, alive))
    rotated_before = session is None
    if rotated_before and (session_id := redis.get(grace_key)):
        session = db.scalar(select(LoginSession).where(LoginSession.id == session_id, alive))
    if session is None:
        raise invalid
    user = db.get(User, session.user_id)
    if user.status != "active":
        raise AppError(403, "ACCOUNT_LOCKED", "Tài khoản đã bị khóa")
    refresh_token = new_refresh_token()
    changed = db.execute(
        update(LoginSession)
        .where(LoginSession.id == session.id, LoginSession.token_hash == session.token_hash)
        .values(token_hash=hash_refresh(refresh_token))
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:  # hai yêu cầu cùng dùng một token
        raise invalid
    if not rotated_before:  # không gia hạn khi dùng lại, để token cũ chắc chắn hết hạn
        redis.set(grace_key, session.id, ex=REFRESH_GRACE_SECONDS)
    db.commit()
    return TokenOut(
        access_token=create_token(user.id, user.password_hash, session.id),
        refresh_token=refresh_token,
    )


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/change-password", status_code=204)
def change_password(
    data: PasswordChange,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    key = f"password_fail:{user.id}"
    check_attempts(redis, key)
    if not hasher.verify(data.old_password, user.password_hash):
        raise AppError(400, "WRONG_PASSWORD", "Mật khẩu cũ không đúng")
    user.password_hash = hasher.hash(data.new_password)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))  # đăng xuất mọi nơi
    db.execute(delete(ApiKey).where(ApiKey.user_id == user.id))  # khóa API cũ cũng mất hiệu lực
    db.execute(delete(Webhook).where(Webhook.user_id == user.id))
    db.commit()
    redis.delete(key)
    return Response(status_code=204)


@router.post("/logout", status_code=204, dependencies=[Depends(get_current_user)])
def logout(token: dict = Depends(get_token), redis: Redis = Depends(get_redis),
           db: Session = Depends(get_db)):
    ttl = max(int(token["exp"] - time.time()), 1)
    redis.set(f"logout:{token['jti']}", 1, ex=ttl)
    db.execute(delete(LoginSession).where(LoginSession.id == token.get("sid")))
    db.commit()
    return Response(status_code=204)
