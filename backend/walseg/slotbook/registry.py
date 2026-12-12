"""按页型表发现切口（与文件名扫描无关）。"""

from __future__ import annotations

from importlib import import_module

PAGE_FAULT_TABLE: dict[int, str] = {
    0xa1: 'torn_magic',
    0xa2: 'len_past_page',
    0xa3: 'crc_flip',
    0xa4: 'double_footer',
    0xa5: 'epoch_rewind',
    0xa6: 'type_unreg',
    0xa7: 'dual_header',
    0xa8: 'payload_hole',
    0xa9: 'compress_lie',
    0xaa: 'shard_mismatch',
    0xab: 'replay_window',
    0xac: 'slot_race',
    0xad: 'journal_half',
    0xae: 'quota_green',
    0xaf: 'mix_read_quarantine',
}


def discover_faults() -> list[dict]:
    """遍历页型表，动态导入 fault 模块。"""
    rows: list[dict] = []
    for page_type, slug in sorted(PAGE_FAULT_TABLE.items()):
        module = import_module(f"walseg.slotbook.faults.{slug}")
        rows.append(
            {
                "cut_id": int(module.CUT_ID),
                "page_type": int(module.PAGE_TYPE),
                "slug": str(module.SLUG),
                "title": str(module.TITLE),
                "symptom": str(module.SYMPTOM),
                "h3_axis": str(module.H3_AXIS),
                "wired": bool(module.wired()),
            }
        )
    rows.sort(key=lambda item: item['cut_id'])
    return rows
