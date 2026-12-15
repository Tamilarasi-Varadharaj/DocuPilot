"""detect_duplicates tool: exact duplicates by hash, possible duplicates by text similarity."""
from __future__ import annotations

import logging
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path
from typing import Any, Mapping

from pydantic import BaseModel, Field  # pyright: ignore[reportMissingImports]

from docupilot.config import get_settings
from docupilot.db import connect
from docupilot.tools.access_control import visibility_filter

logger = logging.getLogger(__name__)

# Measured on the seeded data: the real near-duplicate scores 0.99, while different
# documents built from the same template score 0.93-0.97. Tune for your own documents.
SIMILARITY_THRESHOLD = 0.98


class DuplicateInput(BaseModel):
    project: str | None = Field(None, description="Limit the check to one project")
    include_possible: bool = Field(
        True, description="Also report near-duplicates (similar text, different file hash)"
    )
    similarity_threshold: float = Field(SIMILARITY_THRESHOLD, ge=0.5, le=1.0),
    viewer_id: str | None = Field(None, description="Set by the system: limit results to what this user may see")


class ExactDuplicateGroup(BaseModel):
    file_hash: str
    doc_ids: list[str]
    titles: list[str]
    suggested_keep: str
    suggested_duplicates: list[str]


class PossibleDuplicatePair(BaseModel):
    doc_id_a: str
    doc_id_b: str
    title_a: str
    title_b: str
    similarity: float
    reason: str


class DuplicateReport(BaseModel):
    checked: int
    exact_groups: list[ExactDuplicateGroup]
    possible_pairs: list[PossibleDuplicatePair]
    message: str


def _read_text(row: Mapping[str, Any]) -> str:
    settings = get_settings()
    folder = settings.archived_dir if row["location"] == "archived" else settings.active_dir
    path = Path(folder) / row["file_name"]
    return path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""


def _comparable(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    """Only documents of the same project, type and version can be duplicates.
    Different versions of a document are expected, so they are not compared."""
    return (
        a["project"] is not None
        and a["doc_type"] is not None
        and a["project"] == b["project"]
        and a["doc_type"] == b["doc_type"]
        and a["version"] == b["version"]
    )


def detect_duplicates(params: DuplicateInput) -> DuplicateReport:
    clauses, args = [], []
    if params.project:
        clauses.append("project LIKE ?")
        args.append(f"%{params.project}%")
    clause, extra = visibility_filter(params.viewer_id)
    clauses.append(clause)
    args.extend(extra)
    where = " AND ".join(clauses) if clauses else "1 = 1"

    with connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM documents WHERE {where} ORDER BY doc_id", args
        ).fetchall()

    # 1. Exact duplicates: identical file hash
    by_hash: dict[str, list[Mapping[str, Any]]] = {}
    for row in rows:
        by_hash.setdefault(row["file_hash"], []).append(row)

    exact_groups = [
        ExactDuplicateGroup(
            file_hash=file_hash,
            doc_ids=[r["doc_id"] for r in group],
            titles=[r["title"] for r in group],
            suggested_keep=group[0]["doc_id"],
            suggested_duplicates=[r["doc_id"] for r in group[1:]],
        )
        for file_hash, group in by_hash.items()
        if len(group) > 1
    ]

    # 2. Possible duplicates: very similar text, different hash
    possible_pairs: list[PossibleDuplicatePair] = []
    if params.include_possible:
        texts = {row["doc_id"]: _read_text(row) for row in rows}
        for a, b in combinations(rows, 2):
            if a["file_hash"] == b["file_hash"] or not _comparable(a, b):
                continue
            matcher = SequenceMatcher(None, texts[a["doc_id"]], texts[b["doc_id"]], autojunk=False)
            if matcher.quick_ratio() < params.similarity_threshold:
                continue
            ratio = matcher.ratio()
            if ratio >= params.similarity_threshold:
                possible_pairs.append(
                    PossibleDuplicatePair(
                        doc_id_a=a["doc_id"],
                        doc_id_b=b["doc_id"],
                        title_a=a["title"],
                        title_b=b["title"],
                        similarity=round(ratio, 3),
                        reason="Same project, type and version with near-identical text. Needs human review.",
                    )
                )
        possible_pairs.sort(key=lambda p: -p.similarity)

    message = (
        f"Checked {len(rows)} document(s): {len(exact_groups)} exact duplicate group(s), "
        f"{len(possible_pairs)} possible duplicate pair(s)."
    )
    logger.info("detect_duplicates -> %s", message)
    return DuplicateReport(
        checked=len(rows),
        exact_groups=exact_groups,
        possible_pairs=possible_pairs,
        message=message,
    )