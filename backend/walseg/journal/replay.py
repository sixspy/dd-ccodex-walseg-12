"""重做窗口计算与日志查询封装。"""

from __future__ import annotations

from dataclasses import dataclass

from walseg.store.repos import JournalRepo
from walseg.store.sqlite_store import SqliteStore


@dataclass(slots=True)
class ReplayWindow:
    start_lsn: int
    end_lsn: int
    seg_no: int


class ReplayPlanner:
    def __init__(self, store: SqliteStore) -> None:
        self.journal = JournalRepo(store)

    def plan(self, last_checkpoint_lsn: int, head_lsn: int, seg_no: int) -> ReplayWindow:
        if head_lsn < last_checkpoint_lsn:
            raise ValueError("重做头 LSN 落后于检查点")
        return ReplayWindow(start_lsn=last_checkpoint_lsn, end_lsn=head_lsn, seg_no=seg_no)

    def recent_feed(self, limit: int = 40) -> list[dict]:
        return self.journal.list_recent(limit)


def format_journal_row(row: dict) -> dict:
    return {
        "id": row["id"],
        "volume_id": row["volume_id"],
        "seg_no": row["seg_no"],
        "lsn": row["lsn"],
        "action": row["action"],
        "detail": row["detail"],
        "created_at": row["created_at"],
    }
