"""Dùng ở mọi API cần đăng nhập: get_current_user, require_admin."""
import hashlib

import jwt
from fastapi import Depends
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import ApiKey, User
from app.core.redis import get_redis
from app.modules.auth.security import decode_token, fingerprint

bearer = HTTPBearer(auto_error=False)
INVALID = AppError(401, "INVALID_TOKEN", "Phiên đăng nhập không hợp lệ hoặc đã hết hạn")


def get_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    redis: Redis = Depends(get_redis),
) -> dict:
    if credentials is None:
        raise AppError(401, "NOT_LOGGED_IN")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.InvalidTokenError:
        raise INVALID
    if redis.exists(f"logout:{payload['jti']}"):
        raise INVALID
    return payload


def get_current_user(token: dict = Depends(get_token), db: Session = Depends(get_db)) -> User:
    user = db.get(User, int(token["sub"]))
    if user is None or token["pv"] != fingerprint(user.password_hash):
        raise INVALID
    if user.status != "active":
        raise AppError(403, "ACCOUNT_LOCKED", "Tài khoản đã bị khóa")
    return user


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()  # khóa ngẫu nhiên 256 bit nên không cần băm chậm


def get_api_user(
    key: str | None = Depends(api_key_header),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    redis: Redis = Depends(get_redis),
    db: Session = Depends(get_db),
) -> User:
    """Chỉ dùng cho API gửi file và lấy kết quả: nhận khóa API hoặc phiên đăng nhập."""
    if key is None:
        return get_current_user(get_token(credentials, redis), db)
    user = db.scalar(select(User).join(ApiKey, ApiKey.user_id == User.id).where(ApiKey.key_hash == hash_key(key)))
    if user is None:
        raise AppError(401, "INVALID_API_KEY", "Khóa API không đúng hoặc đã bị thu hồi")
    if user.status != "active":
        raise AppError(403, "ACCOUNT_LOCKED", "Tài khoản đã bị khóa")
    db.expunge(user)
    user.role = "user"  # khóa API không bao giờ có quyền quản trị
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise AppError(403, "ADMIN_ONLY")
    return user


def get_owned(db: Session, model, obj_id: int, user: User):
    """Lấy file hoặc job của chính người dùng. Của người khác cũng trả 404."""
    obj = db.get(model, obj_id)
    if obj is None or obj.user_id != user.id:
        raise AppError(404, "NOT_FOUND")
    return obj
