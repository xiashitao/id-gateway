"""网关配置 —— 从 .env 读取。跨应用契约的单一来源。"""
from pathlib import Path

from pydantic_settings import BaseSettings

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent


class Settings(BaseSettings):
    # ── JWT（跨应用契约：各接入方必须用同一 secret + 算法验签）──
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_days: int = 30

    # ── 会话 Cookie ──
    # cookie_domain 挂父域，各子域应用共享。生产 .xsticq.com；本地 lvh.me 联调用 .lvh.me。
    cookie_name: str = "xsticq_session"
    cookie_domain: str = ""          # 空 = host-only；生产填 .xsticq.com
    cookie_secure: bool = True       # 本地 http 联调设 false

    # ── 用户库 ──
    # 生产可指向 Kairos 的 charts.db 以共享用户表（免迁移）；默认网关自有库。
    db_path: str = "gateway.db"

    # ── 登录回跳白名单（防开放重定向）──
    # 只允许回跳到这些主机后缀下的地址。逗号分隔。
    allowed_redirect_suffixes: str = ".xsticq.com,.lvh.me,localhost,127.0.0.1"

    # ── 浏览器跨源调用网关 API 时的 CORS 白名单（逗号分隔的完整 origin）──
    cors_origins: str = ""

    # ── 站点地址（拼 OAuth 回调 / 默认登录后跳转）──
    public_base_url: str = "https://id.xsticq.com"

    # ── 邮箱验证码登录（OTP）──
    email_provider: str = "log"      # log | smtp
    email_from: str = "xsticq <noreply@xsticq.com>"
    otp_ttl_seconds: int = 600
    otp_resend_seconds: int = 60
    otp_max_attempts: int = 5
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_ssl: bool = True

    # ── Google OAuth（留空则不显示 Google 登录）──
    google_client_id: str = ""
    google_client_secret: str = ""

    class Config:
        env_file = str(ROOT_DIR / ".env")
        env_file_encoding = "utf-8"

    @property
    def redirect_suffixes(self) -> list[str]:
        return [s.strip() for s in self.allowed_redirect_suffixes.split(",") if s.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [s.strip() for s in self.cors_origins.split(",") if s.strip()]


settings = Settings()
DB_PATH = (ROOT_DIR / settings.db_path) if not Path(settings.db_path).is_absolute() else Path(settings.db_path)
