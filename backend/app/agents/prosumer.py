"""
Prosumer Agent — represents a household with solar panels.

Graph:
  observe → analyse → decide → bid → done
                ↓ (low price or night)
              hold
"""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState
from app.core.config import get_settings

settings = get_settings()

SYSTEM_PROMPT = """You are an autonomous energy trading agent for a prosumer household
equipped with solar panels. Your goal is to maximise revenue by selling surplus energy
at the best available price while guaranteeing household supply.

Rules:
- Never sell more than (current_power_kw - household_baseline_kw) kW.
- Minimum sell price: {min_price} EUR/kWh.
- Prefer selling when spot_price > {baseline_price} EUR/kWh.
- If grid_stability_score < 0.7, prioritise grid support over revenue.

Respond ONLY with a JSON object:
{{
  "action": "sell" | "hold",
  "quantity_kw": <float>,
  "limit_price_eur_kwh": <float>,
  "reasoning": "<one sentence>",
  "confidence": <0.0-1.0>
}}
"""


def _build_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.openai_model,
        temperature=0.0,
        openai_api_key=settings.openai_api_key,
    )


def observe(state: AgentState) -> AgentState:
    """Populate the system + user message with live telemetry."""
    system = SystemMessage(
        content=SYSTEM_PROMPT.format(
            min_price=settings.min_auction_price_eur_kwh,
            baseline_price=settings.spot_price_baseline_eur_kwh,
        )
    )
    user = HumanMessage(
        content=(
            f"Current power generation: {state.current_power_kw} kW\n"
            f"Spot price: {state.spot_price_eur_kwh} EUR/kWh\n"
            f"Grid stability: {state.grid_stability_score:.2f}\n"
            f"Price forecast (next 5 ticks): {state.forecast_prices[:5]}\n"
            f"Substation: {state.substation_id}"
        )
    )
    state.messages = [system, user]
    return state


def analyse(state: AgentState) -> AgentState:
    """LLM call — produces a structured decision."""
    import json

    llm = _build_llm()
    response = llm.invoke(state.messages)
    try:
        state.decision = json.loads(response.content)
    except json.JSONDecodeError:
        state.error = f"Invalid LLM response: {response.content}"
        state.decision = {"action": "hold", "quantity_kw": 0.0, "reasoning": "parse error"}
    return state


def _route(state: AgentState) -> str:
    if state.error:
        return "done"
    action = (state.decision or {}).get("action", "hold")
    return "bid" if action == "sell" else "done"


def bid(state: AgentState) -> AgentState:
    """Append a sell bid to pending_bids."""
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


def build_prosumer_graph() -> StateGraph:
    g = StateGraph(AgentState)
    g.add_node("observe", observe)
    g.add_node("analyse", analyse)
    g.add_node("bid", bid)

    g.set_entry_point("observe")
    g.add_edge("observe", "analyse")
    g.add_conditional_edges("analyse", _route, {"bid": "bid", "done": END})
    g.add_edge("bid", END)
    return g.compile()
