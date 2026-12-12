"""实验室帮助摘要（中文）。"""

from __future__ import annotations

HELP_SECTIONS: list[dict[str, str]] = [
    {"id": "login", "title": "值班登录", "body": "使用种子账号进入段实验室，会话保存在 Cookie。"},
    {"id": "page", "title": "定长页", "body": "所有段文件以 512 字节为寻址粒度，页脚 CRC 覆盖页体。"},
    {"id": "tlv", "title": "TLV 记录", "body": "类型一字节、长度两字小端、随后为载荷，不得穿出页界。"},
    {"id": "ingest", "title": "字节投喂", "body": "上传原始段字节，好页入账、坏页进入隔离廊并记作业行。"},
    {"id": "journal", "title": "回放日志", "body": "检查点、切段、投喂动作按 LSN 序追加到 journal 表。"},
    {"id": "slotbook", "title": "页型故障表", "body": "十五个切口以页型登记表发现，切口 12 slot_race 已接线。"},
    {"id": "quota", "title": "段卷配额", "body": "used_pages 随正式槽页递增，超限拒投。"},
    {"id": "quarantine", "title": "隔离廊", "body": "畸形页保留 error_code 与十六进制片段供对照。"},
    {"id": "slot_race", "title": "同页槽并发", "body": "同页槽双工抢写口径为先到先占，后到帧硬拒且不留草稿。"},
    {"id": "decode", "title": "解码预览", "body": "不上账，仅扫页展示 TLV 与错误码。"},
    {"id": "compose", "title": "容器交付", "body": "单服务 FastAPI 托管静态前端与 SQLite 卷。"},
]

for _n in range(1, 21):
    HELP_SECTIONS.append(
        {
            "id": f"faq_{_n:02d}",
            "title": f"值班问答 {_n}",
            "body": f"第 {_n} 条：先扫页预览再投喂，可少走隔离返工；畸形须在解码层见码后再改。",
        }
    )


def help_topics() -> list[str]:
    return [row["id"] for row in HELP_SECTIONS]


def help_for(topic: str) -> dict[str, str] | None:
    for row in HELP_SECTIONS:
        if row["id"] == topic:
            return row
    return None


def help_bundle() -> list[dict[str, str]]:
    return list(HELP_SECTIONS)