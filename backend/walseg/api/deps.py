"""依赖注入。"""

from __future__ import annotations

from fastapi import Cookie, HTTPException

from walseg.security.auth import AuthService
from walseg.settings import SESSION_COOKIE
from walseg.store.bootstrap import ensure_seeded
from walseg.store.sqlite_store import SqliteStore
from walseg.settings import db_path

_store: SqliteStore | None = None


def get_store() -> SqliteStore:
    global _store
    if _store is None:
        _store = SqliteStore(db_path())
        ensure_seeded(_store)
    return _store


def get_auth() -> AuthService:
    return AuthService(get_store())


def require_operator(token: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    profile = get_auth().resolve(token)
    if profile is None:
        raise HTTPException(status_code=401, detail="未登录或会话失效")
    return profile
