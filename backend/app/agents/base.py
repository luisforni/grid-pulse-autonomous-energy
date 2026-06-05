"""Shared state and graph builder utilities for all GridPulse agents."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from langchain_core.messages import BaseMessage


@dataclass
class AgentState:
    """Shared mutable state threaded through every LangGraph node."""

    agent_id: UUID
    agent_type: str
    substation_id: str
    capacity_kw: float

    # Live telemetry
    current_power_kw: float = 0.0
    current_voltage_v: float = 230.0
    current_frequency_hz: float = 50.0
    soc_pct: float | None = None  # storage only

    # Market context
    spot_price_eur_kwh: float = 0.12
    grid_stability_score: float = 1.0
    forecast_prices: list[float] = field(default_factory=list)

    # Auction context
    auction_id: UUID | None = None
    pending_bids: list[dict[str, Any]] = field(default_factory=list)

    # LLM conversation
    messages: list[BaseMessage] = field(default_factory=list)

    # Decision output
    decision: dict[str, Any] | None = None
    error: str | None = None

    timestamp: datetime = field(default_factory=datetime.utcnow)
