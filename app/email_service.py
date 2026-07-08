"""发送登录验证码。log（开发打日志）| smtp（通用 SMTP）。"""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.mime.text import MIMEText
from email.utils import parseaddr

from .config import settings

logger = logging.getLogger("xsticq.gateway.email")


def send_login_code(to_email: str, code: str) -> None:
    minutes = max(1, settings.otp_ttl_seconds // 60)
    subject = "xsticq 登录验证码"
    body = (
        f"你的登录验证码是：{code}\n\n"
        f"{minutes} 分钟内有效。若非本人操作，请忽略此邮件。"
    )
    if settings.email_provider == "smtp":
        _send_smtp(to_email, subject, body)
    else:
        # 开发模式：验证码打到日志，本地不配邮箱也能跑通全流程。
        logger.warning("[DEV OTP] %s -> %s", to_email, code)
        print(f"\n=== [DEV OTP] 发给 {to_email} 的登录验证码：{code} ===\n", flush=True)


def _send_smtp(to_email: str, subject: str, body: str) -> None:
    from_addr = parseaddr(settings.email_from)[1] or settings.smtp_user
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = settings.email_from
    msg["To"] = to_email
    if settings.smtp_ssl:
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ctx) as s:
            s.login(settings.smtp_user, settings.smtp_password)
            s.sendmail(from_addr, [to_email], msg.as_string())
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as s:
            s.starttls(context=ssl.create_default_context())
            s.login(settings.smtp_user, settings.smtp_password)
            s.sendmail(from_addr, [to_email], msg.as_string())
