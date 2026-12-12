"""投喂前字节形态快速探测（不替代完整解码）。"""

from __future__ import annotations

from walseg.wal.constants import MAGIC, PAGE_SIZE


def all_pages_magic_ok(data: bytes) -> bool:
    for offset in range(0, len(data), PAGE_SIZE):
        if data[offset : offset + 4] != MAGIC:
            return False
    return True


def count_magic_failures(data: bytes) -> int:
    fails = 0
    for offset in range(0, len(data), PAGE_SIZE):
        if data[offset : offset + 4] != MAGIC:
            fails += 1
    return fails


def guess_page_count(data: bytes) -> int:
    return len(data) // PAGE_SIZE


def summarize_byte_shape(data: bytes) -> dict[str, int | bool]:
    pages = guess_page_count(data)
    return {
        "byte_size": len(data),
        "page_count": pages,
        "remainder": len(data) % PAGE_SIZE,
        "magic_ok": all_pages_magic_ok(data) if pages else False,
        "magic_failures": count_magic_failures(data),
    }


# 实验室教案：常见畸形形态短语（ ingest 侧展示用 ）
_PATTERN_NOTES: list[str] = [
    "魔数撕裂：页首少于四字节或首四字节非 WSEG",
    "长度撒谎：TLV 长度域指向页脚之外",
    "CRC 翻转：单比特翻转导致页脚不匹配",
    "双页脚：同序出现两枚 CRC 区域痕迹",
    "epoch 回绕：时间戳突然变小但段号仍前进",
    "类型未登：记录类型字节未出现在登记表",
    "双头争用：两枚页头声明同一 LSN",
    "载荷空洞：游标推进出现未声明零区",
    "压缩撒谎：压缩位置位但载荷为明文",
    "分片错位：段元数据 shard 与卷册不一致",
    "重放超窗：重做序号落在检查点窗外",
    "槽位争用：双提交占据同一槽",
    "日志半刷：半写页却标已刷盘",
    "配额假绿：卷容量超限仍显示可投喂",
    "混读隔离：隔离卷页被只读接口与正式卷拼接展示",
]


def pattern_note(index: int) -> str:
    return _PATTERN_NOTES[index % len(_PATTERN_NOTES)]


def all_pattern_notes() -> list[str]:
    return list(_PATTERN_NOTES)