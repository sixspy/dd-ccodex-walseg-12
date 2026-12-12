"""投喂作业可读报告拼装。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from walseg.wal.page_inspector import phrase_for


@dataclass(slots=True)
class PageVerdictLine:
    page_index: int
    verdict: str
    error_code: str | None
    lsn: int | None
    record_count: int


def parse_preview_json(raw: str) -> list[dict[str, Any]]:
    try:
        data = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    if isinstance(data, list):
        return data
    return []


def summarize_job_pages(pages: list[dict[str, Any]]) -> list[PageVerdictLine]:
    lines: list[PageVerdictLine] = []
    for row in pages:
        preview = parse_preview_json(str(row.get("preview_json", "[]")))
        lines.append(
            PageVerdictLine(
                page_index=int(row.get("page_index", 0)),
                verdict=str(row.get("verdict", "")),
                error_code=row.get("error_code"),
                lsn=row.get("lsn"),
                record_count=len(preview),
            )
        )
    return lines


def build_job_narrative(job: dict[str, Any]) -> dict[str, Any]:
    pages = job.get("pages") or []
    verdict_lines = summarize_job_pages(pages)
    accept = sum(1 for line in verdict_lines if line.verdict == "accept")
    reject = sum(1 for line in verdict_lines if line.verdict == "reject")
    codes: dict[str, int] = {}
    for line in verdict_lines:
        if line.error_code:
            codes[line.error_code] = codes.get(line.error_code, 0) + 1
    tips: list[str] = []
    for code, count in sorted(codes.items()):
        tips.append(f"{code} ×{count}：{phrase_for(code)}")
    return {
        "job_key": job.get("job_key"),
        "state": job.get("state"),
        "source_name": job.get("source_name"),
        "accept_pages": accept,
        "reject_pages": reject,
        "error_breakdown": codes,
        "operator_tips": tips,
        "page_lines": [
            {
                "page_index": line.page_index,
                "verdict": line.verdict,
                "error_code": line.error_code,
                "lsn": line.lsn,
                "record_count": line.record_count,
            }
            for line in verdict_lines
        ],
    }


def merge_volume_stats(jobs: list[dict[str, Any]]) -> dict[str, int]:
    total_good = 0
    total_bad = 0
    for job in jobs:
        total_good += int(job.get("good_pages") or 0)
        total_bad += int(job.get("bad_pages") or 0)
    return {"good_pages": total_good, "bad_pages": total_bad, "job_count": len(jobs)}


# 以下长篇提示表用于值班手册内嵌展示，属于业务源码的一部分。
_OPERATOR_PLAYBOOK: list[str] = [
    "投喂前确认段文件字节数为 512 的整数倍",
    "开启严检 CRC 时任何单页翻转均进入隔离廊",
    "关闭严检仅用于实验室对照，不得用于正式升格",
    "同一源名重复投喂会覆盖段文件元数据但保留作业历史",
    "坏页计数不为零时段状态记为 mixed 而非 formal",
    "VOL 配额将随好页数递增，超限会被上传接口拒绝",
    "隔离样本可在解码页对照页型故障登记表",
    "journal 中 ingest 行摘要含 good/total 便于回放审计",
    "种子段仅占演示卷，勿与生产卷混拷",
    "双页样本来自 fixtures/pages 目录便于 pytest 对照",
]


def playbook_lines() -> list[str]:
    return list(_OPERATOR_PLAYBOOK)


def playbook_paragraph(index: int) -> str:
    if not _OPERATOR_PLAYBOOK:
        return ""
    return _OPERATOR_PLAYBOOK[index % len(_OPERATOR_PLAYBOOK)]


def extended_playbook() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for idx, line in enumerate(_OPERATOR_PLAYBOOK):
        rows.append({"idx": str(idx), "text": line, "topic": _topic_for_idx(idx)})
    return rows


def _topic_for_idx(idx: int) -> str:
    topics = ["投喂", "CRC", "实验室", "重复源", "状态", "配额", "隔离", "日志", "种子", "夹具"]
    return topics[idx % len(topics)]