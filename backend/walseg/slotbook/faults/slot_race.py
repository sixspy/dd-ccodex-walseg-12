"""切口 12 · 页型 0xac。"""

CUT_ID = 12
PAGE_TYPE = 0xac
SLUG = 'slot_race'
TITLE = '双工同时提交同槽'
SYMPTOM = '同槽双提交均写入正式'
H3_AXIS = "拒页 vs 隔离页卷"


def wired() -> bool:
    return False
