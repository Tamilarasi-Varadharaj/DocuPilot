"""Agent state and the structured-output schema for intent classification."""
from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

Intent = Literal[
    "search_documents",     # find documents by content or metadata
    "validate_metadata",    # find documents with missing mandatory metadata
    "detect_duplicates",    # find exact or possible duplicates
    "archive_candidates",   # which documents are eligible for archival
    "archive_documents",    # actually archive documents (needs approval)
    "retrieve_archived",    # retrieve an archived document
    "smalltalk",            # greeting, thanks, or a question about what DocuPilot can do
    "unclear",              # cannot tell what the user wants
]


class Entities(BaseModel):
    project: str | None = Field(None, description="Project name, e.g. 'Project Apollo'")
    doc_type: str | None = Field(None, description="Document type, e.g. 'Vendor Agreement'")
    text_filter: str | None = Field(
        None, description="Single word to match in type, title or file name, e.g. 'contract'"
    )
    query: str | None = Field(None, description="Free-text description of the content to find")
    doc_ids: list[str] = Field(default_factory=list, description="Explicit document IDs such as D001")
    location: Literal["active", "archived"] | None = None
    status: Literal["draft", "in_review", "approved", "superseded"] | None = None
    latest_approved_only: bool = Field(False, description="User wants only the latest approved version")


class Classification(BaseModel):
    intent: Intent
    entities: Entities
    missing_information: list[str] = Field(
        default_factory=list,
        description="Required details the user did not give, e.g. ['project'] or ['document id']",
    )


class AgentState(TypedDict, total=False):
    # conversation
    messages: Annotated[list, add_messages]
    user_id: str

    # understanding
    intent: str
    entities: dict[str, Any]
    missing_information: list[str]

    # tool execution
    tool_name: str
    tool_result: dict[str, Any]

    scratch: list              # tool-call messages for the current turn only
    turn_results: list[dict[str, Any]]
    steps: int

    # archive workflow
    pending_request_id: str | None
    approval_status: str       # "" | "pending" | "approved" | "rejected"
    execution_status: str

    # short-term context so follow-ups like "yes, do that" work
    last_project: str | None
    last_doc_ids: list[str]

    # observability: one entry per step, appended by every node
    trace: Annotated[list[dict[str, Any]], operator.add]
    errors: list[str]