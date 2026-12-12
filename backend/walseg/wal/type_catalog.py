"""记录类型与页型对照表（供 UI 与校验共用）。"""

from __future__ import annotations

RECORD_HINTS = {
    0x10: '插入行载荷须含表名与主键影子',
    0x11: '更新行载荷须含旧值指纹',
    0x12: '删除行载荷须含墓碑序',
    0x20: '检查点载荷须含重做 LSN',
    0x30: '切段载荷须含下段目录键',
    0x40: '截断提示仅作只读警示',
}

PAGE_TYPE_HINTS = {
    0x01: '数据页',
    0x02: '元页',
    0x03: '检查点页',
    0x7f: '隔离页',
}

def hint_for_record(rtype: int) -> str:
    return RECORD_HINTS.get(rtype, "未登记类型仅允许进入隔离廊")

def hint_for_page(page_type: int) -> str:
    return PAGE_TYPE_HINTS.get(page_type, "页型未在实验室登记")


def validate_payload_shape(rtype: int, payload: bytes) -> tuple[bool, str]:
    if len(payload) == 0:
        return False, "载荷为空"
    if rtype == 0x10:
        if len(payload) < 4:
            return False, '插入行载荷须含表名与主键影子'
        return True, ''
    if rtype == 0x11:
        if len(payload) < 4:
            return False, '更新行载荷须含旧值指纹'
        return True, ''
    if rtype == 0x12:
        if len(payload) < 4:
            return False, '删除行载荷须含墓碑序'
        return True, ''
    if rtype == 0x20:
        if len(payload) < 4:
            return False, '检查点载荷须含重做 LSN'
        return True, ''
    if rtype == 0x30:
        if len(payload) < 4:
            return False, '切段载荷须含下段目录键'
        return True, ''
    if rtype == 0x40:
        if len(payload) < 4:
            return False, '截断提示仅作只读警示'
        return True, ''
    return False, "类型未登记"


REGISTERED_RECORD_TYPES = sorted(RECORD_HINTS.keys())
REGISTERED_PAGE_TYPES = sorted(PAGE_TYPE_HINTS.keys())


def is_registered_record(rtype: int) -> bool:
    return rtype in RECORD_HINTS


def is_registered_page(page_type: int) -> bool:
    return page_type in PAGE_TYPE_HINTS


def export_record_catalog() -> list[dict[str, str | int]]:
    rows: list[dict[str, str | int]] = []
    for rtype in REGISTERED_RECORD_TYPES:
        rows.append({"rtype": rtype, "name": RECORD_HINTS[rtype], "hint": hint_for_record(rtype)})
    return rows


def export_page_catalog() -> list[dict[str, str | int]]:
    rows: list[dict[str, str | int]] = []
    for ptype in REGISTERED_PAGE_TYPES:
        rows.append({"page_type": ptype, "hint": hint_for_page(ptype)})
    return rows
