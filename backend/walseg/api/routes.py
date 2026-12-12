"""应用路由注册。"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import Depends, FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from walseg.api.deps import get_auth, get_store, require_operator
from walseg.ingest.pipeline import IngestPipeline, QuotaExceeded
from walseg.ingest.validators import validate_byte_length, validate_source_name
from walseg.journal.replay import ReplayPlanner, format_journal_row
from walseg.settings import SESSION_COOKIE, repo_root
from walseg.slotbook.registry import discover_faults
from walseg.store.repos import IngestRepo, QuarantineRepo, SegmentRepo, VolumeRepo
from walseg.store import slots as slot_state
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
        ok_name, name_or_msg = validate_source_name(source_name)
        if not ok_name:
            return {"ok": False, "message": name_or_msg}
        try:
            outcome = IngestPipeline(store).run(
                int(profile["id"]),
                vol_key,
                name_or_msg,
                raw,
                strict_crc=strict_crc,
                session_label=str(profile["login"]),
            )
        except QuotaExceeded as exc:
            return {"ok": False, "message": str(exc)}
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

    @app.get("/api/volumes/{vol_key}/slots")
    def volume_slots(vol_key: str, profile: dict = Depends(require_operator)):
        store = get_store()
        vol = VolumeRepo(store).by_key(vol_key)
        if vol is None:
            return {"ok": False, "message": "段卷不存在"}
        volume_id = int(vol["id"])
        with store.connection() as conn:
            policy_row = conn.execute("SELECT * FROM slot_policy WHERE id = 1").fetchone()
            slots = slot_state.slot_lights(conn, volume_id)
            consistency = slot_state.consistency_report(conn, volume_id)
            formal = slot_state.formal_pages(conn, volume_id)
        return {
            "ok": True,
            "policy": dict(policy_row) if policy_row is not None else None,
            "items": slots,
            "formal_pages": formal,
            "consistency": consistency,
        }

    @app.get("/api/slots/{slot}/frames")
    def slot_frames(slot: str, profile: dict = Depends(require_operator)):
        with get_store().connection() as conn:
            frames = slot_state.frame_rows(conn, slot)
        return {"ok": True, "slot_key": slot, "items": frames}

    @app.get("/api/ingest/slot-policy")
    def slot_policy_get(profile: dict = Depends(require_operator)):
        with get_store().connection() as conn:
            row = conn.execute("SELECT * FROM slot_policy WHERE id = 1").fetchone()
        return {"ok": True, "policy": dict(row) if row is not None else None}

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
