#!/usr/bin/env bash
# 本地启动网关。默认复用 Kairos 的 venv（已装 fastapi/uvicorn/jose/bcrypt 等）。
# 需要独立环境时：python -m venv .venv && .venv/bin/pip install -r requirements.txt
set -e
cd "$(dirname "$0")"

VENV_PY="${VENV_PY:-/Users/xiashitao/Documents/code/python/zhufeng/mcp/bazibase/.venv/bin/uvicorn}"
PORT="${PORT:-8020}"

exec "$VENV_PY" app.main:app --host 0.0.0.0 --port "$PORT" --reload
