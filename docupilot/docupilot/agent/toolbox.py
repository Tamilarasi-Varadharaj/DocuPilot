"""LLM-callable tools: argument schemas, OpenAI tool specs and a safe executor.

The model chooses the tool and its arguments. The acting user and the conversation
thread are injected by the system, never taken from the model.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Literal
from docupilot.tools.document_qa import QAInput, retrieve_passages

from pydantic import BaseModel, Field, ValidationError

from docupilot.tools.archive_manager import create_archive_request
from docupilot.tools.document_search import SearchInput, search_documents
from docupilot.tools.duplicate_detector import DuplicateInput, detect_duplicates
from docupilot.tools.metadata_validator import ValidationInput, validate_metadata
from docupilot.tools.policy_checker import CandidatesInput, get_archive_candidates
from docupilot.tools.retrieval import retrieve_archived_document

logger = logging.getLogger(__name__)

Status = Literal["draft", "in_review", "approved", "superseded"]
Location = Literal["active", "archived"]

_DOC_KEYS = (
    "doc_id", "title", "doc_type", "project", "status", "version", "location",
    "created_date", "confidentiality", "legal_hold", "distance",
)


# ------------------------------------------------------------ argument schemas
class SearchArgs(BaseModel):
    query: str | None = Field(None, description="Free-text description of the content to find")
    project: str | None = Field(None, description="Project name as the user wrote it, e.g. 'Project Apollo'")
    doc_type: str | None = Field(None, description="Document type, e.g. 'Vendor Agreement'")
    status: Status | None = None
    location: Location | None = None
    latest_approved_only: bool = Field(
        False, description="True only if the user wants the latest / current approved version"
    )


class ValidateArgs(BaseModel):
    project: str | None = Field(None, description="Limit to a project, e.g. 'Project Apollo'")
    text_filter: str | None = Field(
        None, description="One lowercase word matched in type, title or file name, e.g. 'contract'"
    )
    location: Location | None = None


class DuplicatesArgs(BaseModel):
    project: str | None = Field(None, description="Limit the check to one project")


class CandidatesArgs(BaseModel):
    project: str | None = Field(None, description="Limit to a project, e.g. 'Project Apollo'")
    doc_ids: list[str] | None = Field(None, description="Check only these document IDs, e.g. ['D001']")


class RetrieveArgs(BaseModel):
    doc_id: str | None = Field(None, description="Document ID such as D010, when known")
    project: str | None = Field(None, description="Project name, used when no ID is given")
    doc_type: str | None = Field(None, description="Document type, used when no ID is given")
    query: str | None = Field(None, description="Content description, used when no ID is given")


class RequestArchiveArgs(BaseModel):
    doc_ids: list[str] = Field(default_factory=list, description="Explicit document IDs to archive")
    project: str | None = Field(
        None, description="Project name: propose every eligible document of this project"
    )

class DocQAArgs(BaseModel):
    question: str = Field(..., description="The user's question about document content, complete")
    project: str | None = Field(None, description="Limit to a project, e.g. 'Project Apollo'")
    doc_type: str | None = Field(None, description="Limit to a document type")
    doc_id: str | None = Field(None, description="Limit to one document ID, e.g. 'D010'")

# --------------------------------------------------------------------- outcome
@dataclass
class ToolOutcome:
    payload: dict[str, Any]
    doc_ids: list[str] = field(default_factory=list)
    pending_request_id: str | None = None
    missing: list[str] = field(default_factory=list)
    error: str | None = None


def _needs(message: str) -> ToolOutcome:
    return ToolOutcome({"needs_info": message}, missing=[message])


def _slim(doc: dict[str, Any]) -> dict[str, Any]:
    out = {key: doc.get(key) for key in _DOC_KEYS}
    if out.get("distance") is not None:
        out["distance"] = round(out["distance"], 3)
    return out


# --------------------------------------------------------------------- runners
def _search(user_id: str, thread_id: str | None, a: SearchArgs) -> ToolOutcome:
    if not any([a.query, a.project, a.doc_type, a.location, a.status]):
        return _needs("what to search for (a project, a document type or a description)")
    result = search_documents(SearchInput(**a.model_dump(), viewer_id=user_id))
    payload = result.model_dump(mode="json")
    payload["documents"] = [_slim(d) for d in payload["documents"]]
    return ToolOutcome(payload, [d["doc_id"] for d in payload["documents"]])


def _validate(user_id: str, thread_id: str | None, a: ValidateArgs) -> ToolOutcome:
    report = validate_metadata(ValidationInput(**a.model_dump(), viewer_id=user_id))
    payload = report.model_dump(mode="json")
    return ToolOutcome(payload, [d["doc_id"] for d in payload["documents"]])


def _duplicates(user_id: str, thread_id: str | None, a: DuplicatesArgs) -> ToolOutcome:
    report = detect_duplicates(DuplicateInput(project=a.project, viewer_id=user_id))
    return ToolOutcome(report.model_dump(mode="json"))


def _candidates(user_id: str, thread_id: str | None, a: CandidatesArgs) -> ToolOutcome:
    report = get_archive_candidates(
        CandidatesInput(project=a.project, doc_ids=a.doc_ids or None, viewer_id=user_id)
    )
    payload = report.model_dump(mode="json")
    return ToolOutcome(payload, [d["doc_id"] for d in payload["eligible"]])


def _retrieve(user_id: str, thread_id: str | None, a: RetrieveArgs) -> ToolOutcome:
    if a.doc_id:
        target = a.doc_id.upper()
    elif a.project and (a.doc_type or a.query):
        # resolve without the viewer filter so a denial is decided (and audited) by the retrieval tool
        found = search_documents(SearchInput(
            query=a.query, project=a.project, doc_type=a.doc_type, location="archived",
        ))
        if found.count == 0:
            return ToolOutcome({"status": "not_found", "message": "No archived document matched the request."})
        if found.count > 1:
            return ToolOutcome({
                "status": "ambiguous",
                "message": "More than one archived document matches. Ask the user which one.",
                "matches": [_slim(d.model_dump(mode="json")) for d in found.documents],
            })
        target = found.documents[0].doc_id
    else:
        return _needs("which archived document (an ID such as D010, or a project and document type)")

    payload = retrieve_archived_document(user_id, target, max_chars=4000).model_dump(mode="json")
    doc = payload.get("document")
    if doc:  # mark file content as untrusted data
        body = doc["content"].replace("<document_content>", "").replace("</document_content>", "")
        doc["content"] = f"<document_content>\n{body}\n</document_content>"
    return ToolOutcome(payload, [doc["doc_id"]] if doc else [])


def _request_archive(user_id: str, thread_id: str | None, a: RequestArchiveArgs) -> ToolOutcome:
    doc_ids = list(dict.fromkeys(d.upper() for d in a.doc_ids))
    if not doc_ids and not a.project:
        return _needs("which project or document IDs to archive")

    blocked: list[dict[str, Any]] = []
    if not doc_ids:
        candidates = get_archive_candidates(CandidatesInput(project=a.project, viewer_id=user_id))
        doc_ids = [d.doc_id for d in candidates.eligible]
        blocked = [
            {"doc_id": d.doc_id, "title": d.title, "reasons": [r.message for r in d.reasons]}
            for d in candidates.blocked
        ]

    proposal = create_archive_request(user_id, doc_ids, thread_id=thread_id)
    payload = proposal.model_dump(mode="json")
    payload["blocked_by_policy"] = blocked
    pending = proposal.request_id if proposal.status == "pending_approval" else None
    return ToolOutcome(payload, [d.doc_id for d in proposal.documents], pending_request_id=pending)

def _doc_qa(user_id: str, thread_id: str | None, a: DocQAArgs) -> ToolOutcome:
    result = retrieve_passages(QAInput(**a.model_dump(), viewer_id=user_id))
    payload = result.model_dump(mode="json")
    return ToolOutcome(payload, list(dict.fromkeys(p["doc_id"] for p in payload["passages"])))

# -------------------------------------------------------------------- registry
TOOLS: dict[str, tuple[str, type[BaseModel], Callable[..., ToolOutcome]]] = {
    "search_documents": (
        "Find documents by metadata (project, type, status, location) and/or content. Use for "
        "'find', 'show', 'list' and 'latest approved version' requests.",
        SearchArgs, _search),
    "validate_metadata": (
        "Report documents with missing mandatory metadata (project, type, owner, department, "
        "retention period). Use for metadata quality questions.",
        ValidateArgs, _validate),
    "detect_duplicates": (
        "Find exact and possible duplicate documents.",
        DuplicatesArgs, _duplicates),
    "get_archive_candidates": (
        "Answer which documents are eligible for archival under policy, and why others are blocked. "
        "Read-only: it never archives anything.",
        CandidatesArgs, _candidates),
    "retrieve_archived_document": (
        "Open one ARCHIVED document and return its content. Give doc_id if known, otherwise "
        "project plus doc_type.",
        RetrieveArgs, _retrieve),
    "document_qa": (
        "Answer a question about what documents SAY (clauses, terms, dates, obligations). Returns "
        "cited passages from documents the user may access, or not_found. Not for opening a whole "
        "document, and not for metadata questions.",
        DocQAArgs, _doc_qa),    
    "request_archive": (
        "PROPOSE archiving documents. Creates a request that a human must approve; this tool moves "
        "nothing. Give doc_ids, or a project to propose all of its eligible documents.",
        RequestArchiveArgs, _request_archive),
}

TOOL_SPECS: list[dict[str, Any]] = [
    {"type": "function",
     "function": {"name": name, "description": description, "parameters": model.model_json_schema()}}
    for name, (description, model, _) in TOOLS.items()
]


def run_tool(name: str, raw_args: dict[str, Any] | None, user_id: str,
             thread_id: str | None = None) -> ToolOutcome:
    """Validate the model's arguments and run one tool. Never raises."""
    entry = TOOLS.get(name)
    if entry is None:
        return ToolOutcome({"error": f"Unknown tool: {name}"}, error=f"unknown tool {name}")
    _, model, runner = entry
    try:
        args = model.model_validate(raw_args or {})
    except ValidationError as exc:
        return ToolOutcome({"error": "The tool arguments were not valid."}, error=str(exc))
    try:
        return runner(user_id, thread_id, args)
    except Exception as exc:  # noqa: BLE001
        logger.exception("%s failed", name)
        return ToolOutcome({"error": f"{name} failed: {exc}"}, error=str(exc))