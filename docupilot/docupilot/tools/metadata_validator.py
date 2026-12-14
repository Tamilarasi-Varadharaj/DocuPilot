"""validate_metadata tool: find documents missing mandatory metadata."""
from __future__ import annotations

import logging
from typing import Any, Literal, Mapping

from pydantic import BaseModel, Field

from docupilot.db import connect
from docupilot.tools.access_control import visibility_filter

logger = logging.getLogger(__name__)

Severity = Literal["high", "medium"]
SEVERITY_RANK = {"high": 2, "medium": 1}

# Mandatory field -> (severity if missing, remediation advice)
MANDATORY_FIELDS: dict[str, tuple[Severity, str]] = {
    "project": ("high", "Assign the document to a project."),
    "doc_type": ("high", "Set the document type (e.g. Contract, Invoice, Policy)."),
    "owner": ("medium", "Assign an accountable document owner."),
    "department": ("medium", "Set the owning department."),
    "retention_years": ("medium", "Set the retention period. Required before archival."),
}


class MetadataIssue(BaseModel):
    field: str
    severity: Severity
    remediation: str


class DocumentValidation(BaseModel):
    doc_id: str
    title: str
    file_name: str
    location: str
    severity: Severity
    missing_fields: list[str]
    issues: list[MetadataIssue]


class ValidationInput(BaseModel):
    project: str | None = Field(None, description="Limit to a project, e.g. 'Project Apollo'")
    text_filter: str | None = Field(
        None,
        description="Word to match in document type, title or file name, e.g. 'contract'",
    )
    location: Literal["active", "archived"] | None = None
    doc_ids: list[str] | None = Field(None, description="Check only these document IDs"),
    viewer_id: str | None = Field(None, description="Set by the system: limit results to what this user may see")


class ValidationReport(BaseModel):
    checked: int
    with_issues: int
    by_severity: dict[str, int]
    documents: list[DocumentValidation]
    message: str


def _is_missing(value: Any) -> bool:
    return value is None or str(value).strip() == ""


def find_issues(row: Mapping[str, Any]) -> list[MetadataIssue]:
    """Pure rule check on one document record. Reused by the archive tools."""
    return [
        MetadataIssue(field=name, severity=severity, remediation=advice)
        for name, (severity, advice) in MANDATORY_FIELDS.items()
        if _is_missing(row[name])
    ]


def validate_metadata(params: ValidationInput) -> ValidationReport:
    clauses: list[str] = []
    args: list[str] = []

    if params.project:
        clauses.append("project LIKE ?")
        args.append(f"%{params.project}%")
    if params.text_filter:
        clauses.append("(doc_type LIKE ? OR title LIKE ? OR file_name LIKE ?)")
        args.extend([f"%{params.text_filter}%"] * 3)
    if params.location:
        clauses.append("location = ?")
        args.append(params.location)
    if params.doc_ids:
        clauses.append(f"doc_id IN ({','.join('?' * len(params.doc_ids))})")
        args.extend(params.doc_ids)

    clause, extra = visibility_filter(params.viewer_id)
    clauses.append(clause)
    args.extend(extra)
    where = " AND ".join(clauses) if clauses else "1 = 1"
    with connect() as conn:
        rows = conn.execute(f"SELECT * FROM documents WHERE {where}", args).fetchall()

    results: list[DocumentValidation] = []
    for row in rows:
        issues = find_issues(row)
        if not issues:
            continue
        top = max(issues, key=lambda i: SEVERITY_RANK[i.severity]).severity
        results.append(
            DocumentValidation(
                doc_id=row["doc_id"],
                title=row["title"],
                file_name=row["file_name"],
                location=row["location"],
                severity=top,
                missing_fields=[i.field for i in issues],
                issues=issues,
            )
        )

    results.sort(key=lambda d: (-SEVERITY_RANK[d.severity], d.doc_id))
    by_severity = {
        level: sum(1 for d in results if d.severity == level) for level in SEVERITY_RANK
    }
    message = (
        f"Checked {len(rows)} document(s); {len(results)} have missing mandatory metadata "
        f"(high: {by_severity['high']}, medium: {by_severity['medium']})."
    )
    logger.info("validate_metadata -> %s", message)
    return ValidationReport(
        checked=len(rows),
        with_issues=len(results),
        by_severity=by_severity,
        documents=results,
        message=message,
    )