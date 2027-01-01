from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from time import perf_counter
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.errors import APIError
from app.core.security import get_current_user_id
from app.db.agent_repository import (
    AgentRunRecord,
    ApprovalRecord,
    InMemoryAgentStore,
    get_agent_store,
)
from app.domain.agent import (
    AgentRequest,
    AgentState,
    ApprovalStatus,
    RunStatus,
    SpecialistInput,
    check_daily_budget,
    make_idempotency_key,
    needs_human_approval,
    new_thread_id,
    route_deterministic,
    run_deterministic_specialist,
)

router = APIRouter(tags=["agent"])


def _sse_event(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _selected_model(settings: Settings, tier: Literal["default", "quality"]) -> tuple[str, int]:
    if tier == "quality":
        return (
            settings.gemini_quality_model or "unconfigured-quality-model",
            settings.llm_daily_budget_quality,
        )
    return (
        settings.gemini_default_model or "unconfigured-default-model",
        settings.llm_daily_budget_default,
    )


@router.post("/agent/run")
async def run_agent(
    payload: AgentRequest,
    request: Request,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    settings: Annotated[Settings, Depends(get_settings)],
    store: Annotated[InMemoryAgentStore, Depends(get_agent_store)],
) -> StreamingResponse:
    """Run PlacementIntelligenceAgent with deterministic routing, SSE heartbeat, and HITL."""
    user_id = str(current_user_id)
    thread_id = payload.thread_id or new_thread_id("agent")
    started = perf_counter()

    refs: dict[str, str] = {}
    if payload.target_role_id:
        refs["target_role_id"] = payload.target_role_id
    if payload.company_id:
        refs["company_id"] = payload.company_id
    if payload.repo_id:
        refs["repo_id"] = payload.repo_id
    if payload.problem_id:
        refs["problem_id"] = payload.problem_id

    specialist = route_deterministic(payload.prompt, payload.requested_action)
    model_name, daily_budget = _selected_model(settings, payload.model_tier)
    used_today = store.get_daily_usage(user_id, model_name)
    quota = check_daily_budget(
        used_today=used_today,
        daily_budget=daily_budget,
        model_name=model_name,
        llm_calls_in_run=0,
        max_calls_per_run=settings.llm_max_calls_per_run,
    )

    state = AgentState(
        thread_id=thread_id,
        user_id=user_id,
        status=RunStatus.RUNNING,
        routed_specialist=specialist,
        requested_action=payload.requested_action,
        refs=refs,
        executed_steps=["route"],
    )
    store.save_checkpoint(state)

    run_record = AgentRunRecord(
        id=str(uuid4()),
        user_id=user_id,
        thread_id=thread_id,
        kind=specialist,
        status=RunStatus.RUNNING,
        input={"requested_action": payload.requested_action, "refs": refs},
    )
    store.save_run(run_record)

    async def event_stream() -> AsyncIterator[str]:
        yield _sse_event(
            "progress",
            {
                "thread_id": thread_id,
                "run_id": run_record.id,
                "step": "route",
                "specialist": specialist,
                "state_version": state.state_version,
                "tracing_enabled": bool(
                    settings.langchain_tracing_v2 and settings.langchain_api_key
                ),
            },
        )
        yield ": heartbeat\n\n"
        await asyncio.sleep(0)

        if await request.is_disconnected():
            state.status = RunStatus.CANCELLED
            store.save_checkpoint(state)
            run_record.status = RunStatus.CANCELLED
            store.save_run(run_record)
            return

        require_approval = needs_human_approval(
            payload.prompt, payload.requires_approval, specialist
        )
        if require_approval:
            approval = store.create_approval(
                user_id=user_id,
                thread_id=thread_id,
                payload={
                    "specialist": specialist,
                    "requested_action": payload.requested_action,
                    "summary": f"Approve action proposed by {specialist}.",
                    "refs": refs,
                },
            )
            state.status = RunStatus.INTERRUPTED
            state.pending_approval_id = approval.id
            state.executed_steps.append("interrupt_approval")
            store.save_checkpoint(state)

            run_record.status = RunStatus.INTERRUPTED
            run_record.output = {"approval_id": approval.id, "specialist": specialist}
            run_record.latency_ms = int((perf_counter() - started) * 1000)
            store.save_run(run_record)

            yield _sse_event(
                "approval_required",
                {
                    "thread_id": thread_id,
                    "run_id": run_record.id,
                    "approval_id": approval.id,
                    "specialist": specialist,
                    "expires_at": approval.expires_at.isoformat(),
                    "message": "Paused for human approval before applying changes.",
                },
            )
            return

        idem_key = make_idempotency_key(
            thread_id,
            specialist,
            {"action": payload.requested_action, "refs": refs},
        )
        spec_output = run_deterministic_specialist(
            SpecialistInput(
                specialist=specialist,
                user_id=user_id,
                prompt=payload.prompt,
                refs=refs,
                idempotency_key=idem_key,
            )
        )
        store.mark_executed(idem_key)

        degraded = not quota.allowed or settings.gemini_api_key is None
        degradation_reason = (
            quota.reason
            if not quota.allowed
            else (
                "LLM provider not configured; served deterministic specialist response."
                if settings.gemini_api_key is None
                else None
            )
        )

        state.status = RunStatus.COMPLETED
        state.executed_steps.append(f"specialist:{specialist}")
        state.degraded = degraded
        state.degradation_reason = degradation_reason
        state.output_summary = spec_output.summary
        state.recommendations = spec_output.recommendations
        state.citations = spec_output.citations
        store.save_checkpoint(state)

        run_record.status = RunStatus.COMPLETED
        run_record.output = {
            "specialist": specialist,
            "summary": spec_output.summary,
            "recommendations": spec_output.recommendations,
            "citations": spec_output.citations,
            "degraded": degraded,
            "degradation_reason": degradation_reason,
            "used_llm": False,
        }
        run_record.latency_ms = int((perf_counter() - started) * 1000)
        store.save_run(run_record)

        yield _sse_event(
            "result",
            {
                "thread_id": thread_id,
                "run_id": run_record.id,
                "specialist": specialist,
                "summary": spec_output.summary,
                "recommendations": spec_output.recommendations,
                "citations": spec_output.citations,
                "degraded": degraded,
                "degradation_reason": degradation_reason,
                "used_llm": False,
                "latency_ms": run_record.latency_ms,
            },
        )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]


class ApprovalDecisionResponse(BaseModel):
    approval: ApprovalRecord
    thread_id: str
    run_status: RunStatus
    resumed_summary: str


@router.get("/approvals", response_model=list[ApprovalRecord])
async def list_approvals(
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryAgentStore, Depends(get_agent_store)],
    status: ApprovalStatus | None = None,
) -> list[ApprovalRecord]:
    return store.list_approvals(str(current_user_id), status=status)


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalDecisionResponse)
async def decide_approval(
    approval_id: str,
    body: ApprovalDecisionRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryAgentStore, Depends(get_agent_store)],
) -> ApprovalDecisionResponse:
    user_id = str(current_user_id)
    approval = store.decide_approval(user_id, approval_id, body.decision)
    if approval is None:
        raise APIError(
            status_code=404,
            code="approval_not_found",
            message="Approval request not found.",
        )

    state = store.get_checkpoint(user_id, approval.thread_id)
    if body.decision == "approved":
        summary = "Approval granted. Thread resumed and deterministic action recorded."
        next_status = RunStatus.COMPLETED
    else:
        summary = "Approval rejected. Thread cancelled without modifying user data."
        next_status = RunStatus.CANCELLED

    if state is not None:
        state.approval_decision = body.decision
        state.status = next_status
        state.pending_approval_id = None
        state.executed_steps.append(f"resume:{body.decision}")
        state.output_summary = summary
        store.save_checkpoint(state)

    return ApprovalDecisionResponse(
        approval=approval,
        thread_id=approval.thread_id,
        run_status=next_status,
        resumed_summary=summary,
    )
