"""密码哈希、JWT 签发/验签、Cookie 读写、FastAPI 依赖。

签发的 JWT 与 Cookie 是跨应用契约：claims {sub, role, exp}，Cookie 挂父域，
各接入方（Telos/Kairos…）用同一 secret + 算法验签即可复用登录态。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
from fastapi import Cookie, Depends, HTTPException, Response, status
from jose import JWTError, jwt

from .config import settings
from .db import get_db

Role = Literal["user", "pro", "max", "admin"]

COOKIE_NAME = settings.cookie_name
COOKIE_MAX_AGE = settings.jwt_expire_days * 86400


# ── 密码（bcrypt，仅取前 72 字节）──
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8")[:72], hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ── JWT ──
def create_token(user_id: str, role: Role) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.jwt_expire_days)
    return jwt.encode(
        {"sub": user_id, "role": role, "exp": expire},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def _cookie_kwargs() -> dict:
    kw = dict(
        key=COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    if settings.cookie_domain:
        kw["domain"] = settings.cookie_domain
    return kw


def set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(value=token, max_age=COOKIE_MAX_AGE, **_cookie_kwargs())


def clear_auth_cookie(response: Response) -> None:
    kw = _cookie_kwargs()
    kw.pop("httponly", None)  # delete_cookie 不需要
    response.delete_cookie(
        key=kw["key"],
        path=kw["path"],
        domain=kw.get("domain"),
        secure=kw["secure"],
        samesite=kw["samesite"],
    )


def _decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid or expired token")


class CurrentUser:
    def __init__(self, id: str, email: str, name: str, role: Role):
        self.id = id
        self.email = email
        self.name = name
        self.role = role


def _user_from_payload(payload: dict) -> CurrentUser:
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, email, name, role FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return CurrentUser(id=row["id"], email=row["email"], name=row["name"], role=row["role"])


def get_current_user(token: str | None = Cookie(default=None, alias=COOKIE_NAME)) -> CurrentUser:
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return _user_from_payload(_decode_token(token))
