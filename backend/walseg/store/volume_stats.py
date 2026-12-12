"""段卷统计面板数据。"""

from __future__ import annotations

from typing import Any

from walseg.store.repos import QuarantineRepo, SegmentRepo, VolumeRepo
from walseg.store.slots import consistency_report
from walseg.store.sqlite_store import SqliteStore


def volume_dashboard(store: SqliteStore, vol_key: str) -> dict[str, Any] | None:
    vol_repo = VolumeRepo(store)
    vol = vol_repo.by_key(vol_key)
    if vol is None:
        return None
    volume_id = int(vol["id"])
    segments = SegmentRepo(store).list_for_volume(volume_id)
    quarantine = QuarantineRepo(store).list_for_volume(volume_id)
    formal_pages = sum(int(s.get("page_count") or 0) for s in segments if s.get("formal_status") == "formal")
    mixed_pages = sum(int(s.get("page_count") or 0) for s in segments if s.get("formal_status") == "mixed")
    used = int(vol["used_pages"])
    quota = int(vol["quota_pages"])
    headroom = max(0, quota - used)
    with store.connection() as conn:
        consistency = consistency_report(conn, volume_id)
    return {
        "vol_key": vol_key,
        "shard_id": int(vol["shard_id"]),
        "quota_pages": quota,
        "used_pages": used,
        "headroom_pages": headroom,
        "segment_count": len(segments),
        "formal_page_estimate": formal_pages,
        "mixed_page_estimate": mixed_pages,
        "quarantine_rows": len(quarantine),
        "status": vol["status"],
        "note": vol["note"],
        "slot_green": bool(consistency["all_green"]),
        "slot_consistency": consistency,
    }


def all_volume_cards(store: SqliteStore) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for vol in VolumeRepo(store).list_volumes():
        board = volume_dashboard(store, vol["vol_key"])
        if board is not None:
            cards.append(board)
    return cards


def quota_state(used: int, quota: int) -> str:
    if quota <= 0:
        return "unknown"
    ratio = used / quota
    if ratio >= 1.0:
        return "full"
    if ratio >= 0.85:
        return "warn"
    return "ok"


def narrate_quota(used: int, quota: int) -> str:
    state = quota_state(used, quota)
    if state == "full":
        return "段卷已达配额上限，新投喂将被拒绝"
    if state == "warn":
        return "段卷接近配额，请优先清理混收段"
    return "段卷配额充足"