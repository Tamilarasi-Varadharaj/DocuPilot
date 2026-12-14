"""OpenAI embeddings factory."""
from __future__ import annotations

from functools import lru_cache

from langchain_openai import OpenAIEmbeddings

from docupilot.config import get_settings


@lru_cache
def get_embeddings() -> OpenAIEmbeddings:
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing. Set it in .env")
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
    )