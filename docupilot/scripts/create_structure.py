#!/usr/bin/env python3
"""Creates the empty DocuPilot project structure (folders + empty files).

Usage:
    python template.py              # creates ./docupilot
    python template.py my_folder    # creates ./my_folder

Existing files are never overwritten.
"""
import sys
from pathlib import Path

DIRS = [
    "data/docs",
    "data/mock",
    "data/index",
    "data/uploads",
]

FILES = [
    # root
    "README.md",
    "requirements.txt",
    ".env.example",
    # core package
    "docupilot/__init__.py",
    "docupilot/config.py",
    "docupilot/db.py",
    "docupilot/logging_setup.py",
    # rag
    "docupilot/rag/__init__.py",
    "docupilot/rag/loader.py",
    "docupilot/rag/chunker.py",
    "docupilot/rag/embeddings.py",
    "docupilot/rag/retriever.py",
    # mcp tools
    "docupilot/mcp_server/__init__.py",
    "docupilot/mcp_server/server.py",
    "docupilot/mcp_server/mock_data.py",
    # agent
    "docupilot/agent/__init__.py",
    "docupilot/agent/state.py",
    "docupilot/agent/nodes.py",
    "docupilot/agent/graph.py",
    # approval
    "docupilot/approval/__init__.py",
    "docupilot/approval/gate.py",
    # observability
    "docupilot/observability/__init__.py",
    "docupilot/observability/tracker.py",
    # ui, scripts, tests
    "ui/app.py",
    "scripts/check_env.py",
    "tests/test_config.py",
    "tests/test_db.py",
    "tests/test_rag.py",
    "tests/test_agent.py",
    # keep empty data folders in git
    "data/index/.gitkeep",
    "data/uploads/.gitkeep",
]


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "docupilot")

    for d in DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)

    for f in FILES:
        path = root / f
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            print(f"skip    {f}")
        else:
            path.touch()
            print(f"create  {f}")

    print(f"\nStructure ready at: {root.resolve()}")


if __name__ == "__main__":
    main()