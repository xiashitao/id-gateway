# xsticq 统一登录网关 (id.xsticq.com)

中心化身份中心 (IdP)。一个账号，畅行所有 `*.xsticq.com` 应用。各应用（Telos、Kairos…）
是纯接入方，只验 JWT、不自己做登录。

## 架构

```
                 id.xsticq.com  (本服务 / FastAPI)
                 登录页 + 用户库 + 签发 JWT Cookie (Domain=.xsticq.com)
                          │  各子域共享同一 Cookie，用同一密钥验签
        ┌─────────────────┼──────────────────┐
   telos.xsticq.com   kairos.xsticq.com    未来应用…
   (Next.js RP)       (FastAPI RP)         (任意栈 RP)
```

登录态共享的本质：**同名 Cookie 挂父域 + 同一 `JWT_SECRET`（HS256） + claims `{sub,role,exp}`**。

## 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/login?redirect=<url>` | 登录页（密码/验证码/注册），成功回跳（回跳地址走白名单） |
| POST | `/api/auth/register` | 注册，下发 Cookie |
| POST | `/api/auth/login` | 密码登录 |
| POST | `/api/auth/email/send-code` | 发送邮箱验证码（`EMAIL_PROVIDER=log` 时打到日志） |
| POST | `/api/auth/email/verify` | 验证码登录/注册 |
| GET | `/api/auth/me` | 当前用户（带 Cookie） |
| POST | `/api/auth/logout` | 登出，清 Cookie |
| GET | `/api/auth/providers` | 可用第三方登录（Google 未配则 false） |
| GET | `/api/health` | 健康检查 |

## 本地运行（lvh.me 跨子域联调）

`lvh.me` 及其子域都解析到 `127.0.0.1`，可在本地真实验证跨子域 Cookie。

```bash
# 1) 启动网关（默认复用 Kairos venv；.env 已配 .lvh.me / secure=false）
./run.sh                       # → http://id.lvh.me:8020

# 2) Telos 接入：.env.local 设
#    AUTH_ENABLED=true
#    AUTH_JWT_SECRET=<与网关 .env 的 JWT_SECRET 同值>
#    AUTH_GATEWAY_URL=http://id.lvh.me:8020
#    然后访问 http://telos.lvh.me:3000/editor
```

流程：未登录访问 `telos.lvh.me/editor` → 跳 `id.lvh.me:8020/login?redirect=…` → 登录 →
Cookie 挂 `.lvh.me` → 跳回 Telos，已登录。

## 生产部署

1. 独立 venv：`python -m venv .venv && .venv/bin/pip install -r requirements.txt`
2. 复制 `.env.example` → `.env`，填 `JWT_SECRET`（`openssl rand -hex 32`）、
   `COOKIE_DOMAIN=.xsticq.com`、`COOKIE_SECURE=true`、`EMAIL_PROVIDER=smtp`+SMTP 配置。
3. 免用户迁移：把 `DB_PATH` 指向 Kairos 的 `charts.db`，网关与 Kairos 共享同一 `users` 表。
4. 用 `deploy/Caddyfile` 起 Caddy（自动 HTTPS），三个子域一并接管。
5. 各接入方共享同一 `JWT_SECRET`；Kairos 侧设 `COOKIE_NAME=xsticq_session`、
   `COOKIE_DOMAIN=.xsticq.com`、`JWT_SECRET=<同值>`（见其 `.env`）。

## 接入方契约

见 `Telos/AUTH.md`。要点：Cookie `xsticq_session`、`Domain=.xsticq.com`、HS256、
登录页 `id.xsticq.com/login?redirect=`、用户资料 `GET /api/auth/me`。
