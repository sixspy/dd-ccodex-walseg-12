"""运行时路径与环境变量。"""

from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def db_path() -> Path:
    raw = os.environ.get("WALSEG_DB", "data/walseg.sqlite")
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root() / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def fixtures_dir() -> Path:
    raw = os.environ.get("WALSEG_FIXTURES", "fixtures")
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root() / path
    return path


SESSION_COOKIE = "walseg_session"
SESSION_TTL_SECONDS = 8 * 3600
