"""切口 07 · 页型 0xa7。"""

CUT_ID = 7
PAGE_TYPE = 0xa7
SLUG = 'dual_header'
TITLE = '双头争用同 LSN'
SYMPTOM = '两枚页头占据同一 LSN 槽'
H3_AXIS = "拒页 vs 隔离页卷"


def wired() -> bool:
    return False
