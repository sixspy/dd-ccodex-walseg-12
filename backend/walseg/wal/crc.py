"""页级 CRC32。"""

from __future__ import annotations

import zlib

from walseg.wal.constants import FOOTER_CRC_OFFSET


def crc32_bytes(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def body_for_crc(page: bytes) -> bytes:
    return page[:FOOTER_CRC_OFFSET]


def verify_page_crc(page: bytes) -> bool:
    if len(page) < FOOTER_CRC_OFFSET + 4:
        return False
    import struct

    expected = struct.unpack_from("<I", page, FOOTER_CRC_OFFSET)[0]
    actual = crc32_bytes(body_for_crc(page))
    return expected == actual
