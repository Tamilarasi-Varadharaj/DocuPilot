"""Verify the environment. Use --live to also test the OpenAI connection."""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

# Make `docupilot` importable when running: python scripts/check_env.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REQUIRED = [
    "openai",
    "langgraph",
    "langgraph.checkpoint.sqlite",
    "langchain",
    "langchain_openai",
    "langchain_community",
    "langchain_text_splitters",
    "faiss",
    "fastmcp",
    "streamlit",
    "pydantic",
    "pydantic_settings",
    "dotenv",
    "pypdf",
    "docx",
    "tiktoken",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="make one small OpenAI call")
    args = parser.parse_args()

    failed = False

    if sys.version_info < (3, 11):
        print(f"[FAIL] Python 3.11+ required, found {sys.version.split()[0]}")
        failed = True
    else:
        print(f"[ OK ] Python {sys.version.split()[0]}")

    for module in REQUIRED:
        try:
            importlib.import_module(module)
            print(f"[ OK ] import {module}")
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] import {module}: {exc}")
            failed = True

    try:
        from docupilot.config import get_settings
        from docupilot.db import init_db, table_counts

        settings = get_settings()
        init_db()
        table_counts()
        print(f"[ OK ] database at {settings.db_path}")
        if settings.openai_api_key:
            print("[ OK ] OPENAI_API_KEY is set")
        else:
            print("[FAIL] OPENAI_API_KEY is missing (set it in .env)")
            failed = True
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] docupilot package: {exc}")
        return 1

    if args.live and not failed:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        reply = client.chat.completions.create(
            model=settings.chat_model,
            messages=[{"role": "user", "content": "Reply with the single word OK."}],
        )
        print(f"[ OK ] live call to {settings.chat_model}: {reply.choices[0].message.content!r}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())