"""Ejecuta el grafo y actualiza el estado del job en Redis."""

from langgraph.errors import GraphInterrupt
from langgraph.types import Command

from app import jobs, records
from app.graph import graph


def _config(job_id: str) -> dict:
    """Config de LangGraph que aísla el checkpoint de cada job."""
    return {"configurable": {"thread_id": job_id}}


def _serialize_result(values: dict) -> dict:
    """Arma el resultado del job a partir del estado final del grafo."""
    return {
        "transcript": values.get("transcript"),
        "amount": values.get("amount"),
        "currency": values.get("currency"),
        "reason": values.get("reason"),
        "policy_debits": values.get("policy_debits"),
        "category": values.get("category"),
        "debit_done": values.get("debit_done"),
        "remaining": values.get("remaining"),
        "projected_total": values.get("projected_total"),
        "alert": values.get("alert"),
        "alert_message": values.get("alert_message"),
        "steps": values.get("steps"),
    }


def _attach_remaining(job_id: str, values: dict | None = None) -> float | None:
    """Garantiza que el job siempre exponga el saldo restante."""
    remaining = None
    if values is not None and values.get("remaining") is not None:
        remaining = values.get("remaining")
    else:
        remaining = records.remaining_balance()
    jobs.update_job(job_id, remaining=remaining)
    return remaining


def _after_run(job_id: str) -> None:
    """Marca el job como WAITING_APPROVAL o DONE según el estado del grafo."""
    state = graph.get_state(_config(job_id))
    interrupts = getattr(state, "interrupts", None) or ()
    if interrupts:
        payload = interrupts[0].value
        remaining = _attach_remaining(job_id, state.values)
        if isinstance(payload, dict) and payload.get("remaining") is None:
            payload = {**payload, "remaining": remaining}
        jobs.update_job(
            job_id,
            status=jobs.STATUS_WAITING,
            interrupt=payload,
        )
        return

    result = _serialize_result(state.values)
    if result.get("remaining") is None:
        result["remaining"] = records.remaining_balance()
    jobs.update_job(
        job_id,
        status=jobs.STATUS_DONE,
        result=result,
        remaining=result["remaining"],
        interrupt="",
    )


def _invoke(job_id: str, payload) -> None:
    """Invoca el grafo y persiste el estado resultante del job."""
    try:
        graph.invoke(payload, _config(job_id))
    except GraphInterrupt:
        pass
    _after_run(job_id)


def run_task(job_id: str, audio_path: str, language: str) -> None:
    """Arranca el grafo para un audio y deja el job en DONE o FAILED."""
    try:
        jobs.update_job(job_id, status=jobs.STATUS_RUNNING)
        _invoke(
            job_id,
            {
                "job_id": job_id,
                "audio_path": audio_path,
                "language": language,
                "transcript": None,
                "amount": None,
                "currency": None,
                "reason": None,
                "policy_debits": None,
                "category": None,
                "category_cap": None,
                "policy_text": None,
                "remaining": records.remaining_balance(),
                "projected_total": None,
                "alert": False,
                "alert_message": None,
                "debit_done": False,
                "hitl_asked": False,
                "hitl_approved": False,
                "steps": 0,
                "messages": [],
            },
        )
    except Exception as exc:  # noqa: BLE001 — el job debe quedar FAILED
        _attach_remaining(job_id)
        jobs.update_job(job_id, status=jobs.STATUS_FAILED, error=str(exc))


def resume_task(job_id: str, detail: str) -> None:
    """Reanuda un job en espera con la confirmación del usuario."""
    try:
        jobs.update_job(job_id, status=jobs.STATUS_RUNNING, interrupt="")
        _invoke(job_id, Command(resume=detail))
    except Exception as exc:  # noqa: BLE001
        _attach_remaining(job_id)
        jobs.update_job(job_id, status=jobs.STATUS_FAILED, error=str(exc))
