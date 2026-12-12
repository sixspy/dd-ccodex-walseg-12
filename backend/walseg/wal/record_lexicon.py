"""TLV 记录类型与实验室示例载荷词典。"""

from __future__ import annotations

# 每条示例包含人类可读标签与十六进制预览，供解码页与测试夹具引用。
LEXICON: dict[int, list[dict[str, str]]] = {}


def _add(rtype: int, tag: str, hex_preview: str, note: str) -> None:
    LEXICON.setdefault(rtype, []).append(
        {"tag": tag, "hex_preview": hex_preview, "note": note}
    )


for i in range(16):
    _add(
        0x10,
        f"insert_demo_{i:02d}",
        f"74626c5f{i:02x}".ljust(16, "0"),
        f"演示插入行样本 {i}，表名片段须以 NUL 结束",
    )
for i in range(16):
    _add(
        0x11,
        f"update_demo_{i:02d}",
        f"7570645f{i:02d}".ljust(16, "0"),
        f"演示更新行样本 {i}，须携带旧值指纹",
    )
for i in range(12):
    _add(
        0x12,
        f"delete_demo_{i:02d}",
        f"64656c5f{i:02d}".ljust(16, "0"),
        f"演示删除墓碑 {i}",
    )
for i in range(12):
    _add(
        0x20,
        f"ckpt_demo_{i:02d}",
        f"636b70745f{i:02d}".ljust(12, "0"),
        f"检查点样本 {i}，重做 LSN 须单调",
    )
for i in range(10):
    _add(
        0x30,
        f"switch_demo_{i:02d}",
        f"7365675f{i:02d}".ljust(12, "0"),
        f"切段样本 {i}",
    )
for i in range(8):
    _add(
        0x40,
        f"trunc_demo_{i:02d}",
        f"7472756e{i:02d}".ljust(12, "0"),
        f"截断提示 {i}，只读",
    )


def samples_for(rtype: int) -> list[dict[str, str]]:
    return list(LEXICON.get(rtype, []))


def all_tags() -> list[str]:
    tags: list[str] = []
    for rows in LEXICON.values():
        for row in rows:
            tags.append(row["tag"])
    return tags


def lookup_tag(tag: str) -> dict[str, str] | None:
    for rows in LEXICON.values():
        for row in rows:
            if row["tag"] == tag:
                return row
    return None


def lexicon_stats() -> dict[str, int]:
    return {
        "types": len(LEXICON),
        "samples": sum(len(v) for v in LEXICON.values()),
    }


def export_flat() -> list[dict[str, str | int]]:
    flat: list[dict[str, str | int]] = []
    for rtype, rows in sorted(LEXICON.items()):
        for row in rows:
            flat.append({"rtype": rtype, **row})
    return flat