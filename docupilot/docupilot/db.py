"""SQLite persistence: users, documents, archive requests, audit logs."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from docupilot.config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id      TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    role         TEXT NOT NULL CHECK (role IN ('admin', 'records_manager', 'employee')),
    department   TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    doc_id             TEXT PRIMARY KEY,
    title              TEXT NOT NULL,
    doc_type           TEXT,
    project            TEXT,
    department         TEXT,
    owner              TEXT,
    status             TEXT NOT NULL DEFAULT 'draft'
                       CHECK (status IN ('draft', 'in_review', 'approved', 'superseded')),
    version            INTEGER NOT NULL DEFAULT 1,
    confidentiality    TEXT NOT NULL DEFAULT 'internal'
                       CHECK (confidentiality IN ('public', 'internal', 'confidential')),
    file_name          TEXT NOT NULL,
    file_hash          TEXT NOT NULL,
    created_date       TEXT NOT NULL,
    retention_years    INTEGER,
    legal_hold         INTEGER NOT NULL DEFAULT 0,
    location           TEXT NOT NULL DEFAULT 'active'
                       CHECK (location IN ('active', 'archived')),
    archived_at        TEXT
);

CREATE INDEX IF NOT EXISTS idx_documents_project  ON documents(project);
CREATE INDEX IF NOT EXISTS idx_documents_hash     ON documents(file_hash);
CREATE INDEX IF NOT EXISTS idx_documents_location ON documents(location);

CREATE TABLE IF NOT EXISTS archive_requests (
    request_id    TEXT PRIMARY KEY,
    thread_id     TEXT,
    requested_by  TEXT NOT NULL REFERENCES users(user_id),
    doc_ids_json  TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'pending_approval'
                  CHECK (status IN ('pending_approval', 'approved', 'rejected', 'executed', 'failed')),
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_by    TEXT,
    decided_at    TEXT,
    executed_at   TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actor       TEXT NOT NULL,
    action      TEXT NOT NULL,
    doc_id      TEXT,
    outcome     TEXT NOT NULL,
    details     TEXT
);
"""

TABLES = ("users", "documents", "archive_requests", "audit_logs")


@contextmanager
def connect(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(db_path) if db_path else get_settings().db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)


def table_counts(db_path: Path | None = None) -> dict[str, int]:
    with connect(db_path) as conn:
        return {
            name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in TABLES
        }