"""pytest 夹具。"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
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


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture()
def live_server(tmp_path):
    """起真实 uvicorn 进程：同页槽双工并发必须走真并发，不能被 TestClient 串行化。"""
    port = _free_port()
    env = dict(os.environ)
    env["WALSEG_DB"] = str(tmp_path / "live.sqlite")
    env["WALSEG_FIXTURES"] = str(ROOT / "fixtures")
    env["PYTHONPATH"] = str(ROOT / "backend")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "walseg.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read().decode("utf-8", "replace") if proc.stdout else ""
                raise RuntimeError(f"uvicorn 提前退出：\n{out}")
            try:
                res = httpx.get(base + "/api/health", timeout=1.0)
                if res.status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            raise RuntimeError("uvicorn 未在预算内就绪")
        yield {"base": base, "proc": proc}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
