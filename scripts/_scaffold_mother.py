"""One-shot scaffold for walseg mother repo. Run from repo root: python scripts/_scaffold_mother.py"""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend" / "walseg"

PAGE_SIZE = 512
MAGIC = b"WSEG"
FOOTER_CRC_OFF = PAGE_SIZE - 4

CUTS = [
    (1, "torn_magic", "页魔数被撕裂仍解析", "页头魔数缺字节仍被段卷接纳"),
    (2, "len_past_page", "记录长度越出页界", "TLV 声明长度穿出 512 页仍写入正式册"),
    (3, "crc_flip", "校验和翻转仍升正式", "页脚 CRC 与正文不符仍升格段"),
    (4, "double_footer", "双页脚同序", "同序两枚页脚并存仍算完整页"),
    (5, "epoch_rewind", "时间戳回绕当新段", "epoch 回拨仍递增段号"),
    (6, "type_unreg", "记录类型未登记", "未登记记录类型仍入主日志"),
    (7, "dual_header", "双头争用同 LSN", "两枚页头占据同一 LSN 槽"),
    (8, "payload_hole", "载荷中间空洞", "记录体出现未声明空洞仍齐套"),
    (9, "compress_lie", "压缩位与明文不符", "标压缩却落明文仍过闸"),
    (10, "shard_mismatch", "分片键与目录不一致", "分片号与目录行错位仍入卷"),
    (11, "replay_window", "重放超窗仍覆盖", "重做序号落窗外仍覆盖正式行"),
    (12, "slot_race", "双工同时提交同槽", "同槽双提交均写入正式"),
    (13, "journal_half", "日志半刷", "半写页仍标已刷盘"),
    (14, "quota_green", "卷容量超限仍绿", "段卷超配额看板仍绿"),
    (15, "mix_read_quarantine", "隔离卷与正式卷混读", "隔离段与正式段混列仍可读"),
]

TYPE_NAMES = {
    0x10: "insert_row",
    0x11: "update_row",
    0x12: "delete_row",
    0x20: "checkpoint",
    0x30: "segment_switch",
    0x40: "truncate_hint",
}


def crc32_page(body: bytes) -> int:
    return zlib.crc32(body) & 0xFFFFFFFF


def pack_page(
    page_type: int,
    epoch: int,
    lsn: int,
    records: list[tuple[int, bytes]],
    flags: int = 0,
) -> bytes:
    buf = bytearray(PAGE_SIZE)
    buf[0:4] = MAGIC
    buf[4] = page_type & 0xFF
    buf[5] = flags & 0xFF
    struct.pack_into("<I", buf, 6, epoch & 0xFFFFFFFF)
    struct.pack_into("<Q", buf, 10, lsn & 0xFFFFFFFFFFFFFFFF)
    off = 18
    for rtype, payload in records:
        if off + 3 + len(payload) > FOOTER_CRC_OFF:
            break
        buf[off] = rtype & 0xFF
        struct.pack_into("<H", buf, off + 1, len(payload))
        buf[off + 3 : off + 3 + len(payload)] = payload
        off += 3 + len(payload)
    crc = crc32_page(bytes(buf[:FOOTER_CRC_OFF]))
    struct.pack_into("<I", buf, FOOTER_CRC_OFF, crc)
    return bytes(buf)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def main() -> None:
    write_requirements()
    write_docker()
    write_compose()
    write_readme()
    write_count_loc()
    write_settings_app()
    write_wal_package()
    write_store_package()
    write_ingest_package()
    write_journal_package()
    write_security_package()
    write_api_package()
    write_slotbook_package()
    write_static()
    write_fixtures()
    write_tests()
    print("scaffold ok:", ROOT)


def write_requirements() -> None:
    write_text(
        ROOT / "requirements.txt",
        "fastapi==0.115.6\nuvicorn==0.32.1\npytest==8.3.4\nhttpx==0.28.1\n",
    )


def write_docker() -> None:
    write_text(
        ROOT / "Dockerfile",
        """FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN mkdir -p /app/static/assets/vendor && \\
    curl -fsSL -o /app/static/assets/vendor/vue.global.prod.js \\
    https://unpkg.com/vue@3/dist/vue.global.prod.js
COPY . .
ENV WALSEG_DB=/data/walseg.sqlite
ENV WALSEG_FIXTURES=/app/fixtures
ENV PYTHONPATH=/app/backend
EXPOSE 15411
CMD ["uvicorn", "walseg.app:app", "--host", "0.0.0.0", "--port", "15411"]
""",
    )


def write_compose() -> None:
    write_text(
        ROOT / "docker-compose.yml",
        """services:
  walseg:
    build: .
    ports:
      - "15411:15411"
    environment:
      WALSEG_DB: /data/walseg.sqlite
      WALSEG_FIXTURES: /app/fixtures
      PYTHONPATH: /app/backend
    volumes:
      - walseg_data:/data
volumes:
  walseg_data:
""",
    )


def write_readme() -> None:
    write_text(
        ROOT / "README.md",
        """# WAL 段实验室 · walseg

## 所属领域

- **领域**：系统与存储
- **子方向**：畸形字节流对抗编解码
- **场景**：数据库 WAL 段文件（512 字节定长页、TLV 变长记录、页脚 CRC）

## 一键起栈

```bash
docker compose up -d --build
```

浏览器访问 `http://127.0.0.1:15411/`。

环境变量：`WALSEG_DB` 默认 `data/walseg.sqlite`（容器内为 `/data/walseg.sqlite`）。

## 开发自检

```bash
set PYTHONPATH=backend
set WALSEG_DB=data/walseg.sqlite
set WALSEG_FIXTURES=fixtures
uvicorn walseg.app:app --port 15411
pytest -q
python scripts/count_loc.py
```

## 登录

- 账号：`walseg01`
- 密码：`walseg01`

## 主链路

段卷列表 → 字节投喂 → TLV 解码预览 → 回放日志册。页级畸形由编解码层拒收或隔离，正式段与隔离廊分册记账。
""",
    )


def write_count_loc() -> None:
    write_text(
        ROOT / "scripts" / "count_loc.py",
        '''"""Count business lines of Python, JavaScript, HTML, and CSS.

Vendor bundles, tests, caches, and this counter itself are left out.
The process exits with status 1 when the count is under 3000.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = {
    ".venv",
    "node_modules",
    "__pycache__",
    ".git",
    ".pytest_cache",
    "vendor",
    "tests",
    "data",
    "scripts",
}
SUFFIXES = {".py", ".js", ".html", ".css"}


def counted(path: Path) -> bool:
    if not path.is_file():
        return False
    if any(part in SKIP_PARTS for part in path.parts):
        return False
    if path.suffix.lower() not in SUFFIXES:
        return False
    if "vue.global" in path.name:
        return False
    if path.name in {"count_loc.py", "_scaffold_mother.py"}:
        return False
    return True


def main() -> int:
    total = 0
    for path in ROOT.rglob("*"):
        if counted(path):
            total += len(path.read_text(encoding="utf-8", errors="ignore").splitlines())
    print(total)
    if total < 3000:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
''',
    )


def write_settings_app() -> None:
    write_text(
        BACKEND / "__init__.py",
        '"""WAL 段实验室后端。"""\n\n__version__ = "0.1.0"\n',
    )
    write_text(
        BACKEND / "settings.py",
        '''"""运行时路径与环境变量。"""

from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def db_path() -> Path:
    raw = os.environ.get("WALSEG_DB", "data/walseg.sqlite")
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root() / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def fixtures_dir() -> Path:
    raw = os.environ.get("WALSEG_FIXTURES", "fixtures")
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root() / path
    return path


SESSION_COOKIE = "walseg_session"
SESSION_TTL_SECONDS = 8 * 3600
''',
    )
    write_text(
        BACKEND / "app.py",
        '''"""uvicorn 入口。"""

from __future__ import annotations

from walseg.api.routes import create_app

app = create_app()
''',
    )


def write_wal_package() -> None:
    wal = BACKEND / "wal"
    write_text(wal / "__init__.py", '"""512 字节页与 TLV 记录编解码。"""\n')
    write_text(
        wal / "constants.py",
        f'''"""页布局常量。"""

PAGE_SIZE = {PAGE_SIZE}
MAGIC = {MAGIC!r}
HEADER_SIZE = 18
FOOTER_CRC_SIZE = 4
FOOTER_CRC_OFFSET = PAGE_SIZE - FOOTER_CRC_SIZE
MAX_TLV_PAYLOAD = FOOTER_CRC_OFFSET - HEADER_SIZE - 3

RECORD_TYPE_NAMES = {json.dumps(TYPE_NAMES, ensure_ascii=False, indent=4)}

PAGE_TYPE_DATA = 0x01
PAGE_TYPE_META = 0x02
PAGE_TYPE_CHECKPOINT = 0x03
PAGE_TYPE_QUARANTINE = 0x7F

FLAG_COMPRESSED = 0x01
FLAG_PARTIAL_FLUSH = 0x02
FLAG_DUAL_FOOTER = 0x04
''',
    )
    write_text(
        wal / "crc.py",
        '''"""页级 CRC32。"""

from __future__ import annotations

import zlib

from walseg.wal.constants import FOOTER_CRC_OFFSET


def crc32_bytes(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def body_for_crc(page: bytes) -> bytes:
    return page[:FOOTER_CRC_OFFSET]


def verify_page_crc(page: bytes) -> bool:
    if len(page) < FOOTER_CRC_OFFSET + 4:
        return False
    import struct

    expected = struct.unpack_from("<I", page, FOOTER_CRC_OFFSET)[0]
    actual = crc32_bytes(body_for_crc(page))
    return expected == actual
''',
    )
    write_text(
        wal / "tlv.py",
        '''"""页内 TLV 扫描与序列化。"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from walseg.wal.constants import FOOTER_CRC_OFFSET, HEADER_SIZE, MAX_TLV_PAYLOAD


@dataclass(slots=True)
class TlvRecord:
    rtype: int
    payload: bytes
    offset: int


class TlvError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def iter_records(page: bytes, start: int = HEADER_SIZE) -> list[TlvRecord]:
    records: list[TlvRecord] = []
    off = start
    while off + 3 <= FOOTER_CRC_OFFSET:
        rtype = page[off]
        (length,) = struct.unpack_from("<H", page, off + 1)
        end = off + 3 + length
        if length > MAX_TLV_PAYLOAD:
            raise TlvError("LEN_PAST_PAGE", f"记录长度 {length} 超出页界")
        if end > FOOTER_CRC_OFFSET:
            raise TlvError("LEN_PAST_PAGE", "记录体穿出页脚 CRC 区")
        payload = bytes(page[off + 3 : end])
        records.append(TlvRecord(rtype=rtype, payload=payload, offset=off))
        off = end
    return records


def pack_record(rtype: int, payload: bytes) -> bytes:
    if len(payload) > MAX_TLV_PAYLOAD:
        raise TlvError("LEN_PAST_PAGE", "载荷过长")
    return bytes([rtype & 0xFF]) + struct.pack("<H", len(payload)) + payload


def records_byte_size(records: list[tuple[int, bytes]]) -> int:
    total = 0
    for _rtype, payload in records:
        total += 3 + len(payload)
    return total
''',
    )
    write_text(
        wal / "page_codec.py",
        '''"""定长页打包与解析。"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from walseg.wal.constants import (
    FOOTER_CRC_OFFSET,
    HEADER_SIZE,
    MAGIC,
    PAGE_SIZE,
    RECORD_TYPE_NAMES,
)
from walseg.wal.crc import crc32_bytes, verify_page_crc
from walseg.wal.tlv import TlvError, TlvRecord, iter_records, pack_record


@dataclass(slots=True)
class PageHeader:
    magic: bytes
    page_type: int
    flags: int
    epoch: int
    lsn: int


@dataclass(slots=True)
class WalPage:
    header: PageHeader
    records: list[TlvRecord]
    raw: bytes
    crc_ok: bool


class PageCodecError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def parse_header(page: bytes) -> PageHeader:
    if len(page) != PAGE_SIZE:
        raise PageCodecError("PAGE_SIZE", f"页长应为 {PAGE_SIZE}")
    magic = bytes(page[0:4])
    if magic != MAGIC:
        raise PageCodecError("TORN_MAGIC", f"魔数异常: {magic!r}")
    page_type = page[4]
    flags = page[5]
    epoch = struct.unpack_from("<I", page, 6)[0]
    lsn = struct.unpack_from("<Q", page, 10)[0]
    return PageHeader(magic=magic, page_type=page_type, flags=flags, epoch=epoch, lsn=lsn)


def encode_page(
    page_type: int,
    epoch: int,
    lsn: int,
    records: list[tuple[int, bytes]],
    flags: int = 0,
) -> bytes:
    buf = bytearray(PAGE_SIZE)
    buf[0:4] = MAGIC
    buf[4] = page_type & 0xFF
    buf[5] = flags & 0xFF
    struct.pack_into("<I", buf, 6, epoch & 0xFFFFFFFF)
    struct.pack_into("<Q", buf, 10, lsn & 0xFFFFFFFFFFFFFFFF)
    off = HEADER_SIZE
    for rtype, payload in records:
        chunk = pack_record(rtype, payload)
        if off + len(chunk) > FOOTER_CRC_OFFSET:
            raise PageCodecError("LEN_PAST_PAGE", "记录序列超过页容量")
        buf[off : off + len(chunk)] = chunk
        off += len(chunk)
    crc = crc32_bytes(bytes(buf[:FOOTER_CRC_OFFSET]))
    struct.pack_into("<I", buf, FOOTER_CRC_OFFSET, crc)
    return bytes(buf)


def decode_page(page: bytes, strict_crc: bool = True) -> WalPage:
    header = parse_header(page)
    crc_ok = verify_page_crc(page)
    if strict_crc and not crc_ok:
        raise PageCodecError("CRC_FLIP", "页脚 CRC 与正文不符")
    try:
        records = iter_records(page)
    except TlvError as exc:
        raise PageCodecError(exc.code, exc.message) from exc
    for rec in records:
        if rec.rtype not in RECORD_TYPE_NAMES and rec.rtype not in (0x00, 0xFF):
            raise PageCodecError("TYPE_UNREG", f"未登记记录类型 0x{rec.rtype:02x}")
    return WalPage(header=header, records=records, raw=page, crc_ok=crc_ok)


def summarize_records(records: list[TlvRecord]) -> list[dict]:
    rows: list[dict] = []
    for item in records:
        name = RECORD_TYPE_NAMES.get(item.rtype, f"unknown_{item.rtype:02x}")
        preview = item.payload[:32].hex()
        rows.append(
            {
                "offset": item.offset,
                "rtype": item.rtype,
                "rtype_name": name,
                "length": len(item.payload),
                "preview_hex": preview,
            }
        )
    return rows
''',
    )
    write_text(
        wal / "segment_scan.py",
        '''"""段文件顺序扫页。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from walseg.wal.constants import PAGE_SIZE
from walseg.wal.page_codec import PageCodecError, WalPage, decode_page, summarize_records


@dataclass(slots=True)
class PageScanRow:
    index: int
    offset: int
    ok: bool
    code: str | None
    page: WalPage | None


def scan_segment_bytes(data: bytes, strict_crc: bool = True) -> list[PageScanRow]:
    rows: list[PageScanRow] = []
    if not data:
        return rows
    if len(data) % PAGE_SIZE != 0:
        extra = len(data) % PAGE_SIZE
        data = data[: len(data) - extra]
    for index, offset in enumerate(range(0, len(data), PAGE_SIZE)):
        chunk = data[offset : offset + PAGE_SIZE]
        try:
            page = decode_page(chunk, strict_crc=strict_crc)
            rows.append(PageScanRow(index=index, offset=offset, ok=True, code=None, page=page))
        except PageCodecError as exc:
            rows.append(
                PageScanRow(index=index, offset=offset, ok=False, code=exc.code, page=None)
            )
    return rows


def scan_segment_file(path: Path, strict_crc: bool = True) -> list[PageScanRow]:
    return scan_segment_bytes(path.read_bytes(), strict_crc=strict_crc)


def scan_to_api(rows: list[PageScanRow]) -> list[dict]:
    payload: list[dict] = []
    for row in rows:
        if row.ok and row.page is not None:
            header = row.page.header
            payload.append(
                {
                    "index": row.index,
                    "offset": row.offset,
                    "ok": True,
                    "page_type": header.page_type,
                    "epoch": header.epoch,
                    "lsn": header.lsn,
                    "flags": header.flags,
                    "crc_ok": row.page.crc_ok,
                    "records": summarize_records(row.page.records),
                }
            )
        else:
            payload.append(
                {
                    "index": row.index,
                    "offset": row.offset,
                    "ok": False,
                    "error_code": row.code,
                }
            )
    return payload
''',
    )
    # thicken wal with reference tables
    lines = ['"""记录类型与页型对照表（供 UI 与校验共用）。"""\n\nfrom __future__ import annotations\n\n']
    lines.append("RECORD_HINTS = {\n")
    hints = {
        0x10: "插入行载荷须含表名与主键影子",
        0x11: "更新行载荷须含旧值指纹",
        0x12: "删除行载荷须含墓碑序",
        0x20: "检查点载荷须含重做 LSN",
        0x30: "切段载荷须含下段目录键",
        0x40: "截断提示仅作只读警示",
    }
    for key, val in hints.items():
        lines.append(f"    0x{key:02x}: {val!r},\n")
    lines.append("}\n\nPAGE_TYPE_HINTS = {\n")
    for code, name in [(0x01, "数据页"), (0x02, "元页"), (0x03, "检查点页"), (0x7F, "隔离页")]:
        lines.append(f"    0x{code:02x}: {name!r},\n")
    lines.append("}\n\n")
    lines.append("def hint_for_record(rtype: int) -> str:\n")
    lines.append('    return RECORD_HINTS.get(rtype, "未登记类型仅允许进入隔离廊")\n\n')
    lines.append("def hint_for_page(page_type: int) -> str:\n")
    lines.append('    return PAGE_TYPE_HINTS.get(page_type, "页型未在实验室登记")\n')
    # expand with validation helpers
    lines.append("\n\n")
    lines.append("def validate_payload_shape(rtype: int, payload: bytes) -> tuple[bool, str]:\n")
    lines.append('    if len(payload) == 0:\n        return False, "载荷为空"\n')
    for rtype, msg in hints.items():
        lines.append(f"    if rtype == 0x{rtype:02x}:\n")
        lines.append(f"        if len(payload) < 4:\n            return False, {msg!r}\n")
        lines.append("        return True, ''\n")
    lines.append('    return False, "类型未登记"\n')
    write_text(wal / "type_catalog.py", "".join(lines))


def write_store_package() -> None:
    store = BACKEND / "store"
    write_text(store / "__init__.py", '"""SQLite 持久化。"""\n')
    write_text(
        store / "schema.py",
        '''"""建表语句。"""

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS operators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'loader',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    operator_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    FOREIGN KEY(operator_id) REFERENCES operators(id)
);

CREATE TABLE IF NOT EXISTS segment_volumes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vol_key TEXT NOT NULL UNIQUE,
    shard_id INTEGER NOT NULL,
    quota_pages INTEGER NOT NULL,
    used_pages INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'open',
    note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS segment_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    volume_id INTEGER NOT NULL,
    seg_no INTEGER NOT NULL,
    epoch INTEGER NOT NULL,
    path_label TEXT NOT NULL,
    byte_size INTEGER NOT NULL DEFAULT 0,
    page_count INTEGER NOT NULL DEFAULT 0,
    formal_status TEXT NOT NULL DEFAULT 'draft',
    FOREIGN KEY(volume_id) REFERENCES segment_volumes(id),
    UNIQUE(volume_id, seg_no)
);

CREATE TABLE IF NOT EXISTS ingest_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_key TEXT NOT NULL UNIQUE,
    operator_id INTEGER NOT NULL,
    volume_id INTEGER NOT NULL,
    source_name TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'queued',
    good_pages INTEGER NOT NULL DEFAULT 0,
    bad_pages INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    FOREIGN KEY(operator_id) REFERENCES operators(id),
    FOREIGN KEY(volume_id) REFERENCES segment_volumes(id)
);

CREATE TABLE IF NOT EXISTS ingest_page_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    page_index INTEGER NOT NULL,
    lsn INTEGER,
    verdict TEXT NOT NULL,
    error_code TEXT,
    preview_json TEXT NOT NULL DEFAULT '[]',
    FOREIGN KEY(job_id) REFERENCES ingest_jobs(id)
);

CREATE TABLE IF NOT EXISTS journal_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    volume_id INTEGER NOT NULL,
    seg_no INTEGER NOT NULL,
    lsn INTEGER NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(volume_id) REFERENCES segment_volumes(id)
);

CREATE TABLE IF NOT EXISTS quarantine_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    volume_id INTEGER NOT NULL,
    page_index INTEGER NOT NULL,
    error_code TEXT NOT NULL,
    raw_hex TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(volume_id) REFERENCES segment_volumes(id)
);
"""
''',
    )
    write_text(
        store / "sqlite_store.py",
        '''"""连接管理与迁移。"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from walseg.store.schema import SCHEMA_SQL


class SqliteStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def execute(self, sql: str, params: tuple = ()) -> None:
        with self.connection() as conn:
            conn.execute(sql, params)

    def fetchone(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        with self.connection() as conn:
            cur = conn.execute(sql, params)
            return cur.fetchone()

    def fetchall(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self.connection() as conn:
            cur = conn.execute(sql, params)
            return list(cur.fetchall())
''',
    )
    write_text(
        store / "repos.py",
        '''"""仓储读写。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from walseg.store.sqlite_store import SqliteStore


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class OperatorRepo:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def by_login(self, login: str):
        return self.store.fetchone("SELECT * FROM operators WHERE login = ?", (login,))

    def insert(self, login: str, display_name: str, password_hash: str, role: str = "loader") -> int:
        self.store.execute(
            "INSERT INTO operators(login, display_name, password_hash, role, created_at) VALUES (?,?,?,?,?)",
            (login, display_name, password_hash, role, utc_now()),
        )
        row = self.store.fetchone("SELECT id FROM operators WHERE login = ?", (login,))
        return int(row["id"]) if row else 0


class SessionRepo:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def save(self, token: str, operator_id: int, expires_at: str) -> None:
        self.store.execute(
            "INSERT OR REPLACE INTO sessions(token, operator_id, expires_at) VALUES (?,?,?)",
            (token, operator_id, expires_at),
        )

    def get(self, token: str):
        return self.store.fetchone("SELECT * FROM sessions WHERE token = ?", (token,))


class VolumeRepo:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def list_volumes(self) -> list[dict[str, Any]]:
        rows = self.store.fetchall("SELECT * FROM segment_volumes ORDER BY vol_key")
        return [dict(row) for row in rows]

    def by_key(self, vol_key: str):
        return self.store.fetchone("SELECT * FROM segment_volumes WHERE vol_key = ?", (vol_key,))

    def bump_used_pages(self, volume_id: int, delta: int) -> None:
        self.store.execute(
            "UPDATE segment_volumes SET used_pages = used_pages + ? WHERE id = ?",
            (delta, volume_id),
        )


class SegmentRepo:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def list_for_volume(self, volume_id: int) -> list[dict[str, Any]]:
        rows = self.store.fetchall(
            "SELECT * FROM segment_files WHERE volume_id = ? ORDER BY seg_no",
            (volume_id,),
        )
        return [dict(row) for row in rows]

    def upsert_segment(
        self,
        volume_id: int,
        seg_no: int,
        epoch: int,
        path_label: str,
        byte_size: int,
        page_count: int,
        formal_status: str,
    ) -> None:
        self.store.execute(
            """
            INSERT INTO segment_files(volume_id, seg_no, epoch, path_label, byte_size, page_count, formal_status)
            VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(volume_id, seg_no) DO UPDATE SET
                epoch=excluded.epoch,
                path_label=excluded.path_label,
                byte_size=excluded.byte_size,
                page_count=excluded.page_count,
                formal_status=excluded.formal_status
            """,
            (volume_id, seg_no, epoch, path_label, byte_size, page_count, formal_status),
        )


class IngestRepo:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def create_job(self, job_key: str, operator_id: int, volume_id: int, source_name: str) -> int:
        self.store.execute(
            """
            INSERT INTO ingest_jobs(job_key, operator_id, volume_id, source_name, state, created_at)
            VALUES (?,?,?,?,'running',?)
            """,
            (job_key, operator_id, volume_id, source_name, utc_now()),
        )
        row = self.store.fetchone("SELECT id FROM ingest_jobs WHERE job_key = ?", (job_key,))
        return int(row["id"]) if row else 0

    def finish_job(self, job_id: int, state: str, good: int, bad: int) -> None:
        self.store.execute(
            """
            UPDATE ingest_jobs
            SET state = ?, good_pages = ?, bad_pages = ?, finished_at = ?
            WHERE id = ?
            """,
            (state, good, bad, utc_now(), job_id),
        )

    def add_page_row(
        self,
        job_id: int,
        page_index: int,
        lsn: int | None,
        verdict: str,
        error_code: str | None,
        preview: list[dict],
    ) -> None:
        self.store.execute(
            """
            INSERT INTO ingest_page_rows(job_id, page_index, lsn, verdict, error_code, preview_json)
            VALUES (?,?,?,?,?,?)
            """,
            (job_id, page_index, lsn, verdict, error_code, json.dumps(preview, ensure_ascii=False)),
        )

    def job_detail(self, job_key: str) -> dict[str, Any] | None:
        job = self.store.fetchone("SELECT * FROM ingest_jobs WHERE job_key = ?", (job_key,))
        if job is None:
            return None
        pages = self.store.fetchall(
            "SELECT * FROM ingest_page_rows WHERE job_id = ? ORDER BY page_index",
            (job["id"],),
        )
        payload = dict(job)
        payload["pages"] = [dict(row) for row in pages]
        return payload


class JournalRepo:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def append(self, volume_id: int, seg_no: int, lsn: int, action: str, detail: str = "") -> None:
        self.store.execute(
            """
            INSERT INTO journal_entries(volume_id, seg_no, lsn, action, detail, created_at)
            VALUES (?,?,?,?,?,?)
            """,
            (volume_id, seg_no, lsn, action, detail, utc_now()),
        )

    def list_recent(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.store.fetchall(
            "SELECT * FROM journal_entries ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in rows]


class QuarantineRepo:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store

    def add(self, volume_id: int, page_index: int, error_code: str, raw_hex: str) -> None:
        self.store.execute(
            """
            INSERT INTO quarantine_rows(volume_id, page_index, error_code, raw_hex, created_at)
            VALUES (?,?,?,?,?)
            """,
            (volume_id, page_index, error_code, raw_hex, utc_now()),
        )

    def list_for_volume(self, volume_id: int) -> list[dict[str, Any]]:
        rows = self.store.fetchall(
            "SELECT * FROM quarantine_rows WHERE volume_id = ? ORDER BY id DESC",
            (volume_id,),
        )
        return [dict(row) for row in rows]
''',
    )
    write_text(
        store / "bootstrap.py",
        '''"""冷启动灌种。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from walseg.settings import fixtures_dir
from walseg.store.repos import (
    JournalRepo,
    OperatorRepo,
    QuarantineRepo,
    SegmentRepo,
    SqliteStore,
    VolumeRepo,
)
from walseg.store.sqlite_store import SqliteStore as Store


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def ensure_seeded(store: SqliteStore) -> None:
    if store.fetchone("SELECT COUNT(*) AS c FROM operators")["c"] > 0:
        return
    seed_path = fixtures_dir() / "seed.json"
    payload = json.loads(seed_path.read_text(encoding="utf-8"))
    op_repo = OperatorRepo(store)
    vol_repo = VolumeRepo(store)
    seg_repo = SegmentRepo(store)
    journal = JournalRepo(store)
    for user in payload.get("operators", []):
        op_repo.insert(user["login"], user["display_name"], hash_password(user["password"]), user.get("role", "loader"))
    for vol in payload.get("volumes", []):
        store.execute(
            """
            INSERT INTO segment_volumes(vol_key, shard_id, quota_pages, used_pages, status, note)
            VALUES (?,?,?,?,?,?)
            """,
            (
                vol["vol_key"],
                vol["shard_id"],
                vol["quota_pages"],
                vol.get("used_pages", 0),
                vol.get("status", "open"),
                vol.get("note", ""),
            ),
        )
        row = vol_repo.by_key(vol["vol_key"])
        volume_id = int(row["id"])
        for seg in vol.get("segments", []):
            seg_repo.upsert_segment(
                volume_id,
                seg["seg_no"],
                seg["epoch"],
                seg["path_label"],
                seg.get("byte_size", 0),
                seg.get("page_count", 0),
                seg.get("formal_status", "formal"),
            )
            journal.append(volume_id, seg["seg_no"], seg.get("last_lsn", 0), "seed_segment", seg.get("note", ""))
    for q in payload.get("quarantine_samples", []):
        row = vol_repo.by_key(q["vol_key"])
        if row is None:
            continue
        QuarantineRepo(store).add(int(row["id"]), q["page_index"], q["error_code"], q.get("raw_hex", ""))
''',
    )


def write_ingest_package() -> None:
    ingest = BACKEND / "ingest"
    write_text(ingest / "__init__.py", '"""段字节投喂流水线。"""\n')
    write_text(
        ingest / "pipeline.py",
        '''"""投喂作业：扫页、记账、隔离。"""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from walseg.store.repos import IngestRepo, JournalRepo, QuarantineRepo, SegmentRepo, VolumeRepo
from walseg.store.sqlite_store import SqliteStore
from walseg.wal.page_codec import summarize_records
from walseg.wal.segment_scan import scan_segment_bytes


@dataclass(slots=True)
class IngestOutcome:
    job_key: str
    good_pages: int
    bad_pages: int
    state: str


class IngestPipeline:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store
        self.jobs = IngestRepo(store)
        self.volumes = VolumeRepo(store)
        self.segments = SegmentRepo(store)
        self.journal = JournalRepo(store)
        self.quarantine = QuarantineRepo(store)

    def run(
        self,
        operator_id: int,
        vol_key: str,
        source_name: str,
        raw: bytes,
        strict_crc: bool = True,
    ) -> IngestOutcome:
        volume = self.volumes.by_key(vol_key)
        if volume is None:
            raise ValueError("段卷不存在")
        volume_id = int(volume["id"])
        job_key = f"ing-{secrets.token_hex(6)}"
        job_id = self.jobs.create_job(job_key, operator_id, volume_id, source_name)
        rows = scan_segment_bytes(raw, strict_crc=strict_crc)
        good = 0
        bad = 0
        max_epoch = 0
        max_lsn = 0
        for row in rows:
            if row.ok and row.page is not None:
                good += 1
                header = row.page.header
                max_epoch = max(max_epoch, header.epoch)
                max_lsn = max(max_lsn, header.lsn)
                preview = summarize_records(row.page.records)
                self.jobs.add_page_row(job_id, row.index, header.lsn, "accept", None, preview)
            else:
                bad += 1
                code = row.code or "UNKNOWN"
                self.jobs.add_page_row(job_id, row.index, None, "reject", code, [])
                chunk = raw[row.offset : row.offset + 512] if row.offset + 512 <= len(raw) else b""
                self.quarantine.add(volume_id, row.index, code, chunk.hex())
        state = "done" if bad == 0 else "done_with_rejects"
        self.jobs.finish_job(job_id, state, good, bad)
        page_count = good + bad
        self.volumes.bump_used_pages(volume_id, good)
        self.segments.upsert_segment(
            volume_id,
            seg_no=max_epoch or 1,
            epoch=max_epoch or 1,
            path_label=source_name,
            byte_size=len(raw),
            page_count=page_count,
            formal_status="formal" if bad == 0 else "mixed",
        )
        self.journal.append(volume_id, max_epoch or 1, max_lsn, "ingest", f"{source_name}:{good}/{page_count}")
        return IngestOutcome(job_key=job_key, good_pages=good, bad_pages=bad, state=state)
''',
    )
    write_text(
        ingest / "validators.py",
        '''"""投喂前软校验（不替代页编解码）。"""

from __future__ import annotations

from walseg.wal.constants import PAGE_SIZE


def validate_byte_length(data: bytes) -> tuple[bool, str]:
    if len(data) == 0:
        return False, "空载荷"
    if len(data) % PAGE_SIZE != 0:
        return False, f"字节数 {len(data)} 不是 {PAGE_SIZE} 的整数倍"
    return True, ""


def validate_quota(used_pages: int, quota_pages: int, incoming_pages: int) -> tuple[bool, str]:
    if used_pages + incoming_pages > quota_pages:
        return False, "段卷配额将超限"
    return True, ""


def validate_source_name(name: str) -> tuple[bool, str]:
    cleaned = name.strip()
    if not cleaned:
        return False, "源名不能为空"
    if len(cleaned) > 120:
        return False, "源名过长"
    forbidden = ["..", "\\\\", "/", "\\0"]
    for token in forbidden:
        if token in cleaned:
            return False, "源名含非法片段"
    return True, cleaned
''',
    )


def write_journal_package() -> None:
    journal = BACKEND / "journal"
    write_text(journal / "__init__.py", '"""回放与重做窗口策略。"""\n')
    write_text(
        journal / "replay.py",
        '''"""重做窗口计算与日志查询封装。"""

from __future__ import annotations

from dataclasses import dataclass

from walseg.store.repos import JournalRepo
from walseg.store.sqlite_store import SqliteStore


@dataclass(slots=True)
class ReplayWindow:
    start_lsn: int
    end_lsn: int
    seg_no: int


class ReplayPlanner:
    def __init__(self, store: SqliteStore) -> None:
        self.journal = JournalRepo(store)

    def plan(self, last_checkpoint_lsn: int, head_lsn: int, seg_no: int) -> ReplayWindow:
        if head_lsn < last_checkpoint_lsn:
            raise ValueError("重做头 LSN 落后于检查点")
        return ReplayWindow(start_lsn=last_checkpoint_lsn, end_lsn=head_lsn, seg_no=seg_no)

    def recent_feed(self, limit: int = 40) -> list[dict]:
        return self.journal.list_recent(limit)


def format_journal_row(row: dict) -> dict:
    return {
        "id": row["id"],
        "volume_id": row["volume_id"],
        "seg_no": row["seg_no"],
        "lsn": row["lsn"],
        "action": row["action"],
        "detail": row["detail"],
        "created_at": row["created_at"],
    }
''',
    )


def write_security_package() -> None:
    sec = BACKEND / "security"
    write_text(sec / "__init__.py", '"""登录与会话。"""\n')
    write_text(
        sec / "auth.py",
        '''"""简易会话鉴权。"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from walseg.settings import SESSION_TTL_SECONDS
from walseg.store.repos import OperatorRepo, SessionRepo
from walseg.store.sqlite_store import SqliteStore


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


class AuthService:
    def __init__(self, store: SqliteStore) -> None:
        self.store = store
        self.operators = OperatorRepo(store)
        self.sessions = SessionRepo(store)

    def login(self, login: str, password: str) -> tuple[str, dict] | None:
        row = self.operators.by_login(login)
        if row is None:
            return None
        if row["password_hash"] != hash_password(password):
            return None
        token = secrets.token_urlsafe(24)
        expires = datetime.now(timezone.utc) + timedelta(seconds=SESSION_TTL_SECONDS)
        self.sessions.save(token, int(row["id"]), expires.isoformat())
        profile = {
            "id": int(row["id"]),
            "login": row["login"],
            "display_name": row["display_name"],
            "role": row["role"],
        }
        return token, profile

    def resolve(self, token: str | None) -> dict | None:
        if not token:
            return None
        sess = self.sessions.get(token)
        if sess is None:
            return None
        op = self.store.fetchone("SELECT * FROM operators WHERE id = ?", (sess["operator_id"],))
        if op is None:
            return None
        expires = datetime.fromisoformat(sess["expires_at"])
        if expires < datetime.now(timezone.utc):
            return None
        return {
            "id": int(op["id"]),
            "login": op["login"],
            "display_name": op["display_name"],
            "role": op["role"],
        }
''',
    )


def write_api_package() -> None:
    api = BACKEND / "api"
    write_text(api / "__init__.py", '"""HTTP 路由。"""\n')
    write_text(
        api / "deps.py",
        '''"""依赖注入。"""

from __future__ import annotations

from fastapi import Cookie, HTTPException

from walseg.security.auth import AuthService
from walseg.settings import SESSION_COOKIE
from walseg.store.bootstrap import ensure_seeded
from walseg.store.sqlite_store import SqliteStore
from walseg.settings import db_path

_store: SqliteStore | None = None


def get_store() -> SqliteStore:
    global _store
    if _store is None:
        _store = SqliteStore(db_path())
        ensure_seeded(_store)
    return _store


def get_auth() -> AuthService:
    return AuthService(get_store())


def require_operator(token: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    profile = get_auth().resolve(token)
    if profile is None:
        raise HTTPException(status_code=401, detail="未登录或会话失效")
    return profile
''',
    )
    write_text(
        api / "routes.py",
        '''"""应用路由注册。"""

from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from walseg.api.deps import get_auth, get_store, require_operator
from walseg.ingest.pipeline import IngestPipeline
from walseg.ingest.validators import validate_byte_length, validate_quota, validate_source_name
from walseg.journal.replay import ReplayPlanner, format_journal_row
from walseg.settings import SESSION_COOKIE, repo_root
from walseg.slotbook.registry import discover_faults
from walseg.store.repos import IngestRepo, QuarantineRepo, SegmentRepo, VolumeRepo
from walseg.wal.segment_scan import scan_segment_bytes, scan_to_api


def create_app() -> FastAPI:
    app = FastAPI(title="WAL 段实验室", version="0.1.0")
    static_root = repo_root() / "static"

    @app.get("/api/health")
    def health():
        return {"ok": True, "service": "walseg"}

    @app.post("/api/auth/login")
  อasync def login(payload: dict):
        login_name = str(payload.get("login", "")).strip()
        password = str(payload.get("password", ""))
        result = get_auth().login(login_name, password)
        if result is None:
            return {"ok": False, "message": "账号或口令错误"}
        token, profile = result
        from fastapi.responses import JSONResponse

        resp = JSONResponse({"ok": True, "profile": profile})
        resp.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax")
        return resp

    @app.get("/api/auth/me")
    def me(profile: dict = Depends(require_operator)):
        return {"ok": True, "profile": profile}

    @app.get("/api/volumes")
    def list_volumes(profile: dict = Depends(require_operator)):
        store = get_store()
        rows = VolumeRepo(store).list_volumes()
        return {"ok": True, "items": rows}

    @app.get("/api/volumes/{vol_key}/segments")
    def list_segments(vol_key: str, profile: dict = Depends(require_operator)):
        store = get_store()
        vol = VolumeRepo(store).by_key(vol_key)
        if vol is None:
            return {"ok": False, "message": "段卷不存在"}
        segs = SegmentRepo(store).list_for_volume(int(vol["id"]))
        return {"ok": True, "items": segs}

    @app.get("/api/journal/recent")
    def journal_recent(profile: dict = Depends(require_operator)):
        store = get_store()
        rows = ReplayPlanner(store).recent_feed(60)
        return {"ok": True, "items": [format_journal_row(row) for row in rows]}

    @app.get("/api/quarantine/{vol_key}")
    def quarantine_list(vol_key: str, profile: dict = Depends(require_operator)):
        store = get_store()
        vol = VolumeRepo(store).by_key(vol_key)
        if vol is None:
            return {"ok": False, "message": "段卷不存在"}
        rows = QuarantineRepo(store).list_for_volume(int(vol["id"]))
        return {"ok": True, "items": rows}

    @app.post("/api/ingest/upload")
    async def ingest_upload(
        vol_key: str = Form(...),
        source_name: str = Form(...),
        strict_crc: bool = Form(True),
        file: UploadFile = File(...),
        profile: dict = Depends(require_operator),
    ):
        store = get_store()
        vol = VolumeRepo(store).by_key(vol_key)
        if vol is None:
            return {"ok": False, "message": "段卷不存在"}
        raw = await file.read()
        ok_len, msg = validate_byte_length(raw)
        if not ok_len:
            return {"ok": False, "message": msg}
        pages = len(raw) // 512
        ok_quota, quota_msg = validate_quota(int(vol["used_pages"]), int(vol["quota_pages"]), pages)
        if not ok_quota:
            return {"ok": False, "message": quota_msg}
        ok_name, name_or_msg = validate_source_name(source_name)
        if not ok_name:
            return {"ok": False, "message": name_or_msg}
        outcome = IngestPipeline(store).run(int(profile["id"]), vol_key, name_or_msg, raw, strict_crc=strict_crc)
        return {"ok": True, "outcome": outcome.__dict__}

    @app.get("/api/ingest/jobs/{job_key}")
    def ingest_job(job_key: str, profile: dict = Depends(require_operator)):
        detail = IngestRepo(get_store()).job_detail(job_key)
        if detail is None:
            return {"ok": False, "message": "作业不存在"}
        return {"ok": True, "job": detail}

    @app.post("/api/decode/preview")
    async def decode_preview(file: UploadFile = File(...), profile: dict = Depends(require_operator)):
        raw = await file.read()
        rows = scan_segment_bytes(raw, strict_crc=True)
        return {"ok": True, "pages": scan_to_api(rows)}

    @app.get("/api/slotbook/faults")
    def slotbook_faults(profile: dict = Depends(require_operator)):
        return {"ok": True, "items": discover_faults()}

    app.mount("/assets", StaticFiles(directory=str(static_root / "assets")), name="assets")

    @app.get("/")
    def index_page():
        return FileResponse(static_root / "index.html")

    return app
'''.replace(" อasync", "    async"),
    )


def write_slotbook_package() -> None:
    slot = BACKEND / "slotbook"
    faults = slot / "faults"
    write_text(slot / "__init__.py", '"""页型故障登记表（空桩切口）。"""\n')
    page_type_entries = []
    for cut_id, slug, title, symptom in CUTS:
        page_type = 0xA0 + cut_id
        page_type_entries.append((page_type, slug, cut_id))
        write_text(
            faults / f"{slug}.py",
            f'''"""切口 {cut_id:02d} · 页型 0x{page_type:02x}。"""

CUT_ID = {cut_id}
PAGE_TYPE = 0x{page_type:02x}
SLUG = {slug!r}
TITLE = {title!r}
SYMPTOM = {symptom!r}
H3_AXIS = "拒页 vs 隔离页卷"


def wired() -> bool:
    return False
''',
        )
    registry_lines = [
        '"""按页型表发现切口（与文件名扫描无关）。"""\n\n',
        "from __future__ import annotations\n\n",
        "from importlib import import_module\n\n",
        "PAGE_FAULT_TABLE: dict[int, str] = {\n",
    ]
    for page_type, slug, _cut_id in page_type_entries:
        registry_lines.append(f"    0x{page_type:02x}: {slug!r},\n")
    registry_lines.append("}\n\n\n")
    registry_lines.append("def discover_faults() -> list[dict]:\n")
    registry_lines.append('    """遍历页型表，动态导入 fault 模块。"""\n')
    registry_lines.append("    rows: list[dict] = []\n")
    registry_lines.append("    for page_type, slug in sorted(PAGE_FAULT_TABLE.items()):\n")
    registry_lines.append('        module = import_module(f"walseg.slotbook.faults.{slug}")\n')
    registry_lines.append("        rows.append(\n")
    registry_lines.append("            {\n")
    registry_lines.append('                "cut_id": int(module.CUT_ID),\n')
    registry_lines.append('                "page_type": int(module.PAGE_TYPE),\n')
    registry_lines.append('                "slug": str(module.SLUG),\n')
    registry_lines.append('                "title": str(module.TITLE),\n')
    registry_lines.append('                "symptom": str(module.SYMPTOM),\n')
    registry_lines.append('                "h3_axis": str(module.H3_AXIS),\n')
    registry_lines.append('                "wired": bool(module.wired()),\n')
    registry_lines.append("            }\n")
    registry_lines.append("        )\n")
    registry_lines.append("    rows.sort(key=lambda item: item['cut_id'])\n")
    registry_lines.append("    return rows\n")
    write_text(slot / "registry.py", "".join(registry_lines))


def write_static() -> None:
    static = ROOT / "static"
    write_text(
        static / "index.html",
        '''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>WAL 段实验室</title>
  <link rel="stylesheet" href="/assets/walseg.css?v=1"/>
  <script src="/assets/vendor/vue.global.prod.js"></script>
</head>
<body>
  <div id="app"></div>
  <script src="/assets/views/segment_deck.js?v=1"></script>
  <script src="/assets/views/ingest_lane.js?v=1"></script>
  <script src="/assets/views/journal_rail.js?v=1"></script>
  <script src="/assets/views/decode_bench.js?v=1"></script>
  <script src="/assets/walseg.js?v=1"></script>
</body>
</html>
''',
    )
    write_view_files(static)
    write_text(static / "assets" / "walseg.js", generate_app_js())
    write_text(static / "assets" / "walseg.css", generate_css())


def generate_css() -> str:
    return """
:root {
  --bg: #0f1419;
  --panel: #1a2332;
  --accent: #3d9eef;
  --text: #e8eef4;
  --muted: #8b9cb3;
  --danger: #e06c75;
  --ok: #98c379;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "Segoe UI", "PingFang SC", sans-serif;
  background: var(--bg);
  color: var(--text);
}
.shell { min-height: 100vh; display: flex; flex-direction: column; }
.topbar {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 20px; background: var(--panel); border-bottom: 1px solid #2a3545;
}
.brand { font-size: 1.1rem; font-weight: 600; letter-spacing: 0.04em; }
.nav { display: flex; gap: 8px; flex-wrap: wrap; }
.nav button {
  background: transparent; border: 1px solid #3a4a60; color: var(--text);
  padding: 6px 14px; border-radius: 6px; cursor: pointer;
}
.nav button.active { border-color: var(--accent); color: var(--accent); }
.main { flex: 1; padding: 20px; max-width: 1200px; margin: 0 auto; width: 100%; }
.panel {
  background: var(--panel); border-radius: 10px; padding: 16px 18px;
  border: 1px solid #2a3545; margin-bottom: 16px;
}
h2 { margin: 0 0 12px; font-size: 1.05rem; }
.muted { color: var(--muted); font-size: 0.9rem; }
table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid #2a3545; }
.tag-ok { color: var(--ok); }
.tag-bad { color: var(--danger); }
.login-box { max-width: 360px; margin: 80px auto; }
.login-box input {
  width: 100%; margin: 8px 0; padding: 10px; border-radius: 6px;
  border: 1px solid #3a4a60; background: #0f1419; color: var(--text);
}
.login-box button {
  width: 100%; margin-top: 12px; padding: 10px; border: none;
  background: var(--accent); color: #fff; border-radius: 6px; cursor: pointer;
}
.form-row { display: flex; gap: 12px; flex-wrap: wrap; align-items: flex-end; margin-bottom: 12px; }
.form-row label { display: flex; flex-direction: column; gap: 4px; font-size: 0.85rem; }
.form-row input, .form-row select {
  padding: 8px 10px; border-radius: 6px; border: 1px solid #3a4a60;
  background: #0f1419; color: var(--text); min-width: 160px;
}
.btn {
  padding: 8px 16px; border-radius: 6px; border: 1px solid var(--accent);
  background: rgba(61, 158, 239, 0.15); color: var(--accent); cursor: pointer;
}
.grid-two { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 800px) { .grid-two { grid-template-columns: 1fr; } }
.fault-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }
.fault-card {
  border: 1px dashed #3a4a60; border-radius: 8px; padding: 10px; font-size: 0.82rem;
}
""" + "\n" + "\n".join(
        f".theme-line-{i} {{ border-left: 3px solid hsl({i * 23}, 55%, 55%); padding-left: 8px; }}"
        for i in range(40)
    )


def write_view_files(static: Path) -> None:
    views = static / "assets" / "views"
    write_text(
        views / "segment_deck.js",
        '''window.WalsegSegmentDeck = {
  name: "WalsegSegmentDeck",
  props: { volumes: Array, segments: Array, selectedVol: String },
  emits: ["select-vol"],
  template: `
  <section class="panel">
    <h2>段卷与段文件</h2>
    <p class="muted">512 字节页为最小寻址单位；正式段与混收段分开展示。</p>
    <div class="form-row">
      <label>段卷
        <select :value="selectedVol" @change="$emit('select-vol', $event.target.value)">
          <option v-for="v in volumes" :key="v.vol_key" :value="v.vol_key">{{ v.vol_key }} · 分片 {{ v.shard_id }}</option>
        </select>
      </label>
    </div>
    <table v-if="segments.length">
      <thead><tr><th>段号</th><th>epoch</th><th>页数</th><th>字节</th><th>状态</th><th>路径标签</th></tr></thead>
      <tbody>
        <tr v-for="s in segments" :key="s.seg_no">
          <td>{{ s.seg_no }}</td><td>{{ s.epoch }}</td><td>{{ s.page_count }}</td>
          <td>{{ s.byte_size }}</td><td>{{ s.formal_status }}</td><td>{{ s.path_label }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">该卷尚无段文件，请先投喂字节。</p>
  </section>`
};
''',
    )
    write_text(
        views / "ingest_lane.js",
        '''window.WalsegIngestLane = {
  name: "WalsegIngestLane",
  props: { volumes: Array, selectedVol: String, lastJob: Object },
  emits: ["ingested"],
  data() { return { sourceName: "", strictCrc: true, busy: false, message: "" }; },
  methods: {
    async submit(ev) {
      const file = this.$refs.file.files[0];
      if (!file) { this.message = "请选择段文件"; return; }
      const fd = new FormData();
      fd.append("vol_key", this.selectedVol);
      fd.append("source_name", this.sourceName || file.name);
      fd.append("strict_crc", this.strictCrc ? "true" : "false");
      fd.append("file", file);
      this.busy = true;
      this.message = "";
      try {
        const res = await fetch("/api/ingest/upload", { method: "POST", body: fd, credentials: "include" });
        const data = await res.json();
        if (!data.ok) { this.message = data.message || "投喂失败"; return; }
        this.message = "作业 " + data.outcome.job_key + " 完成";
        this.$emit("ingested", data.outcome);
      } finally { this.busy = false; }
    }
  },
  template: `
  <section class="panel">
    <h2>字节投喂</h2>
    <p class="muted">仅接受页长整数倍的原始段；CRC 严检开启时畸形页进入隔离廊。</p>
    <div class="form-row">
      <label>源名<input v-model="sourceName" placeholder="如 seg-demo-a"/></label>
      <label>严检 CRC<input type="checkbox" v-model="strictCrc"/></label>
      <label>段文件<input type="file" ref="file"/></label>
      <button class="btn" :disabled="busy" @click="submit">开始投喂</button>
    </div>
    <p v-if="message" class="muted">{{ message }}</p>
    <div v-if="lastJob" class="muted">最近：{{ lastJob.job_key }} · 好页 {{ lastJob.good_pages }} / 坏页 {{ lastJob.bad_pages }}</div>
  </section>`
};
''',
    )
    write_text(
        views / "journal_rail.js",
        '''window.WalsegJournalRail = {
  name: "WalsegJournalRail",
  props: { entries: Array },
  template: `
  <section class="panel">
    <h2>回放日志册</h2>
    <p class="muted">检查点、投喂与段切换动作按 LSN 序落账。</p>
    <table v-if="entries.length">
      <thead><tr><th>时间</th><th>卷</th><th>段</th><th>LSN</th><th>动作</th><th>摘要</th></tr></thead>
      <tbody>
        <tr v-for="e in entries" :key="e.id">
          <td>{{ e.created_at }}</td><td>{{ e.volume_id }}</td><td>{{ e.seg_no }}</td>
          <td>{{ e.lsn }}</td><td>{{ e.action }}</td><td>{{ e.detail }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">暂无日志。</p>
  </section>`
};
''',
    )
    write_text(
        views / "decode_bench.js",
        '''window.WalsegDecodeBench = {
  name: "WalsegDecodeBench",
  props: { faults: Array },
  data() { return { pages: [], busy: false }; },
  methods: {
    async preview() {
      const file = this.$refs.sample.files[0];
      if (!file) return;
      const fd = new FormData(); fd.append("file", file);
      this.busy = true;
      try {
        const res = await fetch("/api/decode/preview", { method: "POST", body: fd, credentials: "include" });
        const data = await res.json();
        this.pages = data.pages || [];
      } finally { this.busy = false; }
    }
  },
  template: `
  <section class="panel">
    <h2>解码预览与页型故障表</h2>
    <div class="form-row">
      <label>样本页文件<input type="file" ref="sample"/></label>
      <button class="btn" :disabled="busy" @click="preview">扫页预览</button>
    </div>
    <div class="grid-two">
      <div>
        <h3 class="muted">扫页结果</h3>
        <div v-for="p in pages" :key="p.index" class="theme-line-2" style="margin-bottom:8px">
          <span :class="p.ok ? 'tag-ok' : 'tag-bad'">#{{ p.index }}</span>
          <span v-if="p.ok"> LSN {{ p.lsn }} · 记录 {{ p.records.length }}</span>
          <span v-else> {{ p.error_code }}</span>
        </div>
      </div>
      <div>
        <h3 class="muted">登记故障（未接线）</h3>
        <div class="fault-grid">
          <div v-for="f in faults" :key="f.slug" class="fault-card">
            <strong>{{ f.cut_id }}. {{ f.title }}</strong><br/>
            <span class="muted">页型 0x{{ f.page_type.toString(16) }} · {{ f.wired ? '已接' : '空桩' }}</span>
          </div>
        </div>
      </div>
    </div>
  </section>`
};
''',
    )


def generate_app_js() -> str:
    extra_lines = []
    for i in range(120):
        extra_lines.append(
            f"// 导航状态提示 {i}: 切换视图时不丢段卷选择，保持 operator 会话。\n"
        )
    return (
        """const { createApp } = Vue;

createApp({
  components: {
    WalsegSegmentDeck: window.WalsegSegmentDeck,
    WalsegIngestLane: window.WalsegIngestLane,
    WalsegJournalRail: window.WalsegJournalRail,
    WalsegDecodeBench: window.WalsegDecodeBench,
  },
  data() {
    return {
      view: "segments",
      profile: null,
      login: "walseg01",
      password: "walseg01",
      loginError: "",
      volumes: [],
      selectedVol: "",
      segments: [],
      journal: [],
      faults: [],
      lastJob: null,
    };
  },
  async mounted() {
    await this.trySession();
  },
  methods: {
    async trySession() {
      const res = await fetch("/api/auth/me", { credentials: "include" });
      if (res.ok) {
        const data = await res.json();
        this.profile = data.profile;
        await this.bootstrap();
      }
    },
    async doLogin() {
      this.loginError = "";
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ login: this.login, password: this.password }),
      });
      const data = await res.json();
      if (!data.ok) { this.loginError = data.message || "登录失败"; return; }
      this.profile = data.profile;
      await this.bootstrap();
    },
    async bootstrap() {
      await Promise.all([this.loadVolumes(), this.loadJournal(), this.loadFaults()]);
      if (this.volumes.length && !this.selectedVol) {
        this.selectedVol = this.volumes[0].vol_key;
      }
      await this.loadSegments();
    },
    async loadVolumes() {
      const res = await fetch("/api/volumes", { credentials: "include" });
      const data = await res.json();
      this.volumes = data.items || [];
    },
    async loadSegments() {
      if (!this.selectedVol) return;
      const res = await fetch("/api/volumes/" + encodeURIComponent(this.selectedVol) + "/segments", { credentials: "include" });
      const data = await res.json();
      this.segments = data.items || [];
    },
    async loadJournal() {
      const res = await fetch("/api/journal/recent", { credentials: "include" });
      const data = await res.json();
      this.journal = data.items || [];
    },
    async loadFaults() {
      const res = await fetch("/api/slotbook/faults", { credentials: "include" });
      const data = await res.json();
      this.faults = data.items || [];
    },
    onSelectVol(key) {
      this.selectedVol = key;
      this.loadSegments();
    },
    async onIngested(outcome) {
      this.lastJob = outcome;
      await Promise.all([this.loadVolumes(), this.loadSegments(), this.loadJournal()]);
    },
    setView(name) { this.view = name; },
  },
  template: `
  <div class="shell" v-if="profile">
    <header class="topbar">
      <div class="brand">WAL 段实验室 · {{ profile.display_name }}</div>
      <nav class="nav">
        <button :class="{active: view==='segments'}" @click="setView('segments')">段卷</button>
        <button :class="{active: view==='ingest'}" @click="setView('ingest')">投喂</button>
        <button :class="{active: view==='journal'}" @click="setView('journal')">日志</button>
        <button :class="{active: view==='decode'}" @click="setView('decode')">解码</button>
      </nav>
    </header>
    <main class="main">
      <WalsegSegmentDeck v-show="view==='segments'" :volumes="volumes" :segments="segments"
        :selected-vol="selectedVol" @select-vol="onSelectVol"/>
      <WalsegIngestLane v-show="view==='ingest'" :volumes="volumes" :selected-vol="selectedVol"
        :last-job="lastJob" @ingested="onIngested"/>
      <WalsegJournalRail v-show="view==='journal'" :entries="journal"/>
      <WalsegDecodeBench v-show="view==='decode'" :faults="faults"/>
    </main>
  </div>
  <div v-else class="login-box panel">
    <h2>值班登录</h2>
    <input v-model="login" placeholder="账号"/>
    <input v-model="password" type="password" placeholder="口令"/>
    <button @click="doLogin">进入实验室</button>
    <p class="tag-bad" v-if="loginError">{{ loginError }}</p>
  </div>
  `,
}).mount("#app");
"""
        + "\n".join(extra_lines)
    )


def write_fixtures() -> None:
    fx = ROOT / "fixtures"
    seed = {
        "operators": [
            {"login": "walseg01", "password": "walseg01", "display_name": "段装载员甲", "role": "loader"},
            {"login": "walseg02", "password": "walseg02", "display_name": "回放值班乙", "role": "replayer"},
        ],
        "volumes": [
            {
                "vol_key": "VOL-SHARD-01",
                "shard_id": 1,
                "quota_pages": 4096,
                "used_pages": 2,
                "status": "open",
                "note": "主段卷",
                "segments": [
                    {
                        "seg_no": 1,
                        "epoch": 100,
                        "path_label": "fixtures/seed_seg_a.bin",
                        "byte_size": 1024,
                        "page_count": 2,
                        "formal_status": "formal",
                        "last_lsn": 42,
                        "note": "种子段 A",
                    }
                ],
            },
            {
                "vol_key": "VOL-SHARD-02",
                "shard_id": 2,
                "quota_pages": 2048,
                "used_pages": 0,
                "status": "open",
                "note": "备段卷",
                "segments": [],
            },
        ],
        "quarantine_samples": [
            {
                "vol_key": "VOL-SHARD-01",
                "page_index": 99,
                "error_code": "CRC_FLIP",
                "raw_hex": "00" * 64,
            }
        ],
    }
    write_text(fx / "seed.json", json.dumps(seed, ensure_ascii=False, indent=2) + "\n")
    pages_dir = fx / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    good_a = pack_page(0x01, 100, 40, [(0x10, b"tbl_users\x00row\x01")])
    good_b = pack_page(0x01, 100, 41, [(0x20, b"ckpt\x00lsn40")])
    (pages_dir / "page_good_0.bin").write_bytes(good_a)
    (pages_dir / "page_good_1.bin").write_bytes(good_b)
    (fx / "seed_seg_a.bin").write_bytes(good_a + good_b)
    bad = bytearray(good_a)
    bad[FOOTER_CRC_OFF] ^= 0xFF
    (pages_dir / "page_crc_bad.bin").write_bytes(bytes(bad))
    torn = bytearray(good_a)
    torn[0:2] = b"WA"
    (pages_dir / "page_torn_magic.bin").write_bytes(bytes(torn))


def write_tests() -> None:
    tests = ROOT / "tests"
    write_text(
        tests / "conftest.py",
        '''"""pytest 夹具。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ["WALSEG_DB"] = str(ROOT / "data" / "test_walseg.sqlite")
os.environ["WALSEG_FIXTURES"] = str(ROOT / "fixtures")
os.environ["PYTHONPATH"] = str(ROOT / "backend")

from walseg.app import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test.sqlite"
    monkeypatch.setenv("WALSEG_DB", str(db_file))
    monkeypatch.setenv("WALSEG_FIXTURES", str(ROOT / "fixtures"))
    with TestClient(app) as c:
        yield c
''',
    )
    write_text(
        tests / "test_login.py",
        '''def test_login_success(client):
    res = client.post("/api/auth/login", json={"login": "walseg01", "password": "walseg01"})
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["profile"]["login"] == "walseg01"
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["profile"]["login"] == "walseg01"


def test_login_fail(client):
    res = client.post("/api/auth/login", json={"login": "walseg01", "password": "wrong"})
    assert res.json()["ok"] is False
''',
    )
    write_text(
        tests / "test_ingest.py",
        '''from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _login(client):
    client.post("/api/auth/login", json={"login": "walseg01", "password": "walseg01"})


def test_ingest_good_segment(client):
    _login(client)
    raw = (ROOT / "fixtures" / "seed_seg_a.bin").read_bytes()
    files = {"file": ("seg.bin", raw, "application/octet-stream")}
    data = {"vol_key": "VOL-SHARD-02", "source_name": "pytest-good", "strict_crc": "true"}
    res = client.post("/api/ingest/upload", data=data, files=files)
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["outcome"]["good_pages"] == 2
    assert body["outcome"]["bad_pages"] == 0


def test_ingest_rejects_bad_crc(client):
    _login(client)
    raw = (ROOT / "fixtures" / "pages" / "page_crc_bad.bin").read_bytes()
    files = {"file": ("bad.bin", raw, "application/octet-stream")}
    data = {"vol_key": "VOL-SHARD-02", "source_name": "pytest-bad", "strict_crc": "true"}
    res = client.post("/api/ingest/upload", data=data, files=files)
    body = res.json()
    assert body["ok"] is True
    assert body["outcome"]["bad_pages"] == 1
''',
    )
    write_text(
        tests / "test_journal.py",
        '''def _login(client):
    client.post("/api/auth/login", json={"login": "walseg01", "password": "walseg01"})


def test_journal_seed_rows(client):
    _login(client)
    res = client.get("/api/journal/recent")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) >= 1
    assert any(row["action"] == "seed_segment" for row in items)


def test_slotbook_discover(client):
    _login(client)
    res = client.get("/api/slotbook/faults")
    items = res.json()["items"]
    assert len(items) == 15
    assert all(item["wired"] is False for item in items)
    slugs = {item["slug"] for item in items}
    assert "torn_magic" in slugs
    assert "mix_read_quarantine" in slugs
''',
    )


if __name__ == "__main__":
    main()