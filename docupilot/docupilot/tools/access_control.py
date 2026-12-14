"""check_access_permission tool: simulated role- and confidentiality-based access control."""
from __future__ import annotations

from typing import Mapping, Any

from pydantic import BaseModel

from docupilot.db import connect

FULL_ACCESS_ROLES = {"admin", "records_manager"}


class AccessDecision(BaseModel):
    allowed: bool
    user_id: str
    doc_id: str
    reason: str


def evaluate_access(user: Mapping[str, Any], doc: Mapping[str, Any]) -> tuple[bool, str]:
    """Pure rule check. Returns (allowed, reason)."""
    if user["role"] in FULL_ACCESS_ROLES:
        return True, f"Role '{user['role']}' has full access."
    if doc["confidentiality"] == "public":
        return True, "Public documents are open to all employees."
    if doc["department"] and doc["department"] == user["department"]:
        return True, "The document belongs to the user's department."
    if doc["owner"] and doc["owner"] == user["name"]:
        return True, "The user is the document's owner."
    return False, (
        "Employees can only access public documents, their own department's "
        "documents and documents they own."
    )


def visibility_filter(viewer_id: str | None) -> tuple[str, list[Any]]:
    """SQL condition on the documents table limiting rows to what the viewer may see.

    viewer_id None means a trusted internal caller (no filtering).
    """
    if viewer_id is None:
        return "1 = 1", []
    with connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (viewer_id,)).fetchone()
    if user is None:
        return "1 = 0", []
    if user["role"] in FULL_ACCESS_ROLES:
        return "1 = 1", []
    return (
        "(confidentiality = 'public' OR department = ? OR owner = ?)",
        [user["department"], user["name"]],
    )

def check_access_permission(user_id: str, doc_id: str) -> AccessDecision:
    with connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        doc = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()

    if user is None:
        return AccessDecision(allowed=False, user_id=user_id, doc_id=doc_id, reason="Unknown user.")
    if doc is None:
        return AccessDecision(allowed=False, user_id=user_id, doc_id=doc_id, reason="Unknown document.")

    allowed, reason = evaluate_access(user, doc)
    return AccessDecision(allowed=allowed, user_id=user_id, doc_id=doc_id, reason=reason)