"""投喂前软校验（不替代页编解码）。"""

from __future__ import annotations

from walseg.wal.constants import PAGE_SIZE


def validate_byte_length(data: bytes) -> tuple[bool, str]:
    if len(data) == 0:
        return False, "空载荷"
    if len(data) % PAGE_SIZE != 0:
        return False, f"字节数 {len(data)} 不是 {PAGE_SIZE} 的整数倍"
    return True, ""


def validate_quota(used_pages: int, quota_pages: int, incoming_pages: int) -> tuple[bool, str]:
    if used_pages + incoming_pages > quota_pages:
        return False, "段卷配额将超限"
    return True, ""


def validate_source_name(name: str) -> tuple[bool, str]:
    cleaned = name.strip()
    if not cleaned:
        return False, "源名不能为空"
    if len(cleaned) > 120:
        return False, "源名过长"
    forbidden = ["..", "\\", "/", "\0"]
    for token in forbidden:
        if token in cleaned:
            return False, "源名含非法片段"
    return True, cleaned
