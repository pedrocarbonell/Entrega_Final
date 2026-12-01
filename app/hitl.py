"""Human-in-the-loop cuando el gasto supera el tope de categoría o el saldo."""

from langchain_core.messages import HumanMessage
from langgraph.types import interrupt

from app import records
from app.state import OrchestratorState


def needs_hitl(state: OrchestratorState) -> bool:
    """True si el gasto que debita supera el tope o deja saldo negativo."""
    if state.get("hitl_asked") or state.get("hitl_approved"):
        return False
    if not state.get("policy_debits"):
        return False
    if state.get("debit_done"):
        return False

    amount = state.get("amount")
    if amount is None:
        return False

    remaining = records.remaining_balance()
    if remaining is not None and amount > remaining:
        return True

    budget = records.get_active_budget()
    category = state.get("category")
    cap = state.get("category_cap")
    if budget and category and cap is not None:
        spent_cat = records.sum_category_debits(int(budget["id"]), category)
        if spent_cat + amount > float(cap):
            return True
    return False


def hitl_node(state: OrchestratorState) -> dict:
    """Pausa el grafo y pide confirmación antes de debitar un gasto alto."""
    remaining = records.remaining_balance()
    amount = state.get("amount")
    category = state.get("category")
    cap = state.get("category_cap")

    decision = interrupt(
        {
            "reason": "gasto_sobre_tope",
            "amount": amount,
            "category": category,
            "category_cap": cap,
            "remaining": remaining,
            "message": (
                f"El gasto de {amount} en {category} supera el tope o el saldo. "
                f"Saldo restante: {remaining}. Confirma con 'si' para debitar."
            ),
        }
    )

    text = decision if isinstance(decision, str) else str(decision)
    approved = text.strip().lower() in {"si", "sí", "yes", "ok", "aprobar"}
    return {
        "hitl_asked": True,
        "hitl_approved": approved,
        "remaining": remaining,
        "messages": [
            HumanMessage(
                content=f"HITL: respuesta={text}, aprobado={approved}. Saldo: {remaining}",
                name="hitl",
            )
        ],
    }
