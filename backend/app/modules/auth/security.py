"""Băm mật khẩu và tạo, đọc token JWT."""
import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

hasher = PasswordHash.recommended()
DUMMY_HASH = hasher.hash("mat-khau-gia")  # để email không tồn tại cũng tốn thời gian như nhau


def fingerprint(password_hash: str) -> str:
    """Đổi mật khẩu thì dấu này đổi, mọi token cũ hết hiệu lực."""
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def create_token(user_id: int, password_hash: str) -> str:
    payload = {
        "sub": str(user_id),
        "pv": fingerprint(password_hash),
        "jti": uuid.uuid4().hex,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(
        token, settings.jwt_secret, algorithms=["HS256"],
        options={"require": ["sub", "pv", "jti", "exp"]},
    )
