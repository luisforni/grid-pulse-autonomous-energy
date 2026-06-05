"""
Consumer Agent — represents smart appliances / industrial loads.

Graph:
  observe → evaluate_price → decide → bid → done
                   ↓ (price too high)
                 defer
"""

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState
from app.core.config import get_settings

settings = get_settings()

SYSTEM_PROMPT = """You are an autonomous smart appliance agent.
Your job is to buy energy at the cheapest possible moment without violating
operational constraints (e.g. a fridge must stay on; an EV charger can wait).

Rules:
- Buy ONLY when spot_price <= threshold_price.
- Deferrable loads (EV chargers, dishwashers) should wait for better prices.
- Critical loads (medical equipment, refrigerators) must buy regardless of price.
- If grid_stability_score < 0.6, reduce demand immediately.

Respond ONLY with JSON:
{{
  "action": "buy" | "defer",
  "quantity_kw": <float>,
  "limit_price_eur_kwh": <float>,
  "urgency": "critical" | "deferrable",
  "reasoning": "<one sentence>",
  "confidence": <0.0-1.0>
}}
"""


def observe(state: AgentState) -> AgentState:
    system = SystemMessage(content=SYSTEM_PROMPT)
    user = HumanMessage(
        content=(
            f"Required power: {state.current_power_kw} kW\n"
            f"Spot price: {state.spot_price_eur_kwh} EUR/kWh\n"
            f"Grid stability: {state.grid_stability_score:.2f}\n"
            f"Price forecast (next 5 ticks): {state.forecast_prices[:5]}\n"
            f"Substation: {state.substation_id}"
        )
    )
    state.messages = [system, user]
    return state


def evaluate_price(state: AgentState) -> AgentState:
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
        state.decision = {"action": "defer", "quantity_kw": 0.0, "reasoning": "parse error"}
    return state


def _route(state: AgentState) -> str:
    if state.error:
        return "done"
    return "bid" if (state.decision or {}).get("action") == "buy" else "done"


def bid(state: AgentState) -> AgentState:
    d = state.decision or {}
    state.pending_bids.append(
        {
            "agent_id": str(state.agent_id),
            "direction": "buy",
            "quantity_kw": d.get("quantity_kw", 0.0),
            "limit_price_eur_kwh": d.get("limit_price_eur_kwh", settings.max_auction_price_eur_kwh),
        }
    )
    return state


def build_consumer_graph() -> StateGraph:
    g = StateGraph(AgentState)
    g.add_node("observe", observe)
    g.add_node("evaluate_price", evaluate_price)
    g.add_node("bid", bid)

    g.set_entry_point("observe")
    g.add_edge("observe", "evaluate_price")
    g.add_conditional_edges("evaluate_price", _route, {"bid": "bid", "done": END})
    g.add_edge("bid", END)
    return g.compile()
