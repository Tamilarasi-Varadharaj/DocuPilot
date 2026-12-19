"""Central, environment-driven configuration."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # From .env
    openai_api_key: str = ""
    chat_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    log_level: str = "INFO"

    # Paths
    data_dir: Path = ROOT / "data"
    docs_dir: Path = ROOT / "data" / "docs"
    mock_dir: Path = ROOT / "data" / "mock"
    index_dir: Path = ROOT / "data" / "index"
    uploads_dir: Path = ROOT / "data" / "uploads"
    repository_dir: Path = ROOT / "data" / "repository"
    active_dir: Path = ROOT / "data" / "repository" / "active"
    archived_dir: Path = ROOT / "data" / "repository" / "archived"
    db_path: Path = ROOT / "data" / "docupilot.db"
    checkpoint_db_path: Path = ROOT / "data" / "checkpoints.db"

    # RAG
    chunk_size: int = 800
    chunk_overlap: int = 120
    top_k: int = 4
    max_archive_batch: int = 25

    def ensure_dirs(self) -> None:
        for path in (
            self.data_dir,
            self.docs_dir,
            self.mock_dir,
            self.index_dir,
            self.uploads_dir,
            self.repository_dir,
            self.active_dir,
            self.archived_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings