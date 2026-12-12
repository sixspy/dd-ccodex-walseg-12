"""pytest 夹具。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ["WALSEG_DB"] = str(ROOT / "data" / "test_walseg.sqlite")
os.environ["WALSEG_FIXTURES"] = str(ROOT / "fixtures")
os.environ["PYTHONPATH"] = str(ROOT / "backend")

from walseg.app import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test.sqlite"
    monkeypatch.setenv("WALSEG_DB", str(db_file))
    monkeypatch.setenv("WALSEG_FIXTURES", str(ROOT / "fixtures"))
    with TestClient(app) as c:
        yield c
