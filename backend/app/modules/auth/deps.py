"""Dùng ở mọi API cần đăng nhập: get_current_user, require_admin."""
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis import Redis
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.models import User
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
