"""Build, save, load and search the FAISS index."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from langchain_community.vectorstores import FAISS

from docupilot.config import get_settings
from docupilot.rag.chunker import chunk_documents
from docupilot.rag.embeddings import get_embeddings
from docupilot.rag.loader import load_directory, load_file

logger = logging.getLogger(__name__)

INDEX_NAME = "docupilot"

_store: FAISS | None = None


@dataclass
class RetrievedChunk:
    content: str
    source: str
    page: int | None
    chunk_index: int | None
    distance: float  # FAISS distance: lower = more similar


def index_exists() -> bool:
    return (get_settings().index_dir / f"{INDEX_NAME}.faiss").exists()


def build_index(docs_dir: Path | None = None) -> int:
    """Rebuild the index from every document in docs_dir. Returns chunk count."""
    global _store
    settings = get_settings()
    docs = load_directory(docs_dir or settings.docs_dir)
    if not docs:
        raise ValueError("No documents found to index")

    chunks = chunk_documents(docs)
    store = FAISS.from_documents(chunks, get_embeddings())
    store.save_local(str(settings.index_dir), index_name=INDEX_NAME)
    _store = store
    logger.info("Built index with %d chunk(s)", len(chunks))
    return len(chunks)


def add_files(paths: list[Path]) -> int:
    """Add new files to the existing index (or create it). Returns chunks added."""
    global _store
    docs = []
    for path in paths:
        docs.extend(load_file(Path(path)))
    if not docs:
        raise ValueError("No extractable text in the provided files")

    chunks = chunk_documents(docs)
    settings = get_settings()
    if index_exists():
        store = load_index()
        store.add_documents(chunks)
    else:
        store = FAISS.from_documents(chunks, get_embeddings())
    store.save_local(str(settings.index_dir), index_name=INDEX_NAME)
    _store = store
    logger.info("Added %d chunk(s) to index", len(chunks))
    return len(chunks)


def load_index() -> FAISS:
    global _store
    if _store is None:
        if not index_exists():
            raise FileNotFoundError("Index not found. Build it first with build_index()")
        _store = FAISS.load_local(
            str(get_settings().index_dir),
            get_embeddings(),
            index_name=INDEX_NAME,
            allow_dangerous_deserialization=True,
        )
    return _store


def search(query: str, k: int | None = None) -> list[RetrievedChunk]:
    store = load_index()
    results = store.similarity_search_with_score(query, k=k or get_settings().top_k)
    return [
        RetrievedChunk(
            content=doc.page_content,
            source=doc.metadata.get("source", "unknown"),
            page=doc.metadata.get("page"),
            chunk_index=doc.metadata.get("chunk_index"),
            distance=float(score),
        )
        for doc, score in results
    ]