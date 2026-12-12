"""切口 10 · 页型 0xaa。"""

CUT_ID = 10
PAGE_TYPE = 0xaa
SLUG = 'shard_mismatch'
TITLE = '分片键与目录不一致'
SYMPTOM = '分片号与目录行错位仍入卷'
H3_AXIS = "拒页 vs 隔离页卷"


def wired() -> bool:
    return False
