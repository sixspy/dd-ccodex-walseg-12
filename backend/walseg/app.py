"""uvicorn 入口。"""

from __future__ import annotations

from walseg.api.routes import create_app

app = create_app()
