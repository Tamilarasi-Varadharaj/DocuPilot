"""Archive workflow: propose -> human approval -> execute -> verify. Files are moved, never deleted."""
from __future__ import annotations

import hashlib
import json
import logging
import shutil
import sqlite3
import uuid
from datetime import date
from pathlib import Path
from typing import Any, Literal, Mapping

from pydantic import BaseModel

from docupilot.config import get_settings
from docupilot.db import connect
from docupilot.tools.audit_logger import log_event
from docupilot.tools.policy_checker import PolicyDecision, PolicyReason, check_policy

logger = logging.getLogger(__name__)

ARCHIVE_ROLES = {"admin", "records_manager"}  # who may request, approve and execute archival
OPEN_STATUSES = ("pending_approval", "approved")


class ArchiveProposal(BaseModel):
    request_id: str | None
    status: str  # pending_approval | nothing_to_archive | denied
    documents: list[PolicyDecision]  # included in the request
    skipped: list[PolicyDecision]  # left out, with reasons
    message: str


class ActionResult(BaseModel):
    ok: bool
    request_id: str
    status: str
    message: str


class ArchivedDocument(BaseModel):
    doc_id: str
    title: str
    outcome: Literal["archived", "skipped", "failed"]
    verified: bool
    detail: str


class ExecutionReport(BaseModel):
    request_id: str
    status: str  # executed | failed | denied | not_found | not_approved | already_executed
    archived: int
    skipped: int
    failed: int
    documents: list[ArchivedDocument]
    message: str


class ArchiveRequestInfo(BaseModel):
    request_id: str
    thread_id: str | None
    requested_by: str
    doc_ids: list[str]
    status: str
    created_at: str
    decided_by: str | None
    decided_at: str | None
    executed_at: str | None


# ------------------------------------------------------------------ helpers
def _get_user(conn: sqlite3.Connection, user_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()


def _can_manage(user: sqlite3.Row | None) -> bool:
    return user is not None and user["role"] in ARCHIVE_ROLES


def _open_requests(conn: sqlite3.Connection) -> dict[str, str]:
    """Map doc_id -> request_id for documents already in a pending or approved request."""
    rows = conn.execute(
        f"SELECT request_id, doc_ids_json FROM archive_requests "
        f"WHERE status IN ({','.join('?' * len(OPEN_STATUSES))})",
        OPEN_STATUSES,
    ).fetchall()
    return {doc_id: r["request_id"] for r in rows for doc_id in json.loads(r["doc_ids_json"])}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _info(row: sqlite3.Row) -> ArchiveRequestInfo:
    return ArchiveRequestInfo(
        request_id=row["request_id"],
        thread_id=row["thread_id"],
        requested_by=row["requested_by"],
        doc_ids=json.loads(row["doc_ids_json"]),
        status=row["status"],
        created_at=row["created_at"],
        decided_by=row["decided_by"],
        decided_at=row["decided_at"],
        executed_at=row["executed_at"],
    )


# ----------------------------------------------------------------- 1. propose
def create_archive_request(
    requested_by: str,
    doc_ids: list[str],
    thread_id: str | None = None,
    as_of: date | None = None,
) -> ArchiveProposal:
    as_of = as_of or date.today()
    doc_ids = list(dict.fromkeys(doc_ids))  # remove repeats, keep order

    with connect() as conn:
        user = _get_user(conn, requested_by)
        if not _can_manage(user):
            reason = "unknown user" if user is None else f"role '{user['role']}' cannot request archival"
            log_event(requested_by, "archive_request_created", "denied", details={"reason": reason}, conn=conn)
            return ArchiveProposal(
                request_id=None, status="denied", documents=[], skipped=[],
                message=f"Not allowed: {reason}.",
            )

        rows = conn.execute(
            f"SELECT * FROM documents WHERE doc_id IN ({','.join('?' * len(doc_ids))}) ORDER BY doc_id",
            doc_ids,
        ).fetchall() if doc_ids else []

        open_map = _open_requests(conn)
        eligible: list[PolicyDecision] = []
        skipped: list[PolicyDecision] = []

        for row in rows:
            decision = check_policy(row, as_of)
            if decision.eligible and row["doc_id"] in open_map:
                decision = decision.model_copy(update={
                    "eligible": False,
                    "reasons": [PolicyReason(
                        code="ALREADY_IN_REQUEST",
                        message=f"Already part of open archive request {open_map[row['doc_id']]}.",
                    )],
                })
            (eligible if decision.eligible else skipped).append(decision)

        for decision in skipped:
            log_event(
                requested_by, "archive_request_created", "blocked", doc_id=decision.doc_id,
                details={"reasons": [r.code for r in decision.reasons]}, conn=conn,
            )

        unknown = sorted(set(doc_ids) - {r["doc_id"] for r in rows})
        note = f" Unknown document IDs: {', '.join(unknown)}." if unknown else ""

        if not eligible:
            return ArchiveProposal(
                request_id=None, status="nothing_to_archive", documents=[], skipped=skipped,
                message=f"None of the requested documents can be archived.{note}",
            )
        limit = get_settings().max_archive_batch
        if len(eligible) > limit:
            log_event(
                requested_by, "archive_request_created", "blocked",
                details={"reason": "batch_too_large", "count": len(eligible), "limit": limit}, conn=conn,
            )
            return ArchiveProposal(
                request_id=None, status="too_many", documents=[], skipped=skipped,
                message=f"{len(eligible)} documents qualify, but one request may hold at most {limit}. "
                        f"Narrow the request by project or document IDs and try again.{note}",
            )
        request_id = f"REQ-{uuid.uuid4().hex[:8].upper()}"
        conn.execute(
            "INSERT INTO archive_requests (request_id, thread_id, requested_by, doc_ids_json) VALUES (?, ?, ?, ?)",
            (request_id, thread_id, requested_by, json.dumps([d.doc_id for d in eligible])),
        )
        log_event(
            requested_by, "archive_request_created", "success",
            details={"request_id": request_id, "doc_ids": [d.doc_id for d in eligible]}, conn=conn,
        )

    logger.info("created %s with %d document(s)", request_id, len(eligible))
    return ArchiveProposal(
        request_id=request_id, status="pending_approval", documents=eligible, skipped=skipped,
        message=f"Archive request {request_id} created for {len(eligible)} document(s); "
                f"{len(skipped)} skipped. Awaiting approval.{note}",
    )


# ----------------------------------------------------------------- 2. decide
def decide_archive_request(request_id: str, decided_by: str, approve: bool) -> ActionResult:
    action = "archive_request_approved" if approve else "archive_request_rejected"
    with connect() as conn:
        user = _get_user(conn, decided_by)
        if not _can_manage(user):
            log_event(decided_by, action, "denied", details={"request_id": request_id}, conn=conn)
            return ActionResult(ok=False, request_id=request_id, status="denied",
                                message="Not allowed: this user cannot approve archive requests.")

        req = conn.execute("SELECT * FROM archive_requests WHERE request_id = ?", (request_id,)).fetchone()
        if req is None:
            return ActionResult(ok=False, request_id=request_id, status="not_found",
                                message="Archive request not found.")
        if req["status"] != "pending_approval":
            log_event(decided_by, action, "blocked",
                      details={"request_id": request_id, "status": req["status"]}, conn=conn)
            return ActionResult(ok=False, request_id=request_id, status=req["status"],
                                message=f"Request is already {req['status']}; it can no longer be decided.")

        new_status = "approved" if approve else "rejected"
        conn.execute(
            "UPDATE archive_requests SET status = ?, decided_by = ?, decided_at = CURRENT_TIMESTAMP "
            "WHERE request_id = ?",
            (new_status, decided_by, request_id),
        )
        log_event(decided_by, action, "success", details={"request_id": request_id}, conn=conn)

    return ActionResult(ok=True, request_id=request_id, status=new_status,
                        message=f"Request {request_id} {new_status}.")


# ---------------------------------------------------------------- 3. execute
def _verify(row: Mapping[str, Any], src: Path, dst: Path) -> bool:
    if not dst.exists() or src.exists():
        return False
    if _sha256(dst) != row["file_hash"]:
        return False
    with connect() as conn:
        found = conn.execute(
            "SELECT location FROM documents WHERE doc_id = ?", (row["doc_id"],)
        ).fetchone()
    return found is not None and found["location"] == "archived"


def _archive_one(row: sqlite3.Row, executed_by: str, request_id: str, as_of: date) -> ArchivedDocument:
    settings = get_settings()
    doc_id, title = row["doc_id"], row["title"]
    src = settings.active_dir / row["file_name"]
    dst = settings.archived_dir / row["file_name"]

    # Re-check the policy now: a legal hold may have been added after approval.
    decision = check_policy(row, as_of)
    if not decision.eligible:
        log_event(executed_by, "archive_documents", "blocked", doc_id,
                  {"request_id": request_id, "reasons": [r.code for r in decision.reasons]})
        return ArchivedDocument(doc_id=doc_id, title=title, outcome="skipped", verified=False,
                                detail=" ".join(r.message for r in decision.reasons))

    problem = None
    if not src.exists():
        problem = "Source file is missing from the active repository."
    elif dst.exists():
        problem = "A file with this name already exists in the archive."
    if problem:
        log_event(executed_by, "archive_documents", "failed", doc_id,
                  {"request_id": request_id, "error": problem})
        return ArchivedDocument(doc_id=doc_id, title=title, outcome="failed", verified=False, detail=problem)

    try:
        settings.archived_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        with connect() as conn:
            conn.execute(
                "UPDATE documents SET location = 'archived', archived_at = ? "
                "WHERE doc_id = ? AND location = 'active'",
                (as_of.isoformat(), doc_id),
            )
            log_event(executed_by, "archive_documents", "success", doc_id,
                      {"request_id": request_id}, conn=conn)
    except Exception as exc:  # noqa: BLE001
        if dst.exists() and not src.exists():
            shutil.move(str(dst), str(src))  # undo the file move
        log_event(executed_by, "archive_documents", "failed", doc_id,
                  {"request_id": request_id, "error": str(exc)})
        return ArchivedDocument(doc_id=doc_id, title=title, outcome="failed", verified=False,
                                detail=f"Archive failed and was rolled back: {exc}")

    if not _verify(row, src, dst):
        log_event(executed_by, "archive_verification", "failed", doc_id, {"request_id": request_id})
        return ArchivedDocument(doc_id=doc_id, title=title, outcome="failed", verified=False,
                                detail="Post-move verification failed.")

    log_event(executed_by, "archive_verification", "success", doc_id, {"request_id": request_id})
    return ArchivedDocument(doc_id=doc_id, title=title, outcome="archived", verified=True,
                            detail="Moved to archive and verified.")


def execute_archive_request(request_id: str, executed_by: str, as_of: date | None = None) -> ExecutionReport:
    as_of = as_of or date.today()

    def stop(status: str, message: str, outcome: str = "blocked") -> ExecutionReport:
        log_event(executed_by, "archive_request_execute", outcome,  # type: ignore[arg-type]
                  details={"request_id": request_id, "reason": message})
        return ExecutionReport(request_id=request_id, status=status, archived=0, skipped=0,
                               failed=0, documents=[], message=message)

    with connect() as conn:
        user = _get_user(conn, executed_by)
        req = conn.execute("SELECT * FROM archive_requests WHERE request_id = ?", (request_id,)).fetchone()

    if not _can_manage(user):
        return stop("denied", "Not allowed: this user cannot execute archive requests.", "denied")
    if req is None:
        return stop("not_found", "Archive request not found.")
    if req["status"] == "executed":
        return stop("already_executed", "Request was already executed. Nothing was changed.")
    if req["status"] != "approved":
        return stop("not_approved", f"Request is {req['status']}; only approved requests can be executed.")

    results: list[ArchivedDocument] = []
    for doc_id in json.loads(req["doc_ids_json"]):
        with connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
        if row is None:
            results.append(ArchivedDocument(doc_id=doc_id, title="(unknown)", outcome="failed",
                                            verified=False, detail="Document not found."))
            continue
        results.append(_archive_one(row, executed_by, request_id, as_of))

    archived = sum(r.outcome == "archived" for r in results)
    skipped = sum(r.outcome == "skipped" for r in results)
    failed = sum(r.outcome == "failed" for r in results)
    status = "executed" if archived > 0 and failed == 0 else "failed"
    message = f"Request {request_id} {status}: {archived} archived, {skipped} skipped, {failed} failed."

    with connect() as conn:
        conn.execute(
            "UPDATE archive_requests SET status = ?, executed_at = CURRENT_TIMESTAMP WHERE request_id = ?",
            (status, request_id),
        )
        log_event(executed_by, "archive_request_execute", "success" if status == "executed" else "failed",
                  details={"request_id": request_id, "archived": archived, "skipped": skipped, "failed": failed},
                  conn=conn)

    logger.info(message)
    return ExecutionReport(request_id=request_id, status=status, archived=archived, skipped=skipped,
                           failed=failed, documents=results, message=message)


# -------------------------------------------------------------------- queries
def get_archive_request(request_id: str) -> ArchiveRequestInfo | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM archive_requests WHERE request_id = ?", (request_id,)).fetchone()
    return _info(row) if row else None


def list_archive_requests(status: str | None = None) -> list[ArchiveRequestInfo]:
    with connect() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM archive_requests WHERE status = ? ORDER BY created_at DESC", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM archive_requests ORDER BY created_at DESC").fetchall()
    return [_info(r) for r in rows]