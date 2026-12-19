"""Deterministic archive policy: decides which documents may be archived and why not."""
from __future__ import annotations

import logging
from datetime import date
from typing import Any, Mapping

from pydantic import BaseModel, Field

from docupilot.tools.access_control import visibility_filter
from docupilot.db import connect
from docupilot.tools.metadata_validator import find_issues

logger = logging.getLogger(__name__)

# --- Policy rules (edit here, nowhere else) ---
ACTIVE_PERIOD_YEARS = 3  # a document must be at least this old to be archived
ARCHIVABLE_STATUSES = {"approved", "superseded"}  # drafts and in-review items stay active


class PolicyReason(BaseModel):
    code: str
    message: str


class PolicyDecision(BaseModel):
    doc_id: str
    title: str
    project: str | None
    eligible: bool
    age_years: float
    retain_until: str | None
    reasons: list[PolicyReason]


class CandidatesInput(BaseModel):
    project: str | None = Field(None, description="Limit to a project, e.g. 'Project Apollo'")
    doc_ids: list[str] | None = Field(None, description="Check only these document IDs")
    as_of: date | None = Field(None, description="Evaluate as of this date (default: today)")
    viewer_id: str | None = Field(None, description="Set by the system: limit results to what this user may see")


class CandidatesReport(BaseModel):
    as_of: date
    checked: int
    eligible: list[PolicyDecision]
    blocked: list[PolicyDecision]
    message: str


def _add_years(start: date, years: int) -> date:
    try:
        return start.replace(year=start.year + years)
    except ValueError:  # 29 Feb in a non-leap year
        return start.replace(year=start.year + years, day=28)


def check_policy(row: Mapping[str, Any], as_of: date) -> PolicyDecision:
    """Apply every archive rule to one document record. Pure function, no database access."""
    created = date.fromisoformat(row["created_date"])
    age_years = round((as_of - created).days / 365.25, 2)
    reasons: list[PolicyReason] = []

    if row["location"] == "archived":
        reasons.append(PolicyReason(code="ALREADY_ARCHIVED", message="Document is already archived."))

    if row["legal_hold"]:
        reasons.append(PolicyReason(code="LEGAL_HOLD", message="Document is under legal hold and cannot be moved."))

    issues = find_issues(row)
    if issues:
        fields = ", ".join(issue.field for issue in issues)
        reasons.append(PolicyReason(code="METADATA_INCOMPLETE", message=f"Missing mandatory metadata: {fields}."))

    if row["status"] not in ARCHIVABLE_STATUSES:
        reasons.append(PolicyReason(code="STATUS_NOT_ARCHIVABLE", message=f"Status '{row['status']}' cannot be archived (needs approved or superseded)."))

    if (as_of - created).days / 365.25 < ACTIVE_PERIOD_YEARS:
        reasons.append(PolicyReason(code="TOO_RECENT", message=f"Document is {age_years} years old; policy requires at least {ACTIVE_PERIOD_YEARS}."))

    retention = row["retention_years"]
    retain_until = _add_years(created, retention).isoformat() if retention else None

    return PolicyDecision(
        doc_id=row["doc_id"],
        title=row["title"],
        project=row["project"],
        eligible=not reasons,
        age_years=age_years,
        retain_until=retain_until,
        reasons=reasons,
    )


def get_archive_candidates(params: CandidatesInput) -> CandidatesReport:
    as_of = params.as_of or date.today()
    clauses: list[str] = []
    args: list[str] = []

    if params.project:
        clauses.append("project LIKE ?")
        args.append(f"%{params.project}%")
    if params.doc_ids:
        clauses.append(f"doc_id IN ({','.join('?' * len(params.doc_ids))})")
        args.extend(params.doc_ids)

    clause, extra = visibility_filter(params.viewer_id)
    clauses.append(clause)
    args.extend(extra)
    where = " AND ".join(clauses) if clauses else "1 = 1"
    with connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM documents WHERE {where} ORDER BY doc_id", args
        ).fetchall()

    decisions = [check_policy(row, as_of) for row in rows]
    eligible = [d for d in decisions if d.eligible]
    blocked = [d for d in decisions if not d.eligible]

    message = (
        f"Checked {len(rows)} document(s) as of {as_of}: "
        f"{len(eligible)} eligible for archival, {len(blocked)} blocked."
    )
    logger.info("get_archive_candidates -> %s", message)
    return CandidatesReport(
        as_of=as_of,
        checked=len(rows),
        eligible=eligible,
        blocked=blocked,
        message=message,
    )