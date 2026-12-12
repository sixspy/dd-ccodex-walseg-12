"""建表语句。"""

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
    accepted_pages INTEGER NOT NULL DEFAULT 0,
    rejected_slots INTEGER NOT NULL DEFAULT 0,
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

-- 同页槽双工并发抢写：口径表（单例，只许插入一次，禁止翻悔）。
CREATE TABLE IF NOT EXISTS slot_policy (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    policy TEXT NOT NULL CHECK (policy IN ('first_wins', 'merge_draft')),
    decided_by INTEGER NOT NULL,
    decided_at TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS slot_policy_no_update
BEFORE UPDATE ON slot_policy
BEGIN
    SELECT RAISE(ABORT, 'POLICY_LOCKED');
END;

CREATE TRIGGER IF NOT EXISTS slot_policy_no_delete
BEFORE DELETE ON slot_policy
BEGIN
    SELECT RAISE(ABORT, 'POLICY_LOCKED');
END;

-- 页槽占用灯：一个物理页槽只允许存在一行状态，独占绿灯只发给唯一持有者。
CREATE TABLE IF NOT EXISTS page_slots (
    slot_key TEXT PRIMARY KEY,
    volume_id INTEGER NOT NULL,
    seg_no INTEGER NOT NULL,
    page_index INTEGER NOT NULL,
    holder_job TEXT,
    holder_session TEXT,
    state TEXT NOT NULL DEFAULT 'pending'
        CHECK (state IN ('pending', 'green')),
    epoch INTEGER NOT NULL DEFAULT 0,
    lsn INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(volume_id) REFERENCES segment_volumes(id),
    UNIQUE(volume_id, seg_no, page_index)
);

-- 页槽帧：草稿 / 正式 / 硬拒 / 落败留档，四态互斥。
CREATE TABLE IF NOT EXISTS slot_frames (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_key TEXT NOT NULL,
    volume_id INTEGER NOT NULL,
    seg_no INTEGER NOT NULL,
    page_index INTEGER NOT NULL,
    job_key TEXT NOT NULL,
    operator_id INTEGER NOT NULL,
    source_label TEXT NOT NULL,
    state TEXT NOT NULL
        CHECK (state IN ('draft', 'formal', 'rejected', 'loser')),
    epoch INTEGER NOT NULL,
    lsn INTEGER NOT NULL,
    page_hash TEXT NOT NULL,
    raw_hex TEXT,
    error_code TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    FOREIGN KEY(volume_id) REFERENCES segment_volumes(id)
);

-- 正式槽页全局唯一：即使并发写入也只有一个页帧能转正。
CREATE UNIQUE INDEX IF NOT EXISTS ux_slot_frames_formal
ON slot_frames(volume_id, seg_no, page_index) WHERE state = 'formal';

CREATE INDEX IF NOT EXISTS ix_slot_frames_slot ON slot_frames(slot_key);
"""
