"""Generate the synthetic document repository, metadata and demo users.

Run from the project root:
    python -m docupilot.seed_data

Resets users, documents, archive requests and audit logs, and rewrites the
sample files in data/repository/active and data/repository/archived.
"""
from __future__ import annotations

import hashlib
import logging

from docupilot.config import get_settings
from docupilot.db import connect, init_db, table_counts
from docupilot.logging_setup import setup_logging

logger = logging.getLogger(__name__)

USERS = [
    ("U001", "Admin User", "admin", "IT"),
    ("U002", "Meera Iyer", "records_manager", "Legal"),
    ("U003", "Rahul Menon", "employee", "Finance"),
    ("U004", "Kavya Rao", "employee", "HR"),
    ("U005", "Arun Kumar", "employee", "Engineering"),
]

VENDORS = {
    "Project Apollo": "Nexora Systems Ltd",
    "Project Helios": "Brightline Cloud Inc",
    "Project Orion": "Talentwise HR Services",
}


def _d(doc_id, file_name, title, doc_type, project, department, owner, status,
       version, confidentiality, created, retention, legal_hold=0,
       location="active", archived_at=None, same_as=None, tweak=None) -> dict:
    # locals() holds exactly the arguments here, so this builds a dict from them
    return dict(locals())


DOCUMENTS = [
    # --- Project Apollo: versions, legal hold, archive candidates ---
    _d("D001", "apollo_vendor_agreement_v1.txt", "Apollo Vendor Agreement v1", "Vendor Agreement", "Project Apollo", "Legal", "Meera Iyer", "superseded", 1, "confidential", "2021-03-10", 7),
    _d("D002", "apollo_vendor_agreement_v2.txt", "Apollo Vendor Agreement v2", "Vendor Agreement", "Project Apollo", "Legal", "Meera Iyer", "superseded", 2, "confidential", "2022-01-15", 7),
    _d("D003", "apollo_vendor_agreement_v3.txt", "Apollo Vendor Agreement v3", "Vendor Agreement", "Project Apollo", "Legal", "Meera Iyer", "approved", 3, "confidential", "2023-06-20", 7),
    _d("D004", "apollo_vendor_agreement_v4_draft.txt", "Apollo Vendor Agreement v4 (Draft)", "Vendor Agreement", "Project Apollo", "Legal", "Meera Iyer", "draft", 4, "confidential", "2024-11-05", 7),
    _d("D005", "apollo_service_contract_2019.txt", "Apollo Service Contract 2019", "Contract", "Project Apollo", "Legal", "Meera Iyer", "approved", 1, "confidential", "2019-05-02", 5),
    _d("D006", "apollo_nda_2019.txt", "Apollo Mutual NDA 2019", "NDA", "Project Apollo", "Legal", "Meera Iyer", "approved", 1, "confidential", "2019-04-18", 5),
    _d("D007", "apollo_dispute_correspondence_2020.txt", "Apollo Vendor Dispute Correspondence", "Correspondence", "Project Apollo", "Legal", "Meera Iyer", "approved", 1, "confidential", "2020-09-12", 7, legal_hold=1),
    _d("D008", "apollo_sow_2020.txt", "Apollo Statement of Work 2020", "Statement of Work", "Project Apollo", "Procurement", "Arun Kumar", "approved", 1, "internal", "2020-02-20", 5),
    _d("D009", "apollo_kickoff_minutes_2025.txt", "Apollo Phase 2 Kickoff Minutes", "Meeting Minutes", "Project Apollo", "Procurement", "Arun Kumar", "approved", 1, "internal", "2025-03-01", 3),
    _d("D010", "apollo_master_contract_2015.txt", "Apollo Master Contract 2015", "Contract", "Project Apollo", "Legal", "Meera Iyer", "approved", 1, "confidential", "2015-01-20", 7, location="archived", archived_at="2022-03-01"),
    # --- Project Helios: exact duplicate pair ---
    _d("D011", "helios_budget_report_2021.txt", "Helios Budget Report FY2021", "Report", "Project Helios", "Finance", "Rahul Menon", "approved", 1, "internal", "2021-01-31", 5),
    _d("D012", "helios_invoice_0042.txt", "Helios Invoice 0042", "Invoice", "Project Helios", "Finance", "Rahul Menon", "approved", 1, "internal", "2022-05-14", 7),
    _d("D013", "helios_invoice_0042_copy.txt", "Helios Invoice 0042 (copy)", "Invoice", "Project Helios", "Finance", "Rahul Menon", "approved", 1, "internal", "2022-05-14", 7, same_as="D012"),
    _d("D014", "helios_architecture_spec_2024.txt", "Helios Architecture Specification", "Specification", "Project Helios", "IT", "Arun Kumar", "approved", 1, "internal", "2024-08-09", 10),
    _d("D015", "helios_vendor_agreement_2020.txt", "Helios Vendor Agreement", "Vendor Agreement", "Project Helios", "Legal", "Meera Iyer", "approved", 1, "confidential", "2020-10-05", 7),
    _d("D016", "helios_status_report_q1_2025.txt", "Helios Q1 2025 Status Report", "Report", "Project Helios", "IT", "Arun Kumar", "in_review", 1, "internal", "2025-04-10", 3),
    # --- Project Orion: versions, confidential, near-duplicate pair ---
    _d("D017", "orion_hr_policy_v1.txt", "Orion HR Policy v1", "Policy", "Project Orion", "HR", "Kavya Rao", "superseded", 1, "internal", "2018-06-01", 10),
    _d("D018", "orion_hr_policy_v2.txt", "Orion HR Policy v2", "Policy", "Project Orion", "HR", "Kavya Rao", "approved", 2, "internal", "2023-09-15", 10),
    _d("D019", "orion_employee_handbook_2022.txt", "Orion Employee Handbook", "Policy", "Project Orion", "HR", "Kavya Rao", "approved", 1, "internal", "2022-01-10", 10),
    _d("D020", "orion_salary_review_2019.txt", "Orion Salary Review 2019", "Report", "Project Orion", "HR", "Kavya Rao", "approved", 1, "confidential", "2019-12-01", 7),
    _d("D021", "orion_meeting_minutes_2024_03.txt", "Orion Steering Minutes March 2024", "Meeting Minutes", "Project Orion", "HR", "Kavya Rao", "approved", 1, "internal", "2024-03-12", 3),
    _d("D022", "orion_meeting_minutes_2024_03_final.txt", "Orion Steering Minutes March 2024 (Final)", "Meeting Minutes", "Project Orion", "HR", "Kavya Rao", "approved", 1, "internal", "2024-03-12", 3, same_as="D021", tweak=("first week", "second week")),
    # --- Missing mandatory metadata ---
    _d("D023", "untitled_contract_scan_001.txt", "Untitled Contract Scan 001", None, None, None, None, "draft", 1, "internal", "2022-08-02", None),
    _d("D024", "vendor_agreement_unknown_project.txt", "Vendor Agreement (Project Unknown)", "Vendor Agreement", None, "Legal", None, "approved", 1, "confidential", "2021-11-09", 7),
    _d("D025", "finance_summary_final.txt", "Finance Summary Final", "Report", "Project Helios", None, None, "approved", 1, "internal", "2023-03-30", 5),
    _d("D026", "contract_amendment_2.txt", "Contract Amendment 2", "Contract", None, "Legal", "Rahul Menon", "approved", 1, "confidential", "2020-07-14", 5),
    # --- Other ---
    _d("D027", "corporate_security_policy_2023.txt", "Corporate Security Policy", "Policy", "Corporate Policies", "IT", "Admin User", "approved", 1, "public", "2023-04-01", 10),
    _d("D028", "apollo_vendor_agreement_v3_copy.txt", "Apollo Vendor Agreement v3 (copy)", "Vendor Agreement", "Project Apollo", "Legal", "Meera Iyer", "approved", 3, "confidential", "2023-06-20", 7, same_as="D003"),
    _d("D029", "orion_recruitment_plan_2017.txt", "Orion Recruitment Plan 2017", "Plan", "Project Orion", "HR", "Kavya Rao", "approved", 1, "internal", "2017-02-10", 7, location="archived", archived_at="2025-01-20"),
]

TEMPLATES = {
    "Vendor Agreement": (
        "This Vendor Agreement is made between GlobalTech Solutions and {vendor} for deliverables under {project}.\n"
        "Term: 36 months from the effective date of {date}. Contract value: USD {amount}. Payment terms: net 30 days.\n"
        "Scope: supply, integration and support of the agreed deliverables. Either party may terminate with 90 days written notice.\n"
        "Confidentiality: both parties protect confidential information during the term and for 5 years afterwards.\n"
        "Governing law: State of Delaware."
    ),
    "Contract": (
        "This Service Contract is made between GlobalTech Solutions and {vendor} for services related to {project}.\n"
        "Effective date: {date}. Contract value: USD {amount}. Invoices are payable within 30 days of receipt.\n"
        "The supplier will deliver the services described in the attached schedules and meet the agreed service levels.\n"
        "Liability is limited to the fees paid in the previous 12 months. Disputes are resolved by arbitration."
    ),
    "NDA": (
        "This Mutual Non-Disclosure Agreement is made on {date} between GlobalTech Solutions and {vendor} regarding {project}.\n"
        "Each party agrees to keep the other party's confidential information secret and to use it only for evaluating the project.\n"
        "Obligations last for 5 years from the effective date. Confidential information must be returned or destroyed on request."
    ),
    "Statement of Work": (
        "Statement of Work for {project}, issued on {date} to {vendor}.\n"
        "Deliverables: requirements analysis, solution build, user acceptance testing and handover.\n"
        "Milestones: kickoff, design sign-off, build complete, go-live. Estimated effort: 1,200 hours. Budget: USD {amount}.\n"
        "Acceptance criteria are agreed with the project sponsor before each milestone payment."
    ),
    "Meeting Minutes": (
        "Meeting minutes for {project}, held on {date}.\n"
        "Attendees: project sponsor, project manager, finance lead, procurement lead.\n"
        "Decisions: the revised schedule was approved and the risk register will be reviewed monthly.\n"
        "Actions: finalize the budget forecast; confirm vendor resourcing; update the stakeholder plan.\n"
        "Next meeting: first week of the following month."
    ),
    "Invoice": (
        "Invoice from {vendor} to GlobalTech Solutions for {project}, issued on {date}.\n"
        "Description: professional services for the billing period. Amount due: USD {amount}.\n"
        "Payment is due within 30 days of the invoice date. Please quote the invoice number on all payments."
    ),
    "Report": (
        "Report for {project}, dated {date}.\n"
        "Summary: delivery is broadly on track. Spending is within 5 percent of the approved budget.\n"
        "Key risks: supplier capacity, scope change requests and integration dependencies.\n"
        "Recommendation: continue as planned and review the risks at the next steering committee."
    ),
    "Policy": (
        "Policy document for {project}, effective {date}.\n"
        "Purpose: define the rules that apply to all employees and contractors.\n"
        "Scope: applies to every department. Exceptions require written approval from the policy owner.\n"
        "Compliance is reviewed annually. Breaches are reported to the compliance team."
    ),
    "Specification": (
        "Architecture specification for {project}, version dated {date}.\n"
        "The platform uses a modular service architecture with an API gateway, a relational data store and event-based integration.\n"
        "Non-functional requirements: 99.9 percent availability, encryption at rest and in transit, audit logging of all changes."
    ),
    "Correspondence": (
        "Letter dated {date} regarding {project}.\n"
        "GlobalTech Solutions formally disputes the invoiced amounts claimed by {vendor} and requests a full account of the work performed.\n"
        "This matter has been referred to Legal. All related records must be preserved until further notice."
    ),
    "Plan": (
        "Recruitment plan for {project}, prepared {date}.\n"
        "Planned hires: 6 engineers, 2 analysts and 1 project coordinator across two quarters.\n"
        "Sourcing: internal referrals first, then agency support. Budget: USD {amount}."
    ),
}

DEFAULT_TEMPLATE = (
    "Document related to {project}, dated {date}.\n"
    "Scanned copy with no further classification. Contents require manual review."
)


def build_body(spec: dict, by_id: dict[str, dict]) -> str:
    """Return the file text. Duplicates reuse the source text."""
    if spec["same_as"]:
        text = build_body(by_id[spec["same_as"]], by_id)
        if spec["tweak"]:
            old, new = spec["tweak"]
            text = text.replace(old, new)
        return text

    template = TEMPLATES.get(spec["doc_type"], DEFAULT_TEMPLATE)
    body = template.format(
        project=spec["project"] or "the referenced project",
        vendor=VENDORS.get(spec["project"], "Unspecified Vendor"),
        date=spec["created"],
        amount=f"{100_000 + 17_500 * int(spec['doc_id'][1:]):,}",
    )
    header = (
        f"{spec['title']}\n"
        f"Document ID: {spec['doc_id']}\n"
        f"Version: {spec['version']}\n"
        f"Date: {spec['created']}\n"
        f"Status: {spec['status']}\n\n"
    )
    return header + body + "\n"


def seed() -> None:
    settings = get_settings()
    init_db()

    for folder in (settings.active_dir, settings.archived_dir):
        folder.mkdir(parents=True, exist_ok=True)
        for old_file in folder.glob("*.txt"):
            old_file.unlink()

    by_id = {spec["doc_id"]: spec for spec in DOCUMENTS}
    rows = []
    for spec in DOCUMENTS:
        content = build_body(spec, by_id)
        folder = settings.archived_dir if spec["location"] == "archived" else settings.active_dir
        (folder / spec["file_name"]).write_text(content, encoding="utf-8")
        rows.append((
            spec["doc_id"], spec["title"], spec["doc_type"], spec["project"],
            spec["department"], spec["owner"], spec["status"], spec["version"],
            spec["confidentiality"], spec["file_name"],
            hashlib.sha256(content.encode("utf-8")).hexdigest(),
            spec["created"], spec["retention"], spec["legal_hold"],
            spec["location"], spec["archived_at"],
        ))

    with connect() as conn:
        for table in ("archive_requests", "audit_logs", "documents", "users"):
            conn.execute(f"DELETE FROM {table}")
        conn.executemany(
            "INSERT INTO users (user_id, name, role, department) VALUES (?, ?, ?, ?)",
            USERS,
        )
        conn.executemany(
            """INSERT INTO documents (
                doc_id, title, doc_type, project, department, owner, status, version,
                confidentiality, file_name, file_hash, created_date, retention_years,
                legal_hold, location, archived_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
    logger.info("Seeded %d users and %d documents", len(USERS), len(rows))


if __name__ == "__main__":
    setup_logging(get_settings().log_level)
    seed()
    print(table_counts())