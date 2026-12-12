"""切口 05 · 页型 0xa5。"""

CUT_ID = 5
PAGE_TYPE = 0xa5
SLUG = 'epoch_rewind'
TITLE = '时间戳回绕当新段'
SYMPTOM = 'epoch 回拨仍递增段号'
H3_AXIS = "拒页 vs 隔离页卷"


def wired() -> bool:
    return False
