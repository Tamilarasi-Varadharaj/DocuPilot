"""DocuPilot AI: Streamlit UI (chat, approval card, action trace, documents, audit log)."""
from __future__ import annotations

import json
import uuid

import pandas as pd
import streamlit as st

from docupilot.agent.graph import get_snapshot, resume_approval, run_turn
from docupilot.config import get_settings
from docupilot.db import connect, init_db
from docupilot.logging_setup import setup_logging
from docupilot.rag.retriever import index_exists
from docupilot.tools.archive_manager import list_archive_requests
from docupilot.tools.audit_logger import get_audit_log
from docupilot.tools.document_search import index_repository

st.set_page_config(page_title="DocuPilot AI", page_icon="🗂️", layout="wide")

settings = get_settings()
setup_logging(settings.log_level)
init_db()

EXAMPLES = [
    "Find the latest approved vendor agreement for Project Apollo",
    "Find all contracts that are missing mandatory metadata",
    "Are there any duplicate documents in Project Helios?",
    "Identify documents eligible for archival from Project Apollo",
    "Archive documents D005 and D006",
    "Retrieve the archived contract for Project Apollo",
]

if "last_trace" not in st.session_state:
    st.session_state.last_trace = []
if "tokens" not in st.session_state:
    st.session_state.tokens = {"prompt": 0, "completion": 0}


# ------------------------------------------------------------------ helpers
def load_users() -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY user_id")]


def current_thread() -> str:
    thread = st.query_params.get("thread")
    if not thread:
        thread = f"chat-{uuid.uuid4().hex[:8]}"
        st.query_params["thread"] = thread
    return thread


def new_conversation() -> None:
    st.query_params["thread"] = f"chat-{uuid.uuid4().hex[:8]}"
    st.session_state.last_trace = []


def record_trace(trace: list[dict]) -> None:
    st.session_state.last_trace = trace
    for step in trace:
        st.session_state.tokens["prompt"] += step.get("prompt_tokens", 0) or 0
        st.session_state.tokens["completion"] += step.get("completion_tokens", 0) or 0


def render_trace(trace: list[dict]) -> None:
    for i, step in enumerate(trace, start=1):
        st.markdown(f"**{i}. `{step.get('node')}`** · {step.get('duration_ms', 0)} ms")
        detail = {
            k: v for k, v in step.items()
            if k not in ("node", "duration_ms") and v not in (None, "", [], {}, 0)
        }
        if detail:
            st.json(detail, expanded=False)


def load_documents() -> pd.DataFrame:
    with connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM documents ORDER BY doc_id")]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["file_hash"] = df["file_hash"].str[:8]
    df["legal_hold"] = df["legal_hold"].astype(bool)
    return df


# ------------------------------------------------------------------ sidebar
users = load_users()
if not users:
    st.error("No users found. Run: python -m docupilot.seed_data")
    st.stop()

with st.sidebar:
    st.title("🗂️ DocuPilot AI")
    st.caption("Enterprise document intelligence and governance agent")

    page = st.radio("View", ["Assistant", "Documents", "Audit log"], label_visibility="collapsed")

    st.divider()
    user = st.selectbox(
        "Acting as",
        users,
        format_func=lambda u: f"{u['user_id']} · {u['name']} ({u['role']})",
    )
    user_id = user["user_id"]

    thread_id = current_thread()
    st.caption(f"Conversation: `{thread_id}`")
    st.caption("The ID is in the URL, so a refresh or app restart keeps the conversation.")
    if st.button("New conversation", use_container_width=True):
        new_conversation()
        st.rerun()

    st.divider()
    if not index_exists():
        st.warning("Search index not built yet.")
        if st.button("Build search index", use_container_width=True):
            with st.spinner("Indexing documents..."):
                count = index_repository()
            st.success(f"Indexed {count} chunks.")
            st.rerun()

    st.subheader("Try")
    for example in EXAMPLES:
        if st.button(example, use_container_width=True, key=f"ex-{example}"):
            st.session_state.queued_prompt = example

    st.divider()
    tokens = st.session_state.tokens
    st.metric("LLM tokens this session", f"{tokens['prompt'] + tokens['completion']:,}")
    st.caption(f"Model: {settings.chat_model}")

st.write("DEBUG: reached main area, page =", page)
# --------------------------------------------------------------- assistant
if page == "Assistant":
    st.header("Assistant")
    snapshot = get_snapshot(thread_id)

    if not snapshot["messages"]:
        st.info("Ask about documents, or pick an example in the sidebar. Archiving always needs approval.")

    for kind, content in snapshot["messages"]:
        with st.chat_message("user" if kind == "human" else "assistant"):
            st.markdown(content)

    pending = snapshot["pending_approval"]
    if pending:
        with st.container(border=True):
            st.subheader("Approval required")
            st.write(
                f"Archive request **{pending['request_id']}** from **{pending['requested_by']}** "
                f"covers {len(pending['documents'])} document(s). Nothing has been moved yet."
            )
            st.dataframe(pd.DataFrame(pending["documents"]), hide_index=True, use_container_width=True)
            if pending["skipped"]:
                with st.expander(f"{len(pending['skipped'])} document(s) left out by policy"):
                    st.dataframe(pd.DataFrame(pending["skipped"]), hide_index=True, use_container_width=True)
            st.caption(f"Your decision will be recorded as **{user['name']}** ({user['role']}).")

            col_approve, col_reject = st.columns(2)