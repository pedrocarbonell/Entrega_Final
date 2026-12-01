"""Grafo LangGraph: supervisor + especialistas + HITL + checkpointer Redis."""

from typing import Literal

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.redis import RedisSaver
from langgraph.graph import END, StateGraph
from redis import Redis

from app import records
from app.agents.analyst import analyst_node
from app.agents.extractor import extractor_node
from app.agents.researcher import researcher_node
from app.agents.transcriber import transcriber_node
from app.config import _env
from app.hitl import hitl_node, needs_hitl
from app.state import MAX_STEPS, OrchestratorState

_graph = None


def _named(state: OrchestratorState, name: str) -> bool:
    """True si ya hay un mensaje con ese name en el estado."""
    return any(getattr(m, "name", None) == name for m in state.get("messages") or [])


def supervisor_role(state: OrchestratorState) -> dict:
    """Elige el siguiente nodo con reglas fijas del flujo de presupuesto."""
    steps = state.get("steps", 0) + 1
    if steps >= MAX_STEPS:
        return {"next": "FINISH", "steps": steps}

    if not state.get("transcript"):
        if _named(state, "transcriber"):
            return {"next": "FINISH", "steps": steps}
        return {"next": "transcriber", "steps": steps}

    if state.get("amount") is None or not state.get("reason"):
        if _named(state, "extractor"):
            return {"next": "FINISH", "steps": steps}
        return {"next": "extractor", "steps": steps}

    if state.get("policy_debits") is None:
        if _named(state, "researcher"):
            return {"next": "FINISH", "steps": steps}
        return {"next": "researcher", "steps": steps}

    if state.get("debit_done") or _named(state, "analyst"):
        return {"next": "FINISH", "steps": steps}

    return {"next": "analyst", "steps": steps}


def route_next(state: OrchestratorState):
    """Lee el destino escrito por el supervisor."""
    return state["next"]


def analyst_with_gate(state: OrchestratorState) -> dict:
    """Si hace falta HITL, no debita aún; si HITL rechazó, solo calcula saldo."""
    if needs_hitl(state):
        remaining = records.remaining_balance()
        return {
            "remaining": remaining,
            "messages": [
                HumanMessage(
                    content=(
                        f"Gasto pendiente de confirmación. Saldo restante: {remaining}"
                    ),
                    name="gate",
                )
            ],
        }

    if state.get("hitl_asked") and not state.get("hitl_approved"):
        patched = {**state, "policy_debits": False}
        return analyst_node(patched)

    return analyst_node(state)


def after_analyst_route(state: OrchestratorState) -> Literal["hitl", "supervisor"]:
    """Envía a HITL si el gasto supera tope o saldo y aún no se preguntó."""
    if needs_hitl(state):
        return "hitl"
    return "supervisor"


def build_graph(checkpointer: RedisSaver):
    """Compila el grafo con supervisor, especialistas y HITL."""
    builder = StateGraph(OrchestratorState)
    builder.set_entry_point("supervisor")
    builder.add_node("supervisor", supervisor_role)
    builder.add_node("transcriber", transcriber_node)
    builder.add_node("extractor", extractor_node)
    builder.add_node("researcher", researcher_node)
    builder.add_node("analyst", analyst_with_gate)
    builder.add_node("hitl", hitl_node)

    builder.add_conditional_edges(
        "supervisor",
        route_next,
        {
            "transcriber": "transcriber",
            "extractor": "extractor",
            "researcher": "researcher",
            "analyst": "analyst",
            "FINISH": END,
        },
    )
    builder.add_edge("transcriber", "supervisor")
    builder.add_edge("extractor", "supervisor")
    builder.add_edge("researcher", "supervisor")
    builder.add_conditional_edges(
        "analyst",
        after_analyst_route,
        {"hitl": "hitl", "supervisor": "supervisor"},
    )
    builder.add_edge("hitl", "analyst")

    return builder.compile(checkpointer=checkpointer)


def init_checkpointer() -> RedisSaver:
    """Crea el checkpointer de Redis y ejecuta su setup."""
    redis_url = _env("REDIS_URL")
    client = Redis.from_url(redis_url, decode_responses=False)
    saver = RedisSaver(redis_client=client)
    saver.setup()
    return saver


def get_graph():
    """Devuelve el grafo compilado, creándolo la primera vez."""
    global _graph
    if _graph is None:
        _graph = build_graph(init_checkpointer())
    return _graph


# Compatibilidad con worker: atributo module-level lazy.
class _GraphProxy:
    """Proxy que carga el grafo real al primer uso."""

    def invoke(self, *args, **kwargs):
        """Invoca el grafo compilado."""
        return get_graph().invoke(*args, **kwargs)

    def get_state(self, *args, **kwargs):
        """Lee el estado del checkpointer para un thread."""
        return get_graph().get_state(*args, **kwargs)


graph = _GraphProxy()
