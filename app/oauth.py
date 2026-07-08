"""Google 登录（OAuth 2.0 授权码流程）。

/api/auth/google/login?redirect=<回跳> → Google 授权页 → /api/auth/google/callback：
用 code 换 token、读已验证邮箱 → 复用用户表（有则登录、无则建号）→ 下发同一套 JWT
Cookie → 回跳到 redirect（走白名单校验）。

依赖仅标准库 urllib + jose(签 state)。CSRF 由 state 内 nonce 与短时 cookie 比对保证。
"""
from __future__ import annotations

import json
import secrets
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from jose import JWTError, jwt

from .auth import create_token, hash_password, set_auth_cookie
from .config import settings
from .db import get_db
from .routes import safe_redirect

router = APIRouter(prefix="/auth/google")

_GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
_GOOGLE_USERINFO = "https://openidconnect.googleapis.com/v1/userinfo"
_STATE_COOKIE = "xsticq_oauth_state"
_STATE_TTL = 600


def _base_url(request: Request) -> str:
    if settings.public_base_url:
        return settings.public_base_url.rstrip("/")
    return str(request.base_url).rstrip("/")


def _redirect_uri(request: Request) -> str:
    # 必须与 Google 后台登记的「授权重定向 URI」完全一致。
    return f"{_base_url(request)}/api/auth/google/callback"


@router.get("/login")
def google_login(request: Request, redirect: str = ""):
    if not (settings.google_client_id and settings.google_client_secret):
        raise HTTPException(status_code=503, detail="Google 登录未配置")
    nonce = secrets.token_urlsafe(16)
    state = jwt.encode(
        {
            "nonce": nonce,
            "redirect": redirect or "",
            "exp": datetime.now(timezone.utc) + timedelta(seconds=_STATE_TTL),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": _redirect_uri(request),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    resp = RedirectResponse(f"{_GOOGLE_AUTH}?{urllib.parse.urlencode(params)}")
    resp.set_cookie(
        key=_STATE_COOKIE, value=nonce, max_age=_STATE_TTL,
        httponly=True, secure=settings.cookie_secure, samesite="lax",
    )
    return resp


def _post_form(url: str, data: dict) -> dict:
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def _get_json(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


@router.get("/callback")
def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error or not code or not state:
        return RedirectResponse(f"{_base_url(request)}/login?error=cancelled")
    try:
        claims = jwt.decode(state, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        raise HTTPException(status_code=400, detail="登录状态失效，请重试")
    nonce_cookie = request.cookies.get(_STATE_COOKIE)
    if not nonce_cookie or nonce_cookie != claims.get("nonce"):
        raise HTTPException(status_code=400, detail="登录状态校验失败，请重试")
    dest = safe_redirect(claims.get("redirect") or "")

    try:
        tok = _post_form(_GOOGLE_TOKEN, {
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": _redirect_uri(request),
            "grant_type": "authorization_code",
        })
        info = _get_json(_GOOGLE_USERINFO, tok["access_token"])
    except Exception:
        raise HTTPException(status_code=502, detail="Google 登录失败，请重试")

    email = (info.get("email") or "").lower()
    if not email or not info.get("email_verified", False):
        raise HTTPException(status_code=400, detail="Google 账号邮箱未验证")
    name = info.get("name") or ""

    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id, name, role FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing:
            user_id, role = existing["id"], existing["role"]
        else:
            user_id, role = str(uuid.uuid4()), "user"
            conn.execute(
                "INSERT INTO users (id, email, password_hash, name) VALUES (?, ?, ?, ?)",
                (user_id, email, hash_password(secrets.token_urlsafe(24)), name),
            )
            conn.commit()
    finally:
        conn.close()

    resp = RedirectResponse(dest)
    set_auth_cookie(resp, create_token(user_id, role))
    resp.delete_cookie(_STATE_COOKIE, httponly=True,
                       secure=settings.cookie_secure, samesite="lax")
    return resp
