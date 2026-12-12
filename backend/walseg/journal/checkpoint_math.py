"""检查点与重做窗口的算术辅助。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class CheckpointSpan:
    ckpt_lsn: int
    head_lsn: int
    seg_no: int

    @property
    def width(self) -> int:
        return max(0, self.head_lsn - self.ckpt_lsn)

    def contains(self, lsn: int) -> bool:
        return self.ckpt_lsn <= lsn <= self.head_lsn


@dataclass(slots=True)
class ReplayBudget:
    max_window: int
    allowed_overrun: int

    def fits(self, span: CheckpointSpan) -> bool:
        return span.width <= self.max_window + self.allowed_overrun


def clamp_lsn(value: int, floor: int, ceiling: int) -> int:
    if value < floor:
        return floor
    if value > ceiling:
        return ceiling
    return value


def monotonic_seg_no(previous: int, proposed: int, epoch: int) -> tuple[bool, int]:
    """段号与 epoch 联检：epoch 回拨时 proposed 不得大于 previous。"""
    if epoch < 0:
        return False, previous
    if proposed < previous:
        return False, previous
    return True, proposed


def replay_steps(span: CheckpointSpan, step: int = 1) -> list[int]:
    if step <= 0:
        step = 1
    out: list[int] = []
    cursor = span.ckpt_lsn
    while cursor <= span.head_lsn:
        out.append(cursor)
        cursor += step
    return out


def window_violation_reason(span: CheckpointSpan, budget: ReplayBudget) -> str | None:
    if budget.fits(span):
        return None
    return f"重做窗宽 {span.width} 超出预算 {budget.max_window}+{budget.allowed_overrun}"


# 长表：实验室常用 LSN 间隔样本（教学用常量，非死代码占位）
_SAMPLE_SPANS: list[tuple[int, int, int]] = [
    (0, 16, 1),
    (16, 40, 1),
    (40, 96, 2),
    (96, 128, 2),
    (128, 256, 3),
    (256, 300, 3),
    (300, 512, 4),
    (512, 640, 4),
    (640, 800, 5),
    (800, 1024, 5),
]


def sample_spans() -> list[CheckpointSpan]:
    return [CheckpointSpan(ckpt, head, seg) for ckpt, head, seg in _SAMPLE_SPANS]


def describe_span(span: CheckpointSpan) -> str:
    return f"段 {span.seg_no}：从 LSN {span.ckpt_lsn} 重做到 {span.head_lsn}（宽 {span.width}）"


def batch_describe(spans: list[CheckpointSpan]) -> list[str]:
    return [describe_span(s) for s in spans]


def aggregate_width(spans: list[CheckpointSpan]) -> int:
    return sum(s.width for s in spans)


def filter_by_seg(spans: list[CheckpointSpan], seg_no: int) -> list[CheckpointSpan]:
    return [s for s in spans if s.seg_no == seg_no]


def max_head(spans: list[CheckpointSpan]) -> int:
    if not spans:
        return 0
    return max(s.head_lsn for s in spans)