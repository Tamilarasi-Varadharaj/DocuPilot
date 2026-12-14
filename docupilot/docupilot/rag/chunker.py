"""Split loaded documents into overlapping chunks for retrieval."""
from __future__ import annotations

import logging

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from docupilot.config import get_settings

logger = logging.getLogger(__name__)


def chunk_documents(
    docs: list[Document],
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[Document]:
    settings = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size or settings.chunk_size,
        chunk_overlap=settings.chunk_overlap if chunk_overlap is None else chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(docs)

    counters: dict[str, int] = {}
    for chunk in chunks:
        source = chunk.metadata.get("source", "unknown")
        index = counters.get(source, 0)
        chunk.metadata["chunk_index"] = index
        counters[source] = index + 1

    logger.info("Split %d document(s) into %d chunk(s)", len(docs), len(chunks))
    return chunks