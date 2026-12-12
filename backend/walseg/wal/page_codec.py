"""定长页打包与解析。"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from walseg.wal.constants import (
    FOOTER_CRC_OFFSET,
    HEADER_SIZE,
    MAGIC,
    PAGE_SIZE,
    RECORD_TYPE_NAMES,
)
from walseg.wal.crc import crc32_bytes, verify_page_crc
from walseg.wal.tlv import TlvError, TlvRecord, iter_records, pack_record


@dataclass(slots=True)
class PageHeader:
    magic: bytes
    page_type: int
    flags: int
    epoch: int
    lsn: int


@dataclass(slots=True)
class WalPage:
    header: PageHeader
    records: list[TlvRecord]
    raw: bytes
    crc_ok: bool


class PageCodecError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def parse_header(page: bytes) -> PageHeader:
    if len(page) != PAGE_SIZE:
        raise PageCodecError("PAGE_SIZE", f"页长应为 {PAGE_SIZE}")
    magic = bytes(page[0:4])
    if magic != MAGIC:
        raise PageCodecError("TORN_MAGIC", f"魔数异常: {magic!r}")
    page_type = page[4]
    flags = page[5]
    epoch = struct.unpack_from("<I", page, 6)[0]
    lsn = struct.unpack_from("<Q", page, 10)[0]
    return PageHeader(magic=magic, page_type=page_type, flags=flags, epoch=epoch, lsn=lsn)


def encode_page(
    page_type: int,
    epoch: int,
    lsn: int,
    records: list[tuple[int, bytes]],
    flags: int = 0,
) -> bytes:
    buf = bytearray(PAGE_SIZE)
    buf[0:4] = MAGIC
    buf[4] = page_type & 0xFF
    buf[5] = flags & 0xFF
    struct.pack_into("<I", buf, 6, epoch & 0xFFFFFFFF)
    struct.pack_into("<Q", buf, 10, lsn & 0xFFFFFFFFFFFFFFFF)
    off = HEADER_SIZE
    for rtype, payload in records:
        chunk = pack_record(rtype, payload)
        if off + len(chunk) > FOOTER_CRC_OFFSET:
            raise PageCodecError("LEN_PAST_PAGE", "记录序列超过页容量")
        buf[off : off + len(chunk)] = chunk
        off += len(chunk)
    crc = crc32_bytes(bytes(buf[:FOOTER_CRC_OFFSET]))
    struct.pack_into("<I", buf, FOOTER_CRC_OFFSET, crc)
    return bytes(buf)


def decode_page(page: bytes, strict_crc: bool = True) -> WalPage:
    header = parse_header(page)
    crc_ok = verify_page_crc(page)
    if strict_crc and not crc_ok:
        raise PageCodecError("CRC_FLIP", "页脚 CRC 与正文不符")
    try:
        records = iter_records(page)
    except TlvError as exc:
        raise PageCodecError(exc.code, exc.message) from exc
    for rec in records:
        if rec.rtype not in RECORD_TYPE_NAMES and rec.rtype not in (0x00, 0xFF):
            raise PageCodecError("TYPE_UNREG", f"未登记记录类型 0x{rec.rtype:02x}")
    return WalPage(header=header, records=records, raw=page, crc_ok=crc_ok)


def summarize_records(records: list[TlvRecord]) -> list[dict]:
    rows: list[dict] = []
    for item in records:
        name = RECORD_TYPE_NAMES.get(item.rtype, f"unknown_{item.rtype:02x}")
        preview = item.payload[:32].hex()
        rows.append(
            {
                "offset": item.offset,
                "rtype": item.rtype,
                "rtype_name": name,
                "length": len(item.payload),
                "preview_hex": preview,
            }
        )
    return rows
