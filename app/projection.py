"""Proyección lineal del gasto sobre el período del presupuesto."""

from datetime import date

from pydantic import BaseModel


class Projection(BaseModel):
    """Resultado de la proyección: saldo, total proyectado y alerta."""

    remaining: float | None
    projected_total: float | None
    alert: bool
    message: str


def project_spend(
    budget_amount: float | None,
    spent: float,
    start: date | None,
    end: date | None,
    today: date | None = None,
) -> Projection:
    """Proyecta el gasto al ritmo actual y marca alerta si se pasa del presupuesto."""
    today = today or date.today()

    if budget_amount is None or start is None or end is None:
        return Projection(
            remaining=None,
            projected_total=None,
            alert=False,
            message="No hay presupuesto vigente",
        )

    remaining = budget_amount - spent
    days_total = max((end - start).days + 1, 1)
    days_elapsed = max((today - start).days + 1, 1)
    days_elapsed = min(days_elapsed, days_total)

    rate = spent / days_elapsed
    projected = rate * days_total
    alert = projected > budget_amount
    message = (
        f"Al ritmo actual se proyectan {projected:.0f} y el presupuesto es {budget_amount:.0f}."
        if alert
        else f"Proyección {projected:.0f} dentro del presupuesto {budget_amount:.0f}."
    )
    return Projection(
        remaining=remaining,
        projected_total=round(projected, 2),
        alert=alert,
        message=message,
    )
