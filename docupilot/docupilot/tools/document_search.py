"""search_documents tool: metadata filters + semantic search over the repository."""
from __future__ import annotations

import logging
import sqlite3
from typing import Literal

from pydantic import BaseModel, Field

from docupilot.config import get_settings
from docupilot.db import connect
from docupilot.rag.retriever import add_files, build_index, index_exists, search
from docupilot.tools.access_control import visibility_filter

logger = logging.getLogger(__name__)

# FAISS distance cutoff for "relevant enough". Lower distance = closer match.
# Calibrate against your own data (see the test in the walkthrough).
MAX_DISTANCE = 1.3
# Also drop results this much worse than the best match (relative cutoff).
RELATIVE_MARGIN = 0.15
SEMANTIC_CANDIDATES = 20


class SearchInput(BaseModel):
    query: str | None = Field(None, description="Free-text description of the content to find")
    project: str | None = Field(None, description="Project name, e.g. 'Project Apollo'")
    doc_type: str | None = Field(None, description="Document type, e.g. 'Vendor Agreement'")
    department: str | None = None
    status: Literal["draft", "in_review", "approved", "superseded"] | None = None
    location: Literal["active", "archived"] | None = None
    latest_approved_only: bool = Field(
        False, description="Return only the newest approved version of each document type"
    )
    limit: int = Field(10, ge=1, le=50),
    viewer_id: str | None = Field(None, description="Set by the system: limit results to what this user may see")


class DocumentRecord(BaseModel):
    doc_id: str
    title: str
    doc_type: str | None
    project: str | None
    department: str | None
    owner: str | None
    status: str
    version: int
    confidentiality: str
    file_name: str
    file_hash: str
    created_date: str
    retention_years: int | None
    legal_hold: bool
    location: str
    archived_at: str | None
    distance: float | None = None


class SearchResult(BaseModel):
    count: int
    documents: list[DocumentRecord]
    message: str


def index_repository() -> int:
    """(Re)build the semantic index over active and archived documents."""
    settings = get_settings()
    total = build_index(settings.active_dir)
    archived_files = sorted(settings.archived_dir.glob("*.txt"))
    if archived_files:
        total += add_files(archived_files)
    return total


def _fetch(params: SearchInput) -> list[sqlite3.Row]:
    clauses: list[str] = []
    args: list[str] = []

    for column in ("project", "doc_type"):
        value = getattr(params, column)
        if value:
            clauses.append(f"{column} LIKE ?")
            args.append(f"%{value}%")
    for column in ("department", "status", "location"):
        value = getattr(params, column)
        if value:
            clauses.append(f"{column} = ?")
            args.append(value)
    clause, extra = visibility_filter(params.viewer_id)
    clauses.append(clause)
    args.extend(extra)
    where = " AND ".join(clauses) if clauses else "1 = 1"
    with connect() as conn:
        return conn.execute(f"SELECT * FROM documents WHERE {where}", args).fetchall()


def _semantic_distances(query: str) -> dict[str, float]:
    """Best (lowest) chunk distance per file name, ignoring weak matches."""
    if not index_exists():
        raise FileNotFoundError("Index not found. Run index_repository() first")
    best: dict[str, float] = {}
    for chunk in search(query, k=SEMANTIC_CANDIDATES):
        if chunk.distance > MAX_DISTANCE:
            continue
        best[chunk.source] = min(best.get(chunk.source, chunk.distance), chunk.distance)
    return best


def _latest_approved(records: list[DocumentRecord]) -> list[DocumentRecord]:
    """Newest version per document type; exact copies are ignored."""
    best: dict[str | None, DocumentRecord] = {}
    seen_hashes: set[str] = set()
    for record in sorted(records, key=lambda d: (-d.version, d.doc_id)):
        if record.file_hash in seen_hashes:
            continue
        seen_hashes.add(record.file_hash)
        best.setdefault(record.doc_type, record)
    return list(best.values())


def search_documents(params: SearchInput) -> SearchResult:
    if params.latest_approved_only:
        params = params.model_copy(update={"status": "approved"})

    rows = _fetch(params)

    distances: dict[str, float] | None = None
    if params.query:
        distances = _semantic_distances(params.query)
        rows = [row for row in rows if row["file_name"] in distances]
        if rows:
            best = min(distances[row["file_name"]] for row in rows)
            rows = [
                row for row in rows
                if distances[row["file_name"]] <= best + RELATIVE_MARGIN
            ]

    records = [
        DocumentRecord(
            **dict(row),
            distance=distances.get(row["file_name"]) if distances else None,
        )
        for row in rows
    ]

    if params.latest_approved_only:
        records = _latest_approved(records)

    if distances is not None:
        records.sort(key=lambda d: d.distance if d.distance is not None else 99)
    else:
        records.sort(key=lambda d: (d.created_date, d.doc_id), reverse=True)

    records = records[: params.limit]
    message = (
        f"Found {len(records)} document(s)."
        if records
        else "No documents matched the search criteria."
    )
    logger.info("search_documents -> %d result(s)", len(records))
    return SearchResult(count=len(records), documents=records, message=message)