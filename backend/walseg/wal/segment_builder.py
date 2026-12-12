"""从逻辑记录序列构建段字节。"""

from __future__ import annotations

from dataclasses import dataclass

from walseg.wal.constants import PAGE_SIZE
from walseg.wal.page_codec import encode_page


@dataclass(slots=True)
class LogicalRecord:
    rtype: int
    payload: bytes


@dataclass(slots=True)
class LogicalPage:
    page_type: int
    epoch: int
    lsn: int
    records: list[LogicalRecord]
    flags: int = 0

    def to_bytes(self) -> bytes:
        tuples = [(rec.rtype, rec.payload) for rec in self.records]
        return encode_page(self.page_type, self.epoch, self.lsn, tuples, flags=self.flags)


@dataclass(slots=True)
class LogicalSegment:
    pages: list[LogicalPage]

    def to_bytes(self) -> bytes:
        return b"".join(page.to_bytes() for page in self.pages)

    @property
    def page_count(self) -> int:
        return len(self.pages)


def build_demo_segment(epoch: int = 100, base_lsn: int = 10) -> LogicalSegment:
    pages = [
        LogicalPage(
            page_type=0x01,
            epoch=epoch,
            lsn=base_lsn,
            records=[
                LogicalRecord(0x10, b"tbl_account\x00id=1"),
                LogicalRecord(0x11, b"tbl_account\x00bal=99"),
            ],
        ),
        LogicalPage(
            page_type=0x01,
            epoch=epoch,
            lsn=base_lsn + 1,
            records=[LogicalRecord(0x20, b"ckpt\x00replay")],
        ),
        LogicalPage(
            page_type=0x03,
            epoch=epoch,
            lsn=base_lsn + 2,
            records=[LogicalRecord(0x30, b"next_seg\x002")],
        ),
    ]
    return LogicalSegment(pages=pages)


def validate_segment_size(data: bytes) -> tuple[bool, str]:
    if len(data) % PAGE_SIZE != 0:
        return False, "段字节数不是整页倍数"
    if len(data) == 0:
        return False, "空段"
    return True, ""


def slice_page(data: bytes, index: int) -> bytes:
    start = index * PAGE_SIZE
    end = start + PAGE_SIZE
    if end > len(data):
        raise IndexError("页索引越界")
    return data[start:end]


def page_lsn_series(segment: LogicalSegment) -> list[int]:
    return [page.lsn for page in segment.pages]


def remap_epochs(segment: LogicalSegment, epoch: int) -> LogicalSegment:
    pages = [
        LogicalPage(
            page_type=p.page_type,
            epoch=epoch,
            lsn=p.lsn,
            records=list(p.records),
            flags=p.flags,
        )
        for p in segment.pages
    ]
    return LogicalSegment(pages=pages)