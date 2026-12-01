"""Nodo que extrae monto y razón del texto transcrito."""

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.config import invoke_structured
from app.records import remaining_balance
from app.state import OrchestratorState


class ExpenseExtraction(BaseModel):
    """Monto, moneda y razón extraídos del audio."""

    amount: float | None = Field(default=None, description="Monto del gasto")
    currency: str = Field(default="CLP", description="Moneda")
    reason: str | None = Field(default=None, description="Razón del movimiento")


def extractor_node(state: OrchestratorState) -> dict:
    """Extrae monto y razón del transcript con salida estructurada."""
    transcript = state.get("transcript") or ""
    remaining = remaining_balance()

    if not transcript.strip():
        return {
            "amount": None,
            "currency": None,
            "reason": None,
            "remaining": remaining,
            "messages": [
                HumanMessage(
                    content=f"Sin texto para extraer. Saldo restante: {remaining}",
                    name="extractor",
                )
            ],
        }

    parsed, provider = invoke_structured(
        [
            SystemMessage(
                content=(
                    "Extrae el monto y la razón de un movimiento de dinero "
                    "hablado en español. Si falta el monto o la razón, deja null."
                )
            ),
            HumanMessage(content=transcript),
        ],
        ExpenseExtraction,
    )

    text = (
        f"Extracción ({provider}): monto={parsed.amount}, moneda={parsed.currency}, "
        f"razón={parsed.reason}. Saldo restante: {remaining}"
    )
    return {
        "amount": parsed.amount,
        "currency": parsed.currency,
        "reason": parsed.reason,
        "remaining": remaining,
        "messages": [HumanMessage(content=text, name="extractor")],
    }
