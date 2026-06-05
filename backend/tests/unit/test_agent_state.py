"""Unit tests for AgentState defaults and invariants."""

from uuid import uuid4

from app.agents.base import AgentState


def test_agent_state_defaults() -> None:
    state = AgentState(
        agent_id=uuid4(),
        agent_type="prosumer",
        substation_id="SUB-001",
        capacity_kw=10.0,
    )
    assert state.current_frequency_hz == 50.0
    assert state.current_voltage_v == 230.0
    assert state.grid_stability_score == 1.0
    assert state.pending_bids == []
    assert state.messages == []
    assert state.decision is None
    assert state.error is None


def test_agent_state_accepts_storage_fields() -> None:
    state = AgentState(
        agent_id=uuid4(),
        agent_type="storage",
        substation_id="SUB-002",
        capacity_kw=50.0,
        soc_pct=75.0,
    )
    assert state.soc_pct == 75.0
