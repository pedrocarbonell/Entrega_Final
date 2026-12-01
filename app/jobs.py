"""Estado de jobs en Redis (separado de los checkpoints de LangGraph)."""

import json
from typing import Any

from redis import Redis

from app.config import _env

STATUS_PENDING = "PENDING"
STATUS_RUNNING = "RUNNING"
STATUS_WAITING = "WAITING_APPROVAL"
STATUS_DONE = "DONE"
STATUS_FAILED = "FAILED"


def _client() -> Redis:
    """Cliente Redis del hash de estado de jobs."""
    return Redis.from_url(_env("REDIS_URL"), decode_responses=True)


def _key(job_id: str) -> str:
    """Clave Redis del job."""
    return f"job:{job_id}"


def create_job(job_id: str, language: str) -> None:
    """Registra un job nuevo en estado PENDING."""
    r = _client()
    r.hset(
        _key(job_id),
        mapping={
            "status": STATUS_PENDING,
            "language": language,
            "result": "",
            "error": "",
            "interrupt": "",
            "remaining": "",
        },
    )


def update_job(job_id: str, **fields: Any) -> None:
    """Actualiza campos del job. Dicts y listas se guardan como JSON."""
    mapping: dict[str, str] = {}
    for key, value in fields.items():
        if value is None:
            mapping[key] = ""
        elif isinstance(value, (dict, list)):
            mapping[key] = json.dumps(value, default=str)
        elif isinstance(value, bool):
            mapping[key] = "true" if value else "false"
        else:
            mapping[key] = str(value)
    _client().hset(_key(job_id), mapping=mapping)


def get_job(job_id: str) -> dict[str, Any] | None:
    """Lee el job y deserializa result e interrupt. None si no existe."""
    data = _client().hgetall(_key(job_id))
    if not data:
        return None

    interrupt_raw = data.get("interrupt") or ""
    result_raw = data.get("result") or ""
    remaining_raw = data.get("remaining") or ""
    remaining: float | None
    if remaining_raw == "":
        remaining = None
    else:
        try:
            remaining = float(remaining_raw)
        except ValueError:
            remaining = None

    return {
        "job_id": job_id,
        "status": data.get("status"),
        "language": data.get("language"),
        "error": data.get("error") or None,
        "interrupt": json.loads(interrupt_raw) if interrupt_raw else None,
        "result": json.loads(result_raw) if result_raw else None,
        "remaining": remaining,
    }
