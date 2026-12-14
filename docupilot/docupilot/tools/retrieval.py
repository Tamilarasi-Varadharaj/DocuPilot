"""retrieve_archived_document tool: access check, integrity check, read, audit."""
from __future__ import annotations

import hashlib
import logging
from typing import Literal

from pydantic import BaseModel

from docupilot.config import get_settings
from docupilot.db import connect
from docupilot.tools.access_control import check_access_permission
from docupilot.tools.audit_logger import log_event

logger = logging.getLogger(__name__)

Status = Literal["retrieved", "denied", "not_found", "not_archived", "file_missing", "integrity_failed"]


class RetrievedDocument(BaseModel):
    doc_id: str
    title: str
    doc_type: str | None
    project: str | None
    department: str | None
    owner: str | None
    status: str
    version: int
    confidentiality: str
    archived_at: str | None
    content: str
    truncated: bool


class RetrievalResult(BaseModel):
    ok: bool
    status: Status
    document: RetrievedDocument | None
    message: str


def retrieve_archived_document(user_id: str, doc_id: str, max_chars: int = 20000) -> RetrievalResult:
    settings = get_settings()

    def fail(status: Status, message: str, outcome: str) -> RetrievalResult:
        log_event(user_id, "retrieve_document", outcome, doc_id,  # type: ignore[arg-type]
                  {"status": status, "reason": message})
        return RetrievalResult(ok=False, status=status, document=None, message=message)

    with connect() as conn:
        doc = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
    if doc is None:
        return fail("not_found", f"Document {doc_id} does not exist.", "failed")

    decision = check_access_permission(user_id, doc_id)
    if not decision.allowed:
        return fail("denied", f"Access denied: {decision.reason}", "denied")

    if doc["location"] != "archived":
        return fail("not_archived",
                    f"{doc_id} is still in the active repository, not the archive.", "blocked")

    path = settings.archived_dir / doc["file_name"]
    if not path.exists():
        return fail("file_missing", f"The archived file for {doc_id} is missing.", "failed")

    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != doc["file_hash"]:
        return fail("integrity_failed",
                    f"The archived file for {doc_id} does not match its recorded hash. Not returned.",
                    "failed")

    text = data.decode("utf-8", errors="ignore")
    log_event(user_id, "retrieve_document", "success", doc_id, {"access": decision.reason})
    logger.info("retrieved %s for %s", doc_id, user_id)

    return RetrievalResult(
        ok=True,
        status="retrieved",
        document=RetrievedDocument(
            doc_id=doc["doc_id"], title=doc["title"], doc_type=doc["doc_type"],
            project=doc["project"], department=doc["department"], owner=doc["owner"],
            status=doc["status"], version=doc["version"], confidentiality=doc["confidentiality"],
            archived_at=doc["archived_at"], content=text[:max_chars], truncated=len(text) > max_chars,
        ),
        message=f"Retrieved {doc['title']} ({doc_id}).",
    )