"""document_qa tool: hybrid (FAISS + BM25) retrieval over documents the viewer may see.

Permission filtering happens first, so content the user cannot access never reaches ranking
or the model. Returns cited passages, or a clear not_found status.
"""
from __future__ import annotations

import logging
import re
from typing import Literal

from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi

from docupilot.rag.retriever import index_exists, load_index, search
from docupilot.tools.document_search import MAX_DISTANCE, SearchInput, _fetch

logger = logging.getLogger(__name__)

RRF_K = 60            # reciprocal rank fusion constant
SEMANTIC_K = 50       # FAISS candidates before permission filtering
BM25_CANDIDATES = 20
BM25_MIN_SCORE = 2.0  # keyword hits below this are treated as noise; calibrate on your data
TOP_PASSAGES = 5
SNIPPET_CHARS = 900

STOPWORDS = {
    "a", "an", "and", "are", "about", "as", "at", "be", "by", "do", "does", "for", "from", "how",
    "in", "is", "it", "of", "on", "or", "say", "says", "the", "to", "was", "what", "when", "which",
    "who", "with",
}


class QAInput(BaseModel):
    question: str
    project: str | None = None
    doc_type: str | None = None
    doc_id: str | None = None
    viewer_id: str | None = Field(None, description="Set by the system")


class Passage(BaseModel):
    doc_id: str
    title: str
    status: str
    location: str
    chunk_index: int | None
    page: int | None
    text: str
    semantic_distance: float | None
    bm25_score: float | None
    score: float


class QAResult(BaseModel):
    status: Literal["ok", "not_found"]
    count: int
    passages: list[Passage]
    message: str


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def _not_found(message: str) -> QAResult:
    return QAResult(status="not_found", count=0, passages=[], message=message)


def retrieve_passages(params: QAInput) -> QAResult:
    if not index_exists():
        raise FileNotFoundError("Index not found. Run index_repository() first")

    rows = _fetch(SearchInput(project=params.project, doc_type=params.doc_type,
                              viewer_id=params.viewer_id))
    if params.doc_id:
        rows = [r for r in rows if r["doc_id"] == params.doc_id.upper()]
    by_file = {r["file_name"]: r for r in rows}
    if not by_file:
        return _not_found("No accessible documents match the request.")

    # 1) semantic ranking, restricted to permitted files
    semantic: dict[tuple[str, str], tuple[int, float, dict]] = {}
    for chunk in search(params.question, k=SEMANTIC_K):
        key = (chunk.source, chunk.content)
        if chunk.source in by_file and chunk.distance <= MAX_DISTANCE and key not in semantic:
            semantic[key] = (len(semantic), chunk.distance,
                             {"chunk_index": chunk.chunk_index, "page": chunk.page})

    # 2) keyword ranking (BM25) over permitted chunks only
    keyword: dict[tuple[str, str], tuple[int, float, dict]] = {}
    store_docs = [d for d in load_index().docstore._dict.values()  # noqa: SLF001
                  if d.metadata.get("source") in by_file]
    query_tokens = _tokens(params.question)
    if store_docs and query_tokens:
        bm25 = BM25Okapi([_tokens(d.page_content) or ["_"] for d in store_docs])
        scores = bm25.get_scores(query_tokens)
        ranked = sorted(range(len(store_docs)), key=lambda i: scores[i], reverse=True)
        for i in ranked[:BM25_CANDIDATES]:
            if scores[i] < BM25_MIN_SCORE:
                break
            d = store_docs[i]
            keyword[(d.metadata["source"], d.page_content)] = (
                len(keyword), float(scores[i]),
                {"chunk_index": d.metadata.get("chunk_index"), "page": d.metadata.get("page")})

    if not semantic and not keyword:
        return _not_found("The documents you may access do not contain information on this question.")

    # 3) reciprocal rank fusion
    fused: dict[tuple[str, str], float] = {}
    for ranking in (semantic, keyword):
        for key, (rank, _, _) in ranking.items():
            fused[key] = fused.get(key, 0.0) + 1.0 / (RRF_K + rank + 1)

    passages: list[Passage] = []
    for key in sorted(fused, key=fused.get, reverse=True)[:TOP_PASSAGES]:
        source, content = key
        row = by_file[source]
        meta = (semantic.get(key) or keyword[key])[2]
        body = content[:SNIPPET_CHARS].replace("<document_content>", "").replace("</document_content>", "")
        passages.append(Passage(
            doc_id=row["doc_id"], title=row["title"], status=row["status"], location=row["location"],
            chunk_index=meta["chunk_index"], page=meta["page"],
            text=f"<document_content>\n{body}\n</document_content>",
            semantic_distance=round(semantic[key][1], 3) if key in semantic else None,
            bm25_score=round(keyword[key][1], 2) if key in keyword else None,
            score=round(fused[key], 4),
        ))
    logger.info("document_qa -> %d passage(s)", len(passages))
    return QAResult(status="ok", count=len(passages), passages=passages,
                    message=f"Found {len(passages)} relevant passage(s).")