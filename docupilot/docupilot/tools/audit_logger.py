"""create_audit_log tool: append-only record of who did what to which document."""
from __future__ import annotations

import json
import logging
import sqlite3
from typing import Any, Literal

from pydantic import BaseModel

from docupilot.db import connect

logger = logging.getLogger(__name__)

Outcome = Literal["success", "denied", "blocked", "failed"]


class AuditEntry(BaseModel):
    id: int
    timestamp: str
    actor: str
    action: str
    doc_id: str | None
    outcome: str
    details: dict[str, Any] | None


def log_event(
    actor: str,
    action: str,
    outcome: Outcome,
    doc_id: str | None = None,
    details: dict[str, Any] | None = None,
    conn: sqlite3.Connection | None = None,
) -> None:
    """Write one audit entry.

    Pass `conn` to write inside the caller's transaction, so the audit entry and the
    action it describes are saved together or not at all.
    """
    sql = "INSERT INTO audit_logs (actor, action, doc_id, outcome, details) VALUES (?, ?, ?, ?, ?)"
    args = (actor, action, doc_id, outcome, json.dumps(details, default=str) if details else None)

    if conn is not None:
        conn.execute(sql, args)
    else:
        with connect() as own:
            own.execute(sql, args)
    logger.info("audit: %s %s %s %s", actor, action, doc_id or "-", outcome)


def get_audit_log(
    doc_id: str | None = None,
    action: str | None = None,
    actor: str | None = None,
    limit: int = 50,
) -> list[AuditEntry]:
    clauses: list[str] = []
    args: list[Any] = []
    for column, value in (("doc_id", doc_id), ("action", action), ("actor", actor)):
        if value:
            clauses.append(f"{column} = ?")
            args.append(value)

    where = " AND ".join(clauses) if clauses else "1 = 1"
    with connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM audit_logs WHERE {where} ORDER BY id DESC LIMIT ?",
            [*args, limit],
        ).fetchall()

    return [
        AuditEntry(**{**dict(row), "details": json.loads(row["details"]) if row["details"] else None})
        for row in rows
    ]