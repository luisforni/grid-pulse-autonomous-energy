"""Trigger on-demand agent decisions via the REST API."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import (
    build_consumer_graph,
    build_prosumer_graph,
    build_stabilizer_graph,
    build_storage_graph,
)
from app.agents.base import AgentState
from app.core.config import get_settings
from app.db.session import get_db
from app.models.energy import GridAgent
from app.schemas.energy import AgentDecision
from app.services.price_oracle import PriceOracle

router = APIRouter(prefix="/decisions", tags=["decisions"])
settings = get_settings()
_oracle = PriceOracle(baseline_eur_kwh=settings.spot_price_baseline_eur_kwh)

_GRAPH_BUILDERS = {
    "prosumer": build_prosumer_graph,
    "consumer": build_consumer_graph,
    "storage": build_storage_graph,
    "stabilizer": build_stabilizer_graph,
}


@router.post("/{agent_id}", response_model=AgentDecision)
async def run_agent_decision(
    agent_id: UUID,
    frequency_hz: float = 50.0,
    voltage_v: float = 230.0,
    power_kw: float = 5.0,
    soc_pct: float | None = None,
    db: AsyncSession = Depends(get_db),
) -> AgentDecision:
    agent: GridAgent | None = await db.get(GridAgent, agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    builder = _GRAPH_BUILDERS.get(agent.agent_type)
    if not builder:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown agent type: {agent.agent_type}",
        )

    spot = _oracle.tick()
    forecast = _oracle.forecast(steps=10)

    state = AgentState(
        agent_id=agent.id,
        agent_type=agent.agent_type,
        substation_id=agent.substation_id,
        capacity_kw=agent.capacity_kw,
        current_power_kw=power_kw,
        current_frequency_hz=frequency_hz,
        current_voltage_v=voltage_v,
        soc_pct=soc_pct,
        spot_price_eur_kwh=spot,
        forecast_prices=forecast,
    )

    graph = builder()
    final_state: AgentState = await graph.ainvoke(state)

    decision = final_state.decision or {}
    return AgentDecision(
        agent_id=agent.id,
        agent_type=agent.agent_type,
        action=decision.get("action", "hold"),
        quantity_kw=decision.get("quantity_kw", 0.0),
        price_eur_kwh=decision.get("limit_price_eur_kwh", spot),
        reasoning=decision.get("reasoning", ""),
        confidence=decision.get("confidence", 0.0),
    )
