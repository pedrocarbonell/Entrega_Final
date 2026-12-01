"""Nodo researcher: recupera la política personal con RAG."""

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.config import invoke_structured
from app.rag import search_policies
from app.state import OrchestratorState


class PolicyDecision(BaseModel):
    """Decisión de política: si debita, categoría y tope."""

    debits: bool = Field(description="True si el movimiento resta del presupuesto")
    category: str = Field(description="Categoría de la política")
    category_cap: float | None = Field(
        default=None, description="Tope de la categoría, si aplica"
    )
    explanation: str = Field(description="Breve explicación")


def researcher_node(state: OrchestratorState) -> dict:
    """Busca la política que aplica a la razón y decide si se debita."""
    reason = state.get("reason") or ""
    docs = search_policies(reason)
    corpus = "\n\n---\n\n".join(docs) if docs else "Sin política encontrada."

    decision, provider = invoke_structured(
        [
            SystemMessage(
                content=(
                    "Eres el investigador de la política personal de Pedro. "
                    "Usa solo el corpus recuperado. "
                    "Regalo a un amigo y transferencia entre cuentas propias: no debitan. "
                    "Supermercado, restaurante, transporte y arriendo: sí debitan. "
                    "Si no encaja, debits=false."
                )
            ),
            HumanMessage(
                content=(
                    f"Razón: {reason}\n\nCorpus:\n{corpus}\n\n"
                    "Decide si debita y la categoría."
                )
            ),
        ],
        PolicyDecision,
    )

    text = (
        f"Política ({provider}): categoría={decision.category}, debita={decision.debits}, "
        f"tope={decision.category_cap}. {decision.explanation}"
    )
    return {
        "policy_debits": decision.debits,
        "category": decision.category,
        "category_cap": decision.category_cap,
        "policy_text": corpus,
        "messages": [HumanMessage(content=text, name="researcher")],
    }
