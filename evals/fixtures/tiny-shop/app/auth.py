"""Password hashing and signed bearer tokens."""

import hashlib
import hmac
import os
import time

from fastapi import Header, HTTPException

TOKEN_TTL_SECONDS = 3600
_ITERATIONS = 200_000


def _secret() -> bytes:
    return os.environ["TINY_SHOP_SECRET"].encode()


def hash_password(password: str, salt: bytes) -> bytes:
    """PBKDF2-HMAC-SHA256 over the password with a per-user salt."""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)


def verify_password(password: str, salt: bytes, expected: bytes) -> bool:
    return hmac.compare_digest(hash_password(password, salt), expected)


def issue_token(user_id: int) -> str:
    expires = int(time.time()) + TOKEN_TTL_SECONDS
    payload = f"{user_id}.{expires}"
    signature = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"


def verify_token(token: str) -> int:
    """Return the user id when the signature matches and the token has not expired."""
    try:
        user_id, expires, signature = token.split(".")
    except ValueError:
        raise HTTPException(status_code=401, detail="malformed token") from None
    expected = hmac.new(_secret(), f"{user_id}.{expires}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="bad signature")
    if int(expires) < time.time():
        raise HTTPException(status_code=401, detail="token expired")
    return int(user_id)


def require_user(authorization: str = Header()) -> int:
    """FastAPI dependency that every order route declares, so no order is served without a valid token."""
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="missing bearer token")
    return verify_token(token)
