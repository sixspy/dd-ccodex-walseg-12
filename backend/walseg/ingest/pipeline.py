"""投喂作业：扫页、记账、隔离。"""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from walseg.store.repos import IngestRepo, JournalRepo, QuarantineRepo, SegmentRepo, VolumeRepo
from walseg.store.sqlite_store import SqliteStore
from walseg.wal.page_codec import summarize_records
from walseg.wal.segment_scan import scan_segment_bytes


@dataclass(slots=True)
class IngestOutcome:
    job_key: str
    good_pages: int
    bad_pages: int
    state: str


class IngestPipeline:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store
        self.jobs = IngestRepo(store)
        self.volumes = VolumeRepo(store)
        self.segments = SegmentRepo(store)
        self.journal = JournalRepo(store)
        self.quarantine = QuarantineRepo(store)

    def run(
        self,
        operator_id: int,
        vol_key: str,
        source_name: str,
        raw: bytes,
        strict_crc: bool = True,
    ) -> IngestOutcome:
        volume = self.volumes.by_key(vol_key)
        if volume is None:
            raise ValueError("段卷不存在")
        volume_id = int(volume["id"])
        job_key = f"ing-{secrets.token_hex(6)}"
        job_id = self.jobs.create_job(job_key, operator_id, volume_id, source_name)
        rows = scan_segment_bytes(raw, strict_crc=strict_crc)
        good = 0
        bad = 0
        max_epoch = 0
        max_lsn = 0
        for row in rows:
            if row.ok and row.page is not None:
                good += 1
                header = row.page.header
                max_epoch = max(max_epoch, header.epoch)
                max_lsn = max(max_lsn, header.lsn)
                preview = summarize_records(row.page.records)
                self.jobs.add_page_row(job_id, row.index, header.lsn, "accept", None, preview)
            else:
                bad += 1
                code = row.code or "UNKNOWN"
                self.jobs.add_page_row(job_id, row.index, None, "reject", code, [])
                chunk = raw[row.offset : row.offset + 512] if row.offset + 512 <= len(raw) else b""
                self.quarantine.add(volume_id, row.index, code, chunk.hex())
        state = "done" if bad == 0 else "done_with_rejects"
        self.jobs.finish_job(job_id, state, good, bad)
        page_count = good + bad
        self.volumes.bump_used_pages(volume_id, good)
        self.segments.upsert_segment(
            volume_id,
            seg_no=max_epoch or 1,
            epoch=max_epoch or 1,
            path_label=source_name,
            byte_size=len(raw),
            page_count=page_count,
            formal_status="formal" if bad == 0 else "mixed",
        )
        self.journal.append(volume_id, max_epoch or 1, max_lsn, "ingest", f"{source_name}:{good}/{page_count}")
        return IngestOutcome(job_key=job_key, good_pages=good, bad_pages=bad, state=state)
