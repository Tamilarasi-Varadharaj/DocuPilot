"""Wire the nodes into the LangGraph application, with SQLite-backed persistence."""
from __future__ import annotations

import sqlite3
from functools import lru_cache
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from docupilot.agent import nodes
from docupilot.agent.state import AgentState
from docupilot.config import get_settings


def build_graph(checkpointer):
    graph = StateGraph(AgentState)

    graph.add_node("classify", nodes.classify_node)
    graph.add_node("clarify", nodes.clarify_node)
    graph.add_node("search", nodes.search_node)
    graph.add_node("metadata", nodes.metadata_node)
    graph.add_node("duplicates", nodes.duplicates_node)
    graph.add_node("candidates", nodes.candidates_node)
    graph.add_node("retrieve", nodes.retrieve_node)
    graph.add_node("archive_request", nodes.archive_request_node)
    graph.add_node("approval", nodes.approval_node)
    graph.add_node("execute", nodes.execute_node)
    graph.add_node("respond", nodes.respond_node)

    graph.add_edge(START, "classify")
    graph.add_conditional_edges(
        "classify",
        nodes.route_after_classify,
        {name: name for name in (
            "clarify", "search", "metadata", "duplicates",
            "candidates", "retrieve", "archive_request", "respond",
        )},
    )
    for tool_node in ("search", "metadata", "duplicates", "candidates", "retrieve"):
        graph.add_edge(tool_node, "respond")

    graph.add_conditional_edges(
        "archive_request", nodes.route_after_archive_request,
        {"approval": "approval", "respond": "respond"},
    )
    graph.add_conditional_edges(
        "approval", nodes.route_after_approval,
        {"execute": "execute", "respond": "respond"},
    )
    graph.add_edge("execute", "respond")
    graph.add_edge("clarify", END)
    graph.add_edge("respond", END)

    return graph.compile(checkpointer=checkpointer)


@lru_cache
def get_graph():
    conn = sqlite3.connect(get_settings().checkpoint_db_path, check_same_thread=False)
    return build_graph(SqliteSaver(conn))


def _config(thread_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}}


def _trace_length(thread_id: str) -> int:
    snapshot = get_graph().get_state(_config(thread_id))
    return len((snapshot.values or {}).get("trace", []))


def get_snapshot(thread_id: str, trace_from: int = 0) -> dict[str, Any]:
    """Current state of a conversation: last reply, pending approval (if any), trace."""
    snapshot = get_graph().get_state(_config(thread_id))
    values = snapshot.values or {}

    pending = None
    for task in snapshot.tasks:
        for item in task.interrupts:
            pending = item.value

    messages = values.get("messages", [])
    reply = None
    if pending is None and messages and messages[-1].type == "ai":
        reply = str(messages[-1].content)

    return {
        "reply": reply,
        "pending_approval": pending,
        "trace": values.get("trace", [])[trace_from:],
        "messages": [(m.type, str(m.content)) for m in messages],
    }


def get_pending_approval(thread_id: str) -> dict[str, Any] | None:
    return get_snapshot(thread_id)["pending_approval"]


def run_turn(thread_id: str, user_id: str, text: str) -> dict[str, Any]:
    """Send one user message through the graph."""
    pending = get_pending_approval(thread_id)
    if pending:
        result = get_snapshot(thread_id)
        result["reply"] = (
            f"Archive request {pending['request_id']} is waiting for approval. "
            "Please approve or reject it first."
        )
        result["trace"] = []
        return result

    before = _trace_length(thread_id)
    get_graph().invoke(
        {"messages": [HumanMessage(content=text)], "user_id": user_id},
        _config(thread_id),
    )
    return get_snapshot(thread_id, trace_from=before)


def resume_approval(thread_id: str, approve: bool, decided_by: str | None = None) -> dict[str, Any]:
    """Continue a paused conversation after the human decision."""
    before = _trace_length(thread_id)
    get_graph().invoke(
        Command(resume={"approve": approve, "decided_by": decided_by}),
        _config(thread_id),
    )
    return get_snapshot(thread_id, trace_from=before)