"""十五切口与页型对照长表（实验室文案，非接线逻辑）。"""

from __future__ import annotations

CUT_NARRATIVES: list[dict[str, str | int]] = []

_SLUGS = [
    "torn_magic",
    "len_past_page",
    "crc_flip",
    "double_footer",
    "epoch_rewind",
    "type_unreg",
    "dual_header",
    "payload_hole",
    "compress_lie",
    "shard_mismatch",
    "replay_window",
    "slot_race",
    "journal_half",
    "quota_green",
    "mix_read_quarantine",
]

for idx, slug in enumerate(_SLUGS, start=1):
    for line in range(10):
        CUT_NARRATIVES.append(
            {
                "cut_id": idx,
                "slug": slug,
                "line": line,
                "text": f"{slug} 说明 {line}：页式 WAL 畸形须在解码面曝光后再谈升格",
            }
        )


def narrative_for(slug: str) -> list[dict[str, str | int]]:
    return [row for row in CUT_NARRATIVES if row["slug"] == slug]


def all_slugs() -> list[str]:
    return list(_SLUGS)