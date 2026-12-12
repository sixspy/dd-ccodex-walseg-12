"""冷启动灌种。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from walseg.settings import fixtures_dir
from walseg.store.repos import (
    JournalRepo,
    OperatorRepo,
    QuarantineRepo,
    SegmentRepo,
    VolumeRepo,
)
from walseg.store.sqlite_store import DbAdapter, SqliteStore


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def ensure_seeded(store: SqliteStore) -> None:
    if store.fetchone("SELECT COUNT(*) AS c FROM operators")["c"] > 0:
        return
    seed_path = fixtures_dir() / "seed.json"
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    with store.transaction(immediate=True) as conn:
        if conn.execute("SELECT COUNT(*) AS c FROM operators").fetchone()["c"] > 0:
            # 并发首启时另一路已经灌完，直接返回，避免 UNIQUE 冲突。
            return
        _seed(conn, payload)


def _seed(conn, payload: dict) -> None:
    scoped = DbAdapter(conn)
    op_repo = OperatorRepo(scoped)
    vol_repo = VolumeRepo(scoped)
    seg_repo = SegmentRepo(scoped)
    journal = JournalRepo(scoped)
    for user in payload.get("operators", []):
        op_repo.insert(user["login"], user["display_name"], hash_password(user["password"]), user.get("role", "loader"))
    for vol in payload.get("volumes", []):
        conn.execute(
            """
            INSERT INTO segment_volumes(vol_key, shard_id, quota_pages, used_pages, status, note)
            VALUES (?,?,?,?,?,?)
            """,
            (
                vol["vol_key"],
                vol["shard_id"],
                vol["quota_pages"],
                vol.get("used_pages", 0),
                vol.get("status", "open"),
                vol.get("note", ""),
            ),
        )
        row = vol_repo.by_key(vol["vol_key"])
        volume_id = int(row["id"])
        for seg in vol.get("segments", []):
            seg_repo.upsert_segment(
                volume_id,
                seg["seg_no"],
                seg["epoch"],
                seg["path_label"],
                seg.get("byte_size", 0),
                seg.get("page_count", 0),
                seg.get("formal_status", "formal"),
            )
            journal.append(volume_id, seg["seg_no"], seg.get("last_lsn", 0), "seed_segment", seg.get("note", ""))
            _seed_slot_frames(conn, vol["vol_key"], volume_id, seg)
    for q in payload.get("quarantine_samples", []):
        row = vol_repo.by_key(q["vol_key"])
        if row is None:
            continue
        QuarantineRepo(scoped).add(int(row["id"]), q["page_index"], q["error_code"], q.get("raw_hex", ""))


def _seed_slot_frames(conn, vol_key: str, volume_id: int, seg: dict) -> None:
    """种子段也要在页槽面落地，保证账实与占用灯天然一致。"""
    from walseg.store.slots import slot_key

    page_count = int(seg.get("page_count") or 0)
    epoch = int(seg.get("epoch") or 1)
    seg_no = int(seg["seg_no"])
    now = "1970-01-01T00:00:00+00:00"
    for page_index in range(page_count):
        key = slot_key(vol_key, seg_no, page_index)
        conn.execute(
            """
            INSERT OR IGNORE INTO page_slots(
                slot_key, volume_id, seg_no, page_index, holder_job, holder_session,
                state, epoch, lsn, created_at, updated_at
            ) VALUES (?,?,?,?,?,?, 'green', ?, 0, ?, ?)
            """,
            (key, volume_id, seg_no, page_index, "seed", "seed", epoch, now, now),
        )
        conn.execute(
            """
            INSERT INTO slot_frames(
                slot_key, volume_id, seg_no, page_index, job_key, operator_id,
                source_label, state, epoch, lsn, page_hash, raw_hex,
                error_code, created_at, decided_at
            ) VALUES (?,?,?,?,?,?,?, 'formal', ?, 0, ?, NULL, NULL, ?, ?)
            """,
            (
                key,
                volume_id,
                seg_no,
                page_index,
                "seed",
                0,
                seg.get("path_label", "seed"),
                epoch,
                f"seed-{seg_no}-{page_index}",
                now,
                now,
            ),
        )
