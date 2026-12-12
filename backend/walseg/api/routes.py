"""应用路由注册。"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import Depends, FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from walseg.api.deps import get_auth, get_store, require_operator
from walseg.ingest.pipeline import IngestPipeline
from walseg.ingest.validators import validate_byte_length, validate_quota, validate_source_name
from walseg.journal.replay import ReplayPlanner, format_journal_row
from walseg.settings import SESSION_COOKIE, repo_root
from walseg.slotbook.registry import discover_faults
from walseg.store.repos import IngestRepo, QuarantineRepo, SegmentRepo, VolumeRepo
from walseg.store.volume_stats import all_volume_cards, volume_dashboard
from walseg.api.help_text import help_bundle
from walseg.wal.record_lexicon import export_flat, lexicon_stats
from walseg.wal.segment_scan import scan_segment_bytes, scan_to_api


def create_app() -> FastAPI:
    app = FastAPI(title="WAL 段实验室", version="0.1.0")
    static_root = repo_root() / "static"

    @app.get("/api/health")
    def health():
        return {"ok": True, "service": "walseg"}

    @app.get("/api/help")
    def help_index():
        return {"ok": True, "items": help_bundle()}

    @app.post("/api/auth/login")
    async def login(payload: dict):
        login_name = str(payload.get("login", "")).strip()
        password = str(payload.get("password", ""))
        result = get_auth().login(login_name, password)
        if result is None:
            return {"ok": False, "message": "账号或口令错误"}
        token, profile = result
        from fastapi.responses import JSONResponse

        resp = JSONResponse({"ok": True, "profile": profile})
        resp.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax")
        return resp

    @app.get("/api/auth/me")
    def me(profile: dict = Depends(require_operator)):
        return {"ok": True, "profile": profile}

    @app.get("/api/volumes")
    def list_volumes(profile: dict = Depends(require_operator)):
        store = get_store()
        rows = VolumeRepo(store).list_volumes()
        return {"ok": True, "items": rows}

    @app.get("/api/volumes/{vol_key}/segments")
    def list_segments(vol_key: str, profile: dict = Depends(require_operator)):
        store = get_store()
        vol = VolumeRepo(store).by_key(vol_key)
        if vol is None:
            return {"ok": False, "message": "段卷不存在"}
        segs = SegmentRepo(store).list_for_volume(int(vol["id"]))
        return {"ok": True, "items": segs}

    @app.get("/api/journal/recent")
    def journal_recent(profile: dict = Depends(require_operator)):
        store = get_store()
        rows = ReplayPlanner(store).recent_feed(60)
        return {"ok": True, "items": [format_journal_row(row) for row in rows]}

    @app.get("/api/quarantine/{vol_key}")
    def quarantine_list(vol_key: str, profile: dict = Depends(require_operator)):
        store = get_store()
        vol = VolumeRepo(store).by_key(vol_key)
        if vol is None:
            return {"ok": False, "message": "段卷不存在"}
        rows = QuarantineRepo(store).list_for_volume(int(vol["id"]))
        return {"ok": True, "items": rows}

    @app.post("/api/ingest/upload")
    async def ingest_upload(
        vol_key: str = Form(...),
        source_name: str = Form(...),
        strict_crc: bool = Form(True),
        file: UploadFile = File(...),
        profile: dict = Depends(require_operator),
    ):
        store = get_store()
        vol = VolumeRepo(store).by_key(vol_key)
        if vol is None:
            return {"ok": False, "message": "段卷不存在"}
        raw = await file.read()
        ok_len, msg = validate_byte_length(raw)
        if not ok_len:
            return {"ok": False, "message": msg}
        pages = len(raw) // 512
        ok_quota, quota_msg = validate_quota(int(vol["used_pages"]), int(vol["quota_pages"]), pages)
        if not ok_quota:
            return {"ok": False, "message": quota_msg}
        ok_name, name_or_msg = validate_source_name(source_name)
        if not ok_name:
            return {"ok": False, "message": name_or_msg}
        outcome = IngestPipeline(store).run(int(profile["id"]), vol_key, name_or_msg, raw, strict_crc=strict_crc)
        return {"ok": True, "outcome": asdict(outcome)}

    @app.get("/api/ingest/jobs/{job_key}")
    def ingest_job(job_key: str, profile: dict = Depends(require_operator)):
        detail = IngestRepo(get_store()).job_detail(job_key)
        if detail is None:
            return {"ok": False, "message": "作业不存在"}
        return {"ok": True, "job": detail}

    @app.post("/api/decode/preview")
    async def decode_preview(file: UploadFile = File(...), profile: dict = Depends(require_operator)):
        raw = await file.read()
        rows = scan_segment_bytes(raw, strict_crc=True)
        return {"ok": True, "pages": scan_to_api(rows)}

    @app.get("/api/slotbook/faults")
    def slotbook_faults(profile: dict = Depends(require_operator)):
        return {"ok": True, "items": discover_faults()}

    @app.get("/api/volumes/board")
    def volumes_board(profile: dict = Depends(require_operator)):
        return {"ok": True, "items": all_volume_cards(get_store())}

    @app.get("/api/volumes/{vol_key}/board")
    def volume_board(vol_key: str, profile: dict = Depends(require_operator)):
        board = volume_dashboard(get_store(), vol_key)
        if board is None:
            return {"ok": False, "message": "段卷不存在"}
        return {"ok": True, "board": board}

    @app.get("/api/lexicon/samples")
    def lexicon_samples(profile: dict = Depends(require_operator)):
        return {"ok": True, "stats": lexicon_stats(), "items": export_flat()[:40]}

    app.mount("/assets", StaticFiles(directory=str(static_root / "assets")), name="assets")

    @app.get("/")
    def index_page():
        return FileResponse(static_root / "index.html")

    return app
