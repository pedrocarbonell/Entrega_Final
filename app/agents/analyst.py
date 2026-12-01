"""Nodo analyst: debita si corresponde y proyecta el gasto del período."""

from datetime import date

from langchain_core.messages import HumanMessage

from app import records
from app.projection import project_spend
from app.state import OrchestratorState


def _budget_snapshot(today: date | None = None) -> tuple:
    """Lee presupuesto vigente, gastado e intervalo de fechas."""
    today = today or date.today()
    budget = records.get_active_budget(today)
    if budget is None:
        return None, 0.0, None, None
    spent = records.sum_debits(int(budget["id"]))
    start = date.fromisoformat(budget["start_date"])
    end = date.fromisoformat(budget["end_date"])
    return budget, spent, start, end


def analyst_node(state: OrchestratorState) -> dict:
    """Aplica el débito si la política lo permite y calcula saldo y proyección."""
    today = date.today()
    budget, spent_before, start, end = _budget_snapshot(today)
    amount = state.get("amount") or 0.0
    reason = state.get("reason") or ""
    category = state.get("category")
    debits = bool(state.get("policy_debits"))
    debit_done = bool(state.get("debit_done"))

    if budget is None:
        proj = project_spend(None, 0.0, None, None, today)
        return {
            "remaining": None,
            "projected_total": None,
            "alert": False,
            "alert_message": proj.message,
            "messages": [
                HumanMessage(
                    content="No hay presupuesto vigente. No se debita.",
                    name="analyst",
                )
            ],
        }

    budget_amount = float(budget["amount"])
    spent = spent_before

    if debits and not debit_done and amount > 0:
        records.add_transaction(
            amount=amount,
            reason=reason,
            category=category,
            transcript=state.get("transcript"),
            job_id=state.get("job_id"),
            today=today,
        )
        spent = spent_before + amount
        debit_done = True
        action = f"Debitado {amount} en {category}."
    elif not debits:
        action = f"No se debita: la política clasifica '{reason}' como no gasto."
    else:
        action = "Sin débito nuevo en esta pasada."

    proj = project_spend(budget_amount, spent, start, end, today)
    text = (
        f"{action} Saldo restante: {proj.remaining}. "
        f"Proyección: {proj.projected_total}. Alerta: {proj.alert}. {proj.message}"
    )
    return {
        "debit_done": debit_done,
        "remaining": proj.remaining,
        "projected_total": proj.projected_total,
        "alert": proj.alert,
        "alert_message": proj.message,
        "messages": [HumanMessage(content=text, name="analyst")],
    }
