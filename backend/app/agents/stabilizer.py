"""
Stabilizer Agent — monitors substation frequency/voltage and emits
financial-reward signals to prevent brownouts/blackouts.

Graph:
  monitor → assess_risk → [alert | pass] → done
"""

import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState
from app.core.config import get_settings

settings = get_settings()

# European grid: 50 Hz ± 0.2 Hz nominal, 49.2 Hz under-frequency emergency
FREQ_NOMINAL = 50.0
FREQ_WARNING = 49.8
FREQ_CRITICAL = 49.2
VOLTAGE_NOMINAL = 230.0
VOLTAGE_BAND = 0.1  # ±10%

SYSTEM_PROMPT = """You are a grid stability agent monitoring a power substation.
Your job is to detect frequency and voltage anomalies and emit financial incentive signals
to prosumer/storage agents to rebalance the grid in milliseconds.

Grid thresholds:
- Frequency nominal: 50.0 Hz  |  warning: <49.8 Hz  |  critical: <49.2 Hz
- Voltage nominal: 230 V  |  band: ±10%

Respond ONLY with JSON:
{{
  "risk_level": "nominal" | "warning" | "critical",
  "incentive_multiplier": <float 1.0-5.0>,
  "action_required": "none" | "inject_power" | "shed_load" | "emergency_response",
  "alert_message": "<short broadcast message to other agents>",
  "grid_stability_score": <0.0-1.0>,
  "reasoning": "<one sentence>"
}}
"""


def monitor(state: AgentState) -> AgentState:
    system = SystemMessage(content=SYSTEM_PROMPT)
    user = HumanMessage(
        content=(
            f"Substation: {state.substation_id}\n"
            f"Frequency: {state.current_frequency_hz} Hz\n"
            f"Voltage: {state.current_voltage_v} V\n"
            f"Total generation: {state.current_power_kw} kW\n"
            f"Spot price: {state.spot_price_eur_kwh} EUR/kWh\n"
            f"Current stability score: {state.grid_stability_score:.2f}"
        )
    )
    state.messages = [system, user]
    return state


def assess_risk(state: AgentState) -> AgentState:
    llm = ChatOpenAI(
        model=settings.openai_model,
        temperature=0.0,
        openai_api_key=settings.openai_api_key,
    )
    response = llm.invoke(state.messages)
    try:
        state.decision = json.loads(response.content)
        state.grid_stability_score = float(state.decision.get("grid_stability_score", 1.0))
    except (json.JSONDecodeError, ValueError):
        state.error = f"Invalid LLM response: {response.content}"
        state.decision = {
            "risk_level": "nominal",
            "incentive_multiplier": 1.0,
            "action_required": "none",
        }
    return state


def _route(state: AgentState) -> str:
    action = (state.decision or {}).get("action_required", "none")
    return "alert" if action != "none" else "done"


def alert(state: AgentState) -> AgentState:
    """Publish incentive signal — in production this broadcasts via MQTT."""
    d: dict[str, Any] = state.decision or {}
    state.pending_bids.append(
        {
            "type": "incentive_signal",
            "substation_id": state.substation_id,
            "multiplier": d.get("incentive_multiplier", 1.0),
            "action": d.get("action_required"),
            "message": d.get("alert_message", ""),
        }
    )
    return state


def build_stabilizer_graph() -> StateGraph:
    g = StateGraph(AgentState)
    g.add_node("monitor", monitor)
    g.add_node("assess_risk", assess_risk)
    g.add_node("alert", alert)

    g.set_entry_point("monitor")
    g.add_edge("monitor", "assess_risk")
    g.add_conditional_edges("assess_risk", _route, {"alert": "alert", "done": END})
    g.add_edge("alert", END)
    return g.compile()
