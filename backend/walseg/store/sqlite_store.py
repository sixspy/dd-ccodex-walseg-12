"""连接管理与迁移。"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from walseg.store.schema import SCHEMA_SQL

BUSY_TIMEOUT_MS = 30_000


class DbAdapter:
    """让仓储既可挂在 SqliteStore 上，也可挂在事务连接上。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def execute(self, sql: str, params: tuple = ()) -> None:
        self._conn.execute(sql, params)

    def fetchone(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        return self._conn.execute(sql, params).fetchone()

    def fetchall(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return list(self._conn.execute(sql, params).fetchall())


class SqliteStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False, timeout=BUSY_TIMEOUT_MS / 1000)
        conn.isolation_level = None  # 事务由显式 BEGIN/COMMIT 控制
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)
            self._migrate(conn)
            self._pin_slot_policy(conn)
            conn.commit()

    @staticmethod
    def _pin_slot_policy(conn: sqlite3.Connection) -> None:
        """建库即落定同页槽双工并发口径，之后只读不翻悔。"""
        from datetime import datetime, timezone

        conn.execute(
            """
            INSERT OR IGNORE INTO slot_policy(id, policy, decided_by, decided_at)
            VALUES (1, 'first_wins', 0, ?)
            """,
            (datetime.now(timezone.utc).replace(microsecond=0).isoformat(),),
        )

    @staticmethod
    def _migrate(conn: sqlite3.Connection) -> None:
        """增量补列：既有无槽表旧库也要能升级到并发裁决口径。"""
        wanted = {
            "ingest_jobs": {
                "accepted_pages": "INTEGER NOT NULL DEFAULT 0",
                "rejected_slots": "INTEGER NOT NULL DEFAULT 0",
            },
        }
        for table, columns in wanted.items():
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    @contextmanager
    def transaction(self, immediate: bool = True) -> Iterator[sqlite3.Connection]:
        """显式写事务。

        同页槽双工并发抢写必须在同一把写锁内完成“读槽态 → 判归属 → 落账”，
        否则两路请求都能先读到空槽再各自写入。`BEGIN IMMEDIATE` 让 SQLite
        在事务起始就取得保留写锁，后到者只能排队，排队后必然看见先到者的
        落账结果，从而无法双影入卷。
        """
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
            yield conn
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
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
