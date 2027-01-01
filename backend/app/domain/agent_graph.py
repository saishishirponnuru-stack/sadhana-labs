from __future__ import annotations

from typing import Any, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.domain.agent import (
    STATE_VERSION,
    SpecialistInput,
    SpecialistName,
    make_idempotency_key,
    needs_human_approval,
    route_deterministic,
    run_deterministic_specialist,
)


class GraphState(TypedDict, total=False):
    """Typed LangGraph state containing IDs/refs and metadata only."""

    state_version: int
    thread_id: str
    user_id: str
    prompt: str
    requested_action: str
    requires_approval_flag: bool
    refs: dict[str, str]
    routed_specialist: SpecialistName
    needs_approval: bool
    approval_decision: Literal["approved", "rejected"] | None
    executed_steps: list[str]
    summary: str
    recommendations: list[str]
    citations: list[str]
    degraded: bool
    degradation_reason: str | None
    status: str


def _route_node(state: GraphState) -> dict[str, Any]:
    specialist = route_deterministic(
        state.get("prompt", ""),
        state.get("requested_action", "auto"),
    )
    require_app = needs_human_approval(
        state.get("prompt", ""),
        state.get("requires_approval_flag", False),
        specialist,
    )
    steps = list(state.get("executed_steps", []))
    steps.append("route")
    return {
        "state_version": STATE_VERSION,
        "routed_specialist": specialist,
        "needs_approval": require_app,
        "executed_steps": steps,
        "status": "running",
    }


def _approval_node(state: GraphState) -> dict[str, Any]:
    specialist = state.get("routed_specialist", "career_intelligence")
    decision_raw = interrupt(
        {
            "thread_id": state.get("thread_id", ""),
            "specialist": specialist,
            "summary": f"Approve action proposed by {specialist}.",
            "refs": state.get("refs", {}),
        }
    )
    decision: Literal["approved", "rejected"] = (
        "approved" if decision_raw == "approved" else "rejected"
    )
    steps = list(state.get("executed_steps", []))
    steps.append(f"approval:{decision}")
    return {
        "approval_decision": decision,
        "executed_steps": steps,
        "status": "cancelled" if decision == "rejected" else "running",
    }


def _specialist_node(state: GraphState) -> dict[str, Any]:
    if state.get("approval_decision") == "rejected":
        steps = list(state.get("executed_steps", []))
        steps.append("cancelled")
        return {
            "status": "cancelled",
            "summary": "Approval rejected. Thread cancelled without modifying user data.",
            "recommendations": [],
            "citations": [],
            "executed_steps": steps,
        }

    specialist = state.get("routed_specialist", "career_intelligence")
    thread_id = state.get("thread_id", "")
    refs = state.get("refs", {})
    idem_key = make_idempotency_key(
        thread_id,
        specialist,
        {"action": state.get("requested_action", "auto"), "refs": refs},
    )
    out = run_deterministic_specialist(
        SpecialistInput(
            specialist=specialist,
            user_id=state.get("user_id", ""),
            prompt=state.get("prompt", ""),
            state_version=STATE_VERSION,
            refs=refs,
            idempotency_key=idem_key,
        )
    )
    steps = list(state.get("executed_steps", []))
    steps.append(f"specialist:{specialist}")
    return {
        "status": "completed",
        "summary": out.summary,
        "recommendations": out.recommendations,
        "citations": out.citations,
        "degraded": out.degraded,
        "degradation_reason": out.degradation_reason,
        "executed_steps": steps,
    }


def _after_route(state: GraphState) -> Literal["approval", "specialist"]:
    return "approval" if state.get("needs_approval") else "specialist"


def build_placement_agent_graph(
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> Any:
    """Compile the real LangGraph StateGraph for PlacementIntelligenceAgent."""
    builder: StateGraph[GraphState] = StateGraph(GraphState)
    builder.add_node("route", _route_node)
    builder.add_node("approval", _approval_node)
    builder.add_node("specialist", _specialist_node)
    builder.add_edge(START, "route")
    builder.add_conditional_edges(
        "route",
        _after_route,
        {"approval": "approval", "specialist": "specialist"},
    )
    builder.add_edge("approval", "specialist")
    builder.add_edge("specialist", END)
    return builder.compile(checkpointer=checkpointer or MemorySaver())


def resume_command(decision: Literal["approved", "rejected"]) -> Command[Any]:
    return Command(resume=decision)
