import time

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field
from redis import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import User
from app.core.redis import get_redis
from app.modules.auth.deps import get_current_user, get_token
from app.modules.auth.security import DUMMY_HASH, create_token, hasher

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILS = 5  # cho mỗi cặp email + IP
MAX_IP_ATTEMPTS = 20  # cho mỗi IP, chống dò nhiều email
LOCK_SECONDS = 300


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class PasswordChange(BaseModel):
    old_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


def check_attempts(redis: Redis, key: str, limit: int = MAX_FAILS) -> None:
    """Đếm trước khi kiểm tra mật khẩu, để gửi dồn dập cũng không lọt."""
    redis.set(key, 0, ex=LOCK_SECONDS, nx=True)
    if redis.incr(key) > limit:
        raise AppError(429, "TOO_MANY_ATTEMPTS")


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: Credentials, db: Session = Depends(get_db)):
    user = User(email=data.email.lower(), password_hash=hasher.hash(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise AppError(409, "EMAIL_EXISTS", "Email đã tồn tại")
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenOut)
def login(data: Credentials, request: Request, db: Session = Depends(get_db), redis: Redis = Depends(get_redis)):
    email = data.email.lower()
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
    return TokenOut(access_token=create_token(user.id, user.password_hash))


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
    db.commit()
    redis.delete(key)
    return Response(status_code=204)


@router.post("/logout", status_code=204, dependencies=[Depends(get_current_user)])
def logout(token: dict = Depends(get_token), redis: Redis = Depends(get_redis)):
    ttl = max(int(token["exp"] - time.time()), 1)
    redis.set(f"logout:{token['jti']}", 1, ex=ttl)
    return Response(status_code=204)
