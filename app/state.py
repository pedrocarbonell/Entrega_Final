"""Estado compartido del grafo de presupuesto por voz."""

from typing import Literal

from langgraph.graph import MessagesState

MAX_STEPS = 10

NextNode = Literal[
    "transcriber",
    "extractor",
    "researcher",
    "analyst",
    "FINISH",
]


class OrchestratorState(MessagesState):
    """Estado del orquestador: audio, extracción, política, saldo y ruteo."""

    job_id: str
    audio_path: str
    language: str
    transcript: str | None
    amount: float | None
    currency: str | None
    reason: str | None
    policy_debits: bool | None
    category: str | None
    category_cap: float | None
    policy_text: str | None
    remaining: float | None
    projected_total: float | None
    alert: bool
    alert_message: str | None
    debit_done: bool
    hitl_asked: bool
    hitl_approved: bool
    next: NextNode
    steps: int
