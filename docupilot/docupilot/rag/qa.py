"""Grounded question answering over the knowledge base."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from docupilot.config import get_settings
from docupilot.rag.retriever import RetrievedChunk, index_exists, search

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are DocuPilot, an enterprise document intelligence assistant.
Answer the question using ONLY the numbered context passages provided.
- Cite the passages you used like [1] or [2].
- If the context does not contain the answer, reply exactly: "I don't know based on the available documents."
- Be concise."""


@dataclass
class Answer:
    text: str
    sources: list[RetrievedChunk]
    prompt_tokens: int = 0
    completion_tokens: int = 0


@lru_cache
def get_llm() -> ChatOpenAI:
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing. Set it in .env")
    return ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.openai_api_key,
        temperature=0,
    )


def format_context(chunks: list[RetrievedChunk]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, start=1):
        page = f", page {chunk.page}" if chunk.page else ""
        parts.append(f"[{i}] (source: {chunk.source}{page})\n{chunk.content}")
    return "\n\n".join(parts)


def answer_question(question: str, k: int | None = None) -> Answer:
    if not index_exists():
        raise FileNotFoundError("Index not found. Build it first with build_index()")

    chunks = search(question, k=k)
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(
            content=f"Context:\n{format_context(chunks)}\n\nQuestion: {question}"
        ),
    ]
    response = get_llm().invoke(messages)
    usage = response.usage_metadata or {}
    logger.info("Answered question using %d chunk(s)", len(chunks))
    return Answer(
        text=str(response.content),
        sources=chunks,
        prompt_tokens=usage.get("input_tokens", 0),
        completion_tokens=usage.get("output_tokens", 0),
    )