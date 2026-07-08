"""xsticq 统一登录网关 —— FastAPI 入口。

- GET  /login?redirect=...   登录页（密码/验证码/注册），成功回跳
- /api/auth/*                认证 JSON 接口（见 routes.py）
- GET  /api/health           健康检查
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse

from .auth import clear_auth_cookie
from .config import settings
from .db import init_db
from .login_page import render_login_page
from .oauth import router as google_router
from .routes import router as auth_router, safe_redirect


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="xsticq ID Gateway", version="1.0.0", lifespan=lifespan)

# 跨源调用网关 API 时才需要；用 credentials 就不能用通配 *。
if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(auth_router, prefix="/api")
app.include_router(google_router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "id-gateway"}


@app.get("/login", response_class=HTMLResponse)
def login_page(redirect: str = Query(default="")):
    target = safe_redirect(redirect)
    return HTMLResponse(render_login_page(target, bool(settings.google_client_id and settings.google_client_secret)))


@app.get("/logout")
def logout_page(redirect: str = Query(default="")):
    """跨子域登出：清掉父域 Cookie 再回跳。供各接入方的“退出”入口使用。"""
    target = safe_redirect(redirect)
    resp = RedirectResponse(url=target, status_code=302)
    clear_auth_cookie(resp)
    return resp


@app.get("/")
def root():
    return RedirectResponse(url="/login")
