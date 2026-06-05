"""
Storage Agent — represents batteries (residential / commercial).

Strategy: buy cheap → store → inject when expensive.

Graph:
  observe → assess_soc → decide → act → done
"""

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState
from app.core.config import get_settings

settings = get_settings()

SYSTEM_PROMPT = """You are a battery storage agent managing an energy buffer.
Your goal is to buy energy when prices are low and sell when prices are high,
while respecting battery health constraints.

Rules:
- Never charge beyond 95% SoC or discharge below 10% SoC.
- Charge rate: max 0.5C (half the capacity per hour).
- Prioritise grid support (sell) when grid_stability_score < 0.65.
- Use price forecasts to anticipate better opportunities.

Respond ONLY with JSON:
{{
  "action": "charge" | "discharge" | "idle",
  "quantity_kw": <float>,
  "limit_price_eur_kwh": <float>,
  "reasoning": "<one sentence>",
  "confidence": <0.0-1.0>
}}
"""


def observe(state: AgentState) -> AgentState:
    system = SystemMessage(content=SYSTEM_PROMPT)
    user = HumanMessage(
        content=(
            f"Battery capacity: {state.capacity_kw} kW\n"
            f"State of charge: {state.soc_pct}%\n"
            f"Spot price: {state.spot_price_eur_kwh} EUR/kWh\n"
            f"Grid stability: {state.grid_stability_score:.2f}\n"
            f"Price forecast (next 10 ticks): {state.forecast_prices[:10]}\n"
            f"Substation: {state.substation_id}"
        )
    )
    state.messages = [system, user]
    return state


def assess_soc(state: AgentState) -> AgentState:
    llm = ChatOpenAI(
        model=settings.openai_model,
        temperature=0.0,
        openai_api_key=settings.openai_api_key,
    )
    response = llm.invoke(state.messages)
    try:
        state.decision = json.loads(response.content)
    except json.JSONDecodeError:
        state.error = f"Invalid LLM response: {response.content}"
        state.decision = {"action": "idle", "quantity_kw": 0.0, "reasoning": "parse error"}
    return state


def _route(state: AgentState) -> str:
    if state.error:
        return "done"
    action = (state.decision or {}).get("action", "idle")
    if action == "charge":
        return "charge"
    if action == "discharge":
        return "discharge"
    return "done"


def charge(state: AgentState) -> AgentState:
    d = state.decision or {}
    state.pending_bids.append(
        {
            "agent_id": str(state.agent_id),
            "direction": "buy",
            "quantity_kw": d.get("quantity_kw", 0.0),
            "limit_price_eur_kwh": d.get("limit_price_eur_kwh", settings.spot_price_baseline_eur_kwh),
        }
    )
    return state


def discharge(state: AgentState) -> AgentState:
    d = state.decision or {}
    state.pending_bids.append(
        {
            "agent_id": str(state.agent_id),
            "direction": "sell",
            "quantity_kw": d.get("quantity_kw", 0.0),
            "limit_price_eur_kwh": d.get("limit_price_eur_kwh", settings.spot_price_baseline_eur_kwh),
        }
    )
    return state


def build_storage_graph() -> StateGraph:
    g = StateGraph(AgentState)
    g.add_node("observe", observe)
    g.add_node("assess_soc", assess_soc)
    g.add_node("charge", charge)
    g.add_node("discharge", discharge)

    g.set_entry_point("observe")
    g.add_edge("observe", "assess_soc")
    g.add_conditional_edges(
        "assess_soc", _route, {"charge": "charge", "discharge": "discharge", "done": END}
    )
    g.add_edge("charge", END)
    g.add_edge("discharge", END)
    return g.compile()
