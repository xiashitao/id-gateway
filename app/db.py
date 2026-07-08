"""SQLite 连接 + 用户/验证码表。

表结构与 Kairos 完全一致，因此可通过 DB_PATH 指向 Kairos 的 charts.db 共享用户库，
免数据迁移；也可独立使用自己的 gateway.db。
"""
import sqlite3

from .config import DB_PATH

_CREATE_USERS = """
CREATE TABLE IF NOT EXISTS users (
    id            TEXT PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name          TEXT NOT NULL DEFAULT '',
    role          TEXT NOT NULL DEFAULT 'user'
                  CHECK(role IN ('user', 'pro', 'max', 'admin')),
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
)
"""

_CREATE_USERS_INDEX = "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)"

_CREATE_EMAIL_CODES = """
CREATE TABLE IF NOT EXISTS email_codes (
    email       TEXT PRIMARY KEY,
    code        TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    attempts    INTEGER NOT NULL DEFAULT 0,
    sent_at     TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db() -> None:
    conn = get_db()
    try:
        conn.execute(_CREATE_USERS)
        conn.execute(_CREATE_EMAIL_CODES)
        conn.execute(_CREATE_USERS_INDEX)
        conn.commit()
    finally:
        conn.close()
