"""HTTP API for the web UI. Thin wrapper over the agent graph and the tools."""
from __future__ import annotations

import logging
import threading
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from docupilot.agent.graph import get_snapshot, resume_approval, run_turn
from docupilot.config import get_settings
from docupilot.db import connect, init_db
from docupilot.logging_setup import setup_logging
from docupilot.rag.retriever import index_exists
from docupilot.tools.archive_manager import ArchiveRequestInfo, list_archive_requests
from docupilot.tools.audit_logger import AuditEntry, get_audit_log
from docupilot.tools.document_search import index_repository
from docupilot.tools.access_control import visibility_filter

logger = logging.getLogger(__name__)

settings = get_settings()
setup_logging(settings.log_level)
init_db()

app = FastAPI(title="DocuPilot AI API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# The graph and its SQLite checkpoint are used one request at a time.
_graph_lock = threading.Lock()

THREAD_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"

PRIVILEGED_ROLES = {"admin", "records_manager"}


def current_user(x_user_id: str = Header(...)) -> dict[str, Any]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (x_user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Unknown user.")
    return dict(row)

# ------------------------------------------------------------------- models
class ChatRequest(BaseModel):
    thread_id: str = Field(pattern=THREAD_PATTERN)
    user_id: str = Field(min_length=1, max_length=32)
    message: str = Field(min_length=1, max_length=2000)


class ApprovalRequest(BaseModel):
    thread_id: str = Field(pattern=THREAD_PATTERN)
    approve: bool
    decided_by: str = Field(min_length=1, max_length=32)


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class TurnResponse(BaseModel):
    thread_id: str
    reply: str | None
    pending_approval: dict[str, Any] | None
    trace: list[dict[str, Any]]
    messages: list[ChatMessage]


class User(BaseModel):
    user_id: str
    name: str
    role: str
    department: str | None


# ------------------------------------------------------------------ helpers
def _require_user(user_id: str) -> None:
    with connect() as conn:
        found = conn.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,)).fetchone()
    if found is None:
        raise HTTPException(status_code=404, detail=f"Unknown user: {user_id}")


def _to_response(thread_id: str, snapshot: dict[str, Any]) -> TurnResponse:
    return TurnResponse(
        thread_id=thread_id,
        reply=snapshot["reply"],
        pending_approval=snapshot["pending_approval"],
        trace=snapshot["trace"],
        messages=[
            ChatMessage(role="user" if kind == "human" else "assistant", content=content)
            for kind, content in snapshot["messages"]
        ],
    )


# ------------------------------------------------------------------- routes
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "model": settings.chat_model,
        "openai_key_set": bool(settings.openai_api_key),
        "index_built": index_exists(),
    }


@app.get("/api/users", response_model=list[User])
def users() -> list[User]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY user_id").fetchall()
    return [User(**dict(r)) for r in rows]


@app.post("/api/chat", response_model=TurnResponse)
def chat(body: ChatRequest) -> TurnResponse:
    _require_user(body.user_id)
    try:
        with _graph_lock:
            result = run_turn(body.thread_id, body.user_id, body.message)
    except Exception as exc:  # noqa: BLE001
        logger.exception("chat failed")
        raise HTTPException(status_code=500, detail=f"The agent failed: {exc}") from exc
    return _to_response(body.thread_id, result)


@app.post("/api/approval", response_model=TurnResponse)
def approval(body: ApprovalRequest) -> TurnResponse:
    _require_user(body.decided_by)
    with _graph_lock:
        if get_snapshot(body.thread_id)["pending_approval"] is None:
            raise HTTPException(status_code=409, detail="This conversation has no pending approval.")
        try:
            result = resume_approval(body.thread_id, body.approve, body.decided_by)
        except Exception as exc:  # noqa: BLE001
            logger.exception("approval failed")
            raise HTTPException(status_code=500, detail=f"Could not complete the decision: {exc}") from exc
    return _to_response(body.thread_id, result)


@app.get("/api/threads/{thread_id}", response_model=TurnResponse)
def thread(thread_id: str) -> TurnResponse:
    if not __import__("re").fullmatch(THREAD_PATTERN, thread_id):
        raise HTTPException(status_code=422, detail="Invalid thread id.")
    with _graph_lock:
        snapshot = get_snapshot(thread_id)
    snapshot["trace"] = []
    return _to_response(thread_id, snapshot)


@app.get("/api/documents")
def documents(
    project: str | None = None,
    location: str | None = Query(None, pattern="^(active|archived)$"),
    status: str | None = Query(None, pattern="^(draft|in_review|approved|superseded)$"),
    viewer: dict[str, Any] = Depends(current_user),
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    args: list[Any] = []
    for column, value in (("project", project), ("location", location), ("status", status)):
        if value:
            clauses.append(f"{column} = ?")
            args.append(value)
    clause, extra = visibility_filter(viewer["user_id"])
    clauses.append(clause)
    args.extend(extra)

    with connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM documents WHERE {' AND '.join(clauses)} ORDER BY doc_id", args
        ).fetchall()

    result = []
    for row in rows:
        doc = dict(row)
        doc["file_hash"] = doc["file_hash"][:8]
        doc["legal_hold"] = bool(doc["legal_hold"])
        result.append(doc)
    return result


@app.get("/api/audit", response_model=list[AuditEntry])
def audit(
    doc_id: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    viewer: dict[str, Any] = Depends(current_user),
) -> list[AuditEntry]:
    actor = None if viewer["role"] in PRIVILEGED_ROLES else viewer["user_id"]
    return get_audit_log(doc_id=doc_id, actor=actor, limit=limit)


@app.get("/api/archive-requests", response_model=list[ArchiveRequestInfo])
def archive_requests(
    status: str | None = None,
    viewer: dict[str, Any] = Depends(current_user),
) -> list[ArchiveRequestInfo]:
    found = list_archive_requests(status)
    if viewer["role"] in PRIVILEGED_ROLES:
        return found
    return [r for r in found if r.requested_by == viewer["user_id"]]

@app.post("/api/index")
def build_index() -> dict[str, Any]:
    try:
        count = index_repository()
    except Exception as exc:  # noqa: BLE001
        logger.exception("index build failed")
        raise HTTPException(status_code=500, detail=f"Index build failed: {exc}") from exc
    return {"chunks": count}