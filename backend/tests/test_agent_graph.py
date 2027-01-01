from langgraph.checkpoint.memory import MemorySaver

from app.db.agent_repository import InMemoryAgentStore
from app.domain.agent_graph import build_placement_agent_graph, resume_command


def test_langgraph_interrupt_and_resume_approved() -> None:
    saver = MemorySaver()
    graph = build_placement_agent_graph(checkpointer=saver)
    config = {"configurable": {"thread_id": "t-hitl-1"}}

    result = graph.invoke(
        {
            "thread_id": "t-hitl-1",
            "user_id": "u1",
            "prompt": "Update my plan for next week",
            "requested_action": "auto",
            "requires_approval_flag": True,
            "refs": {},
            "executed_steps": [],
        },
        config=config,
    )
    assert "__interrupt__" in result

    resumed = graph.invoke(resume_command("approved"), config=config)
    assert resumed["status"] == "completed"
    assert resumed["approval_decision"] == "approved"
    assert "specialist:learning_planner" in resumed["executed_steps"]


def test_langgraph_interrupt_and_resume_rejected() -> None:
    saver = MemorySaver()
    graph = build_placement_agent_graph(checkpointer=saver)
    config = {"configurable": {"thread_id": "t-hitl-2"}}

    result = graph.invoke(
        {
            "thread_id": "t-hitl-2",
            "user_id": "u1",
            "prompt": "Update my plan for next week",
            "requested_action": "auto",
            "requires_approval_flag": True,
            "refs": {},
            "executed_steps": [],
        },
        config=config,
    )
    assert "__interrupt__" in result

    resumed = graph.invoke(resume_command("rejected"), config=config)
    assert resumed["status"] == "cancelled"
    assert resumed["approval_decision"] == "rejected"


def test_approval_survives_simulated_restart() -> None:
    """Verify approval/checkpoint state survives store re-instantiation via serialized snapshot."""
    store_before = InMemoryAgentStore()
    approval = store_before.create_approval(
        user_id="user-1",
        thread_id="thread-restart-1",
        payload={"specialist": "learning_planner", "summary": "Apply update"},
    )
    snapshot = store_before.dump_snapshot()

    # Simulate process restart with a brand new store instance hydrated from persisted snapshot.
    store_after = InMemoryAgentStore.from_snapshot(snapshot)
    found = store_after.get_approval("user-1", approval.id)
    assert found is not None
    assert found.status.value == "pending"

    decided = store_after.decide_approval("user-1", approval.id, "approved")
    assert decided is not None
    assert decided.status.value == "approved"
