"""认证路由：register / login / email OTP / logout / me / providers。

登录成功由 set_auth_cookie 下发跨子域会话 Cookie。接入方（Telos/Kairos）不调这些
写接口，只需读同名 Cookie 验签；登录统一走网关 /login 页面（见 main.py）。
"""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, Field

from .auth import (
    CurrentUser,
    clear_auth_cookie,
    create_token,
    get_current_user,
    hash_password,
    set_auth_cookie,
    verify_password,
)
from .config import settings
from .db import get_db
from .email_service import send_login_code

router = APIRouter(prefix="/auth")


# ── 回跳地址白名单校验（防开放重定向）──
def safe_redirect(target: str | None) -> str:
    """只允许回跳到白名单主机后缀下的地址；否则退回网关首页。"""
    if not target:
        return settings.public_base_url
    try:
        u = urlparse(target)
    except ValueError:
        return settings.public_base_url
    if not u.scheme or not u.netloc:
        # 相对路径，允许（同站内）
        return target if target.startswith("/") else settings.public_base_url
    host = u.hostname or ""
    for suffix in settings.redirect_suffixes:
        if host == suffix.lstrip(".") or host.endswith(suffix):
            return target
    return settings.public_base_url


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    name: str = Field("", max_length=64)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/register", response_model=UserOut, status_code=201)
def register(req: RegisterRequest, response: Response):
    conn = get_db()
    try:
        if conn.execute("SELECT id FROM users WHERE email = ?", (req.email,)).fetchone():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该邮箱已注册")
        user_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO users (id, email, password_hash, name) VALUES (?, ?, ?, ?)",
            (user_id, req.email, hash_password(req.password), req.name),
        )
        conn.commit()
    finally:
        conn.close()
    set_auth_cookie(response, create_token(user_id, "user"))
    return UserOut(id=user_id, email=req.email, name=req.name, role="user")


@router.post("/login", response_model=UserOut)
def login(req: LoginRequest, response: Response):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, email, name, role, password_hash FROM users WHERE email = ?",
            (req.email,),
        ).fetchone()
    finally:
        conn.close()
    if not row or not verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码错误")
    set_auth_cookie(response, create_token(row["id"], row["role"]))
    return UserOut(id=row["id"], email=row["email"], name=row["name"], role=row["role"])


# ── 邮箱验证码登录（OTP）──
class SendCodeRequest(BaseModel):
    email: EmailStr


class VerifyCodeRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=8)


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


@router.post("/email/send-code")
def send_email_code(req: SendCodeRequest):
    email = req.email.lower()
    now = datetime.now(timezone.utc)
    conn = get_db()
    try:
        row = conn.execute("SELECT sent_at FROM email_codes WHERE email = ?", (email,)).fetchone()
        if row:
            sent_at = _parse_dt(row["sent_at"])
            if sent_at and (now - sent_at).total_seconds() < settings.otp_resend_seconds:
                raise HTTPException(status_code=429, detail="发送太频繁，请稍后再试")
        code = f"{secrets.randbelow(1_000_000):06d}"
        expires = now + timedelta(seconds=settings.otp_ttl_seconds)
        conn.execute(
            """INSERT INTO email_codes (email, code, expires_at, attempts, sent_at)
               VALUES (?, ?, ?, 0, ?)
               ON CONFLICT(email) DO UPDATE SET
                 code=excluded.code, expires_at=excluded.expires_at,
                 attempts=0, sent_at=excluded.sent_at""",
            (email, code, expires.isoformat(), now.isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
    try:
        send_login_code(email, code)
    except Exception:
        raise HTTPException(status_code=502, detail="验证码发送失败，请稍后再试")
    return {"ok": True, "resend_after": settings.otp_resend_seconds}


@router.post("/email/verify", response_model=UserOut)
def verify_email_code(req: VerifyCodeRequest, response: Response):
    email = req.email.lower()
    now = datetime.now(timezone.utc)
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT code, expires_at, attempts FROM email_codes WHERE email = ?", (email,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="请先获取验证码")
        expires = _parse_dt(row["expires_at"])
        if not expires or now > expires:
            conn.execute("DELETE FROM email_codes WHERE email = ?", (email,))
            conn.commit()
            raise HTTPException(status_code=400, detail="验证码已过期，请重新获取")
        if row["attempts"] >= settings.otp_max_attempts:
            conn.execute("DELETE FROM email_codes WHERE email = ?", (email,))
            conn.commit()
            raise HTTPException(status_code=429, detail="尝试次数过多，请重新获取验证码")
        if req.code.strip() != row["code"]:
            conn.execute("UPDATE email_codes SET attempts = attempts + 1 WHERE email = ?", (email,))
            conn.commit()
            raise HTTPException(status_code=400, detail="验证码不正确")

        conn.execute("DELETE FROM email_codes WHERE email = ?", (email,))
        existing = conn.execute(
            "SELECT id, name, role FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing:
            user_id, name, role = existing["id"], existing["name"], existing["role"]
        else:
            user_id, name, role = str(uuid.uuid4()), "", "user"
            conn.execute(
                "INSERT INTO users (id, email, password_hash, name) VALUES (?, ?, ?, ?)",
                (user_id, email, hash_password(secrets.token_urlsafe(24)), name),
            )
        conn.commit()
    finally:
        conn.close()
    set_auth_cookie(response, create_token(user_id, role))
    return UserOut(id=user_id, email=email, name=name, role=role)


@router.get("/providers")
def providers():
    return {"google": bool(settings.google_client_id and settings.google_client_secret)}


@router.post("/logout")
def logout(response: Response):
    clear_auth_cookie(response)
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser = Depends(get_current_user)):
    return UserOut(id=user.id, email=user.email, name=user.name, role=user.role)
