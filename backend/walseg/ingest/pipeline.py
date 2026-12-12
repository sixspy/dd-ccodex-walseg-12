"""投喂作业：扫页、同页槽裁决、记账、隔离。"""

from __future__ import annotations

import json
import secrets
import sqlite3
from dataclasses import dataclass

from walseg.store.repos import utc_now
from walseg.store.slots import (
    ERR_SLOT_CONFLICT,
    POLICY_FIRST_WINS,
    claim_first_wins,
    ensure_policy,
    page_fingerprint,
    slot_key,
)
from walseg.store.sqlite_store import SqliteStore
from walseg.wal.page_codec import summarize_records
from walseg.wal.segment_scan import scan_segment_bytes


@dataclass(slots=True)
class IngestOutcome:
    job_key: str
    good_pages: int
    bad_pages: int
    state: str
    accepted_pages: int = 0
    rejected_slots: int = 0
    policy: str = POLICY_FIRST_WINS
    slot_keys: str = ""


class QuotaExceeded(Exception):
    pass


class IngestPipeline:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def run(
        self,
        operator_id: int,
        vol_key: str,
        source_name: str,
        raw: bytes,
        strict_crc: bool = True,
        session_label: str = "",
    ) -> IngestOutcome:
        rows = scan_segment_bytes(raw, strict_crc=strict_crc)
        job_key = f"ing-{secrets.token_hex(6)}"
        now = utc_now()
        with self.store.transaction(immediate=True) as conn:
            policy = ensure_policy(conn)
            if policy != POLICY_FIRST_WINS:
                # 代码只实现先到先占；口径表被改成未实现分支时直接拒跑，
                # 绝不允许同一引擎里两套结局并存。
                raise ValueError(f"未实现的口径: {policy}")
            volume = conn.execute(
                "SELECT * FROM segment_volumes WHERE vol_key = ?", (vol_key,)
            ).fetchone()
            if volume is None:
                raise ValueError("段卷不存在")
            volume_id = int(volume["id"])
            incoming_pages = len(raw) // 512
            used = int(volume["used_pages"])
            quota = int(volume["quota_pages"])
            if used + incoming_pages > quota:
                raise QuotaExceeded("段卷配额将超限")

            job_id = self._create_job(conn, job_key, operator_id, volume_id, source_name, now)
            good = 0
            bad = 0
            accepted = 0
            rejected_slots = 0
            max_epoch = 0
            max_lsn = 0
            accepted_lsn = 0
            touched_segs: set[int] = set()
            slot_keys: list[str] = []

            for row in rows:
                if row.ok and row.page is not None:
                    good += 1
                    header = row.page.header
                    max_epoch = max(max_epoch, header.epoch)
                    max_lsn = max(max_lsn, header.lsn)
                    seg_no = header.epoch or 1
                    touched_segs.add(seg_no)
                    preview = summarize_records(row.page.records)
                    chunk = raw[row.offset : row.offset + 512]
                    won, _frame_id, err = claim_first_wins(
                        conn,
                        vol_key=vol_key,
                        volume_id=volume_id,
                        seg_no=seg_no,
                        page_index=row.index,
                        epoch=header.epoch,
                        lsn=header.lsn,
                        page_hash=page_fingerprint(chunk),
                        raw_hex="",
                        job_key=job_key,
                        operator_id=operator_id,
                        session_label=session_label,
                        source_label=source_name,
                    )
                    key = slot_key(vol_key, seg_no, row.index)
                    slot_keys.append(key)
                    if won:
                        accepted += 1
                        accepted_lsn = max(accepted_lsn, header.lsn)
                        self._add_page_row(conn, job_id, row.index, header.lsn, "accept", None, preview)
                    else:
                        rejected_slots += 1
                        self._add_page_row(conn, job_id, row.index, header.lsn, "reject", err, [])
                else:
                    bad += 1
                    code = row.code or "UNKNOWN"
                    self._add_page_row(conn, job_id, row.index, None, "reject", code, [])
                    chunk = raw[row.offset : row.offset + 512] if row.offset + 512 <= len(raw) else b""
                    self._quarantine(conn, volume_id, row.index, code, chunk.hex(), now)

            if accepted:
                conn.execute(
                    "UPDATE segment_volumes SET used_pages = used_pages + ? WHERE id = ?",
                    (accepted, volume_id),
                )
            for seg_no in sorted(touched_segs):
                self._sync_segment(
                    conn,
                    volume_id,
                    seg_no,
                    source_name,
                    formal_status="mixed" if bad else "formal",
                )
            if bad == 0 and rejected_slots == 0:
                state = "done"
            elif rejected_slots > 0 and bad == 0:
                state = "slot_rejected"
            else:
                state = "done_with_rejects"
            self._finish_job(conn, job_id, state, good, bad, accepted, rejected_slots, now)
            if accepted:
                conn.execute(
                    """
                    INSERT INTO journal_entries(volume_id, seg_no, lsn, action, detail, created_at)
                    VALUES (?,?,?,?,?,?)
                    """,
                    (
                        volume_id,
                        max_epoch or 1,
                        accepted_lsn or max_lsn,
                        "ingest",
                        f"{source_name}:{accepted}/{len(rows)}",
                        now,
                    ),
                )
            if rejected_slots:
                conn.execute(
                    """
                    INSERT INTO journal_entries(volume_id, seg_no, lsn, action, detail, created_at)
                    VALUES (?,?,?,?,?,?)
                    """,
                    (
                        volume_id,
                        max_epoch or 1,
                        max_lsn,
                        "slot_conflict",
                        f"{source_name}:{rejected_slots} 帧同槽撞写已硬拒",
                        now,
                    ),
                )
        return IngestOutcome(
            job_key=job_key,
            good_pages=good,
            bad_pages=bad,
            state=state,
            accepted_pages=accepted,
            rejected_slots=rejected_slots,
            policy=policy,
            slot_keys=",".join(slot_keys),
        )

    @staticmethod
    def _create_job(
        conn: sqlite3.Connection,
        job_key: str,
        operator_id: int,
        volume_id: int,
        source_name: str,
        now: str,
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO ingest_jobs(job_key, operator_id, volume_id, source_name, state, created_at)
            VALUES (?,?,?,?,'running',?)
            """,
            (job_key, operator_id, volume_id, source_name, now),
        )
        return int(cur.lastrowid)

    @staticmethod
    def _finish_job(
        conn: sqlite3.Connection,
        job_id: int,
        state: str,
        good: int,
        bad: int,
        accepted: int,
        rejected: int,
        now: str,
    ) -> None:
        conn.execute(
            """
            UPDATE ingest_jobs
            SET state = ?, good_pages = ?, bad_pages = ?, accepted_pages = ?,
                rejected_slots = ?, finished_at = ?
            WHERE id = ?
            """,
            (state, good, bad, accepted, rejected, now, job_id),
        )

    @staticmethod
    def _add_page_row(
        conn: sqlite3.Connection,
        job_id: int,
        page_index: int,
        lsn: int | None,
        verdict: str,
        error_code: str | None,
        preview: list[dict],
    ) -> None:
        conn.execute(
            """
            INSERT INTO ingest_page_rows(job_id, page_index, lsn, verdict, error_code, preview_json)
            VALUES (?,?,?,?,?,?)
            """,
            (
                job_id,
                page_index,
                lsn,
                verdict,
                error_code,
                json.dumps(preview, ensure_ascii=False),
            ),
        )

    @staticmethod
    def _quarantine(
        conn: sqlite3.Connection,
        volume_id: int,
        page_index: int,
        code: str,
        raw_hex: str,
        now: str,
    ) -> None:
        conn.execute(
            """
            INSERT INTO quarantine_rows(volume_id, page_index, error_code, raw_hex, created_at)
            VALUES (?,?,?,?,?)
            """,
            (volume_id, page_index, code, raw_hex, now),
        )

    @staticmethod
    def _sync_segment(
        conn: sqlite3.Connection,
        volume_id: int,
        seg_no: int,
        source_name: str,
        formal_status: str = "formal",
    ) -> None:
        """段文件元数据以正式槽页实数为准，杜绝“回放页比磁盘多一行”。"""
        count_row = conn.execute(
            """
            SELECT COUNT(*) AS c FROM slot_frames
            WHERE volume_id = ? AND seg_no = ? AND state = 'formal'
            """,
            (volume_id, int(seg_no)),
        ).fetchone()
        page_count = int(count_row["c"]) if count_row else 0
        epoch_row = conn.execute(
            """
            SELECT MAX(epoch) AS e FROM slot_frames
            WHERE volume_id = ? AND seg_no = ? AND state = 'formal'
            """,
            (volume_id, int(seg_no)),
        ).fetchone()
        epoch = int(epoch_row["e"]) if epoch_row and epoch_row["e"] is not None else int(seg_no)
        existing = conn.execute(
            "SELECT formal_status FROM segment_files WHERE volume_id = ? AND seg_no = ?",
            (volume_id, int(seg_no)),
        ).fetchone()
        if not page_count:
            merged_status = "draft"
        elif existing is not None and existing["formal_status"] == "mixed":
            # 一旦混收，不因后续好页回写成 formal。
            merged_status = "mixed"
        else:
            merged_status = formal_status
        conn.execute(
            """
            INSERT INTO segment_files(
                volume_id, seg_no, epoch, path_label, byte_size, page_count, formal_status
            )
            VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(volume_id, seg_no) DO UPDATE SET
                epoch=excluded.epoch,
                byte_size=excluded.byte_size,
                page_count=excluded.page_count,
                formal_status=excluded.formal_status
            """,
            (
                volume_id,
                int(seg_no),
                epoch,
                source_name,
                page_count * 512,
                page_count,
                merged_status,
            ),
        )
