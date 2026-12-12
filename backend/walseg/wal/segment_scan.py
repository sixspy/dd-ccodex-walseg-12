"""段文件顺序扫页。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from walseg.wal.constants import PAGE_SIZE
from walseg.wal.page_codec import PageCodecError, WalPage, decode_page, summarize_records


@dataclass(slots=True)
class PageScanRow:
    index: int
    offset: int
    ok: bool
    code: str | None
    page: WalPage | None


def scan_segment_bytes(data: bytes, strict_crc: bool = True) -> list[PageScanRow]:
    rows: list[PageScanRow] = []
    if not data:
        return rows
    if len(data) % PAGE_SIZE != 0:
        extra = len(data) % PAGE_SIZE
        data = data[: len(data) - extra]
    for index, offset in enumerate(range(0, len(data), PAGE_SIZE)):
        chunk = data[offset : offset + PAGE_SIZE]
        try:
            page = decode_page(chunk, strict_crc=strict_crc)
            rows.append(PageScanRow(index=index, offset=offset, ok=True, code=None, page=page))
        except PageCodecError as exc:
            rows.append(
                PageScanRow(index=index, offset=offset, ok=False, code=exc.code, page=None)
            )
    return rows


def scan_segment_file(path: Path, strict_crc: bool = True) -> list[PageScanRow]:
    return scan_segment_bytes(path.read_bytes(), strict_crc=strict_crc)


def scan_to_api(rows: list[PageScanRow]) -> list[dict]:
    payload: list[dict] = []
    for row in rows:
        if row.ok and row.page is not None:
            header = row.page.header
            payload.append(
                {
                    "index": row.index,
                    "offset": row.offset,
                    "ok": True,
                    "page_type": header.page_type,
                    "epoch": header.epoch,
                    "lsn": header.lsn,
                    "flags": header.flags,
                    "crc_ok": row.page.crc_ok,
                    "records": summarize_records(row.page.records),
                }
            )
        else:
            payload.append(
                {
                    "index": row.index,
                    "offset": row.offset,
                    "ok": False,
                    "error_code": row.code,
                }
            )
    return payload
