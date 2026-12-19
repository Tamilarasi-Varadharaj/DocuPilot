"""Unit tests for the deterministic rules. No LLM, database or API key needed.

Run from the project root:  python -m pytest -q
"""
from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from docupilot.agent.nodes import ungrounded_ids
from docupilot.tools.access_control import evaluate_access
from docupilot.tools.document_search import DocumentRecord, _latest_approved
from docupilot.tools.duplicate_detector import _comparable
from docupilot.tools.metadata_validator import find_issues
from docupilot.tools.policy_checker import check_policy

AS_OF = date(2026, 12, 17)


def doc_row(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = dict(
        doc_id="D100", title="Test document", doc_type="Contract", project="Project Apollo",
        department="Legal", owner="Meera Iyer", status="approved", version=1,
        confidentiality="internal", created_date="2019-05-02", retention_years=5,
        legal_hold=0, location="active",
    )
    row.update(overrides)
    return row


def codes(decision) -> list[str]:
    return [reason.code for reason in decision.reasons]


# ------------------------------------------------------------- archive policy
def test_old_approved_document_is_eligible():
    decision = check_policy(doc_row(), AS_OF)
    assert decision.eligible
    assert decision.retain_until == "2024-05-02"


def test_superseded_document_is_eligible():
    assert check_policy(doc_row(status="superseded"), AS_OF).eligible


def test_legal_hold_blocks_archival():
    assert codes(check_policy(doc_row(legal_hold=1), AS_OF)) == ["LEGAL_HOLD"]


def test_draft_and_recent_reports_both_reasons():
    decision = check_policy(doc_row(status="draft", created_date="2025-11-05"), AS_OF)
    assert not decision.eligible
    assert set(codes(decision)) == {"STATUS_NOT_ARCHIVABLE", "TOO_RECENT"}


def test_already_archived_is_blocked():
    assert "ALREADY_ARCHIVED" in codes(check_policy(doc_row(location="archived"), AS_OF))


@pytest.mark.parametrize("field", ["project", "doc_type", "owner", "department", "retention_years"])
def test_missing_metadata_blocks_archival(field):
    decision = check_policy(doc_row(**{field: None}), AS_OF)
    assert "METADATA_INCOMPLETE" in codes(decision)


def test_one_day_short_of_three_years_is_blocked():
    assert "TOO_RECENT" in codes(check_policy(doc_row(created_date="2023-12-18"), AS_OF))


def test_exactly_three_years_is_allowed():
    assert check_policy(doc_row(created_date="2023-12-17"), AS_OF).eligible


# ------------------------------------------------------------- metadata rules
def test_complete_metadata_has_no_issues():
    assert find_issues(doc_row()) == []


def test_missing_project_is_high_severity():
    issues = find_issues(doc_row(project=None))
    assert [(i.field, i.severity) for i in issues] == [("project", "high")]


def test_blank_string_counts_as_missing():
    assert [i.field for i in find_issues(doc_row(owner="   "))] == ["owner"]


# ------------------------------------------------------------- access control
EMPLOYEE = {"role": "employee", "department": "Finance", "name": "Rahul Menon"}


@pytest.mark.parametrize(
    ("user", "doc", "allowed"),
    [
        ({"role": "admin", "department": "IT", "name": "A"}, {"confidentiality": "confidential", "department": "Legal", "owner": "X"}, True),
        ({"role": "records_manager", "department": "Legal", "name": "M"}, {"confidentiality": "confidential", "department": "HR", "owner": "X"}, True),
        (EMPLOYEE, {"confidentiality": "public", "department": "Legal", "owner": "X"}, True),
        (EMPLOYEE, {"confidentiality": "confidential", "department": "Finance", "owner": "X"}, True),
        (EMPLOYEE, {"confidentiality": "internal", "department": "Legal", "owner": "Rahul Menon"}, True),
        (EMPLOYEE, {"confidentiality": "confidential", "department": "Legal", "owner": "X"}, False),
        (EMPLOYEE, {"confidentiality": "internal", "department": "HR", "owner": "X"}, False),
        (EMPLOYEE, {"confidentiality": "internal", "department": None, "owner": None}, False),
    ],
)
def test_access_rules(user, doc, allowed):
    assert evaluate_access(user, doc)[0] is allowed


# --------------------------------------------------------- search and duplicates
def record(doc_id: str, version: int, file_hash: str, doc_type: str = "Vendor Agreement") -> DocumentRecord:
    return DocumentRecord(
        doc_id=doc_id, title=doc_id, doc_type=doc_type, project="Project Apollo",
        department="Legal", owner="Meera Iyer", status="approved", version=version,
        confidentiality="confidential", file_name=f"{doc_id}.txt", file_hash=file_hash,
        created_date="2023-06-20", retention_years=7, legal_hold=False, location="active",
        archived_at=None,
    )


def test_latest_approved_picks_highest_version_and_skips_exact_copies():
    records = [
        record("D001", 1, "h1"),
        record("D003", 3, "h3"),
        record("D028", 3, "h3"),  # exact copy of D003
        record("D010", 1, "h10", doc_type="Contract"),
    ]
    assert [d.doc_id for d in _latest_approved(records)] == ["D003", "D010"]


def test_only_same_project_type_and_version_are_comparable():
    a = doc_row(version=1)
    assert _comparable(a, doc_row(version=1))
    assert not _comparable(a, doc_row(version=2))
    assert not _comparable(a, doc_row(doc_type="NDA"))
    assert not _comparable(doc_row(project=None), doc_row(project=None))


# -------------------------------------------------------------- grounding check
def test_invented_id_is_flagged():
    result = {"documents": [{"doc_id": "D003"}]}
    assert ungrounded_ids("D003 and D777 found", result, "") == ["D777"]


def test_ids_from_the_tool_result_are_allowed():
    assert ungrounded_ids("D003 found", {"documents": [{"doc_id": "D003"}]}, "") == []


def test_ids_typed_by_the_user_are_allowed():
    assert ungrounded_ids("D998 was not found", {}, "Archive D998") == []