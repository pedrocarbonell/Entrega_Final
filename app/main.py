"""API FastAPI del presupuesto personal por voz."""

import uuid
from datetime import date
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.observability import tracer_provider  # noqa: F401 — activa las trazas
from app import jobs, records
from app.config import ROOT, audio_dir, transcription_language
from app.projection import project_spend
from app.rag import ensure_index
from app.worker import resume_task, run_task

app = FastAPI(title="Presupuesto personal por voz", version="1.0.0")
static_dir = ROOT / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


class BudgetCreate(BaseModel):
    """Datos para crear el presupuesto personal."""

    amount: float = Field(..., gt=0)
    start_date: date
    end_date: date
    currency: str = "CLP"


class ApproveBody(BaseModel):
    """Confirmación humana para un gasto sobre tope."""

    detail: str = Field(..., min_length=1)


@app.on_event("startup")
def on_startup() -> None:
    """Prepara SQLite y el índice RAG al arrancar."""
    records._connect().close()
    ensure_index()


@app.get("/")
async def index():
    """Sirve la página para grabar audio y ver el saldo."""
    index_path = static_dir / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Falta static/index.html")
    return FileResponse(index_path)


@app.get("/health")
async def health():
    """Comprueba que la API responde."""
    return {"ok": True}


@app.post("/budgets")
async def create_budget(body: BudgetCreate):
    """Crea un presupuesto personal con monto, inicio y fin."""
    if body.end_date < body.start_date:
        raise HTTPException(status_code=400, detail="end_date debe ser >= start_date")
    budget_id = await run_in_threadpool(
        records.create_budget,
        body.amount,
        body.start_date,
        body.end_date,
        body.currency,
    )
    return {"id": budget_id, "amount": body.amount, "currency": body.currency}


@app.get("/budgets/active")
async def active_budget():
    """Devuelve el presupuesto vigente, saldo restante, proyección y alerta."""
    budget = await run_in_threadpool(records.get_active_budget)
    if budget is None:
        return {
            "budget": None,
            "remaining": None,
            "projected_total": None,
            "alert": False,
            "message": "No hay presupuesto vigente",
        }
    spent = await run_in_threadpool(records.sum_debits, int(budget["id"]))
    start = date.fromisoformat(budget["start_date"])
    end = date.fromisoformat(budget["end_date"])
    proj = project_spend(float(budget["amount"]), spent, start, end)
    return {
        "budget": budget,
        "spent": spent,
        "remaining": proj.remaining,
        "projected_total": proj.projected_total,
        "alert": proj.alert,
        "message": proj.message,
    }


@app.post("/expenses", status_code=202)
async def create_expense(
    background: BackgroundTasks,
    audio: UploadFile = File(...),
    language: str | None = Form(default=None),
):
    """Recibe un audio de gasto, encola el grafo y responde con job_id."""
    job_id = str(uuid.uuid4())
    lang = language or transcription_language()
    suffix = Path(audio.filename or "audio.webm").suffix or ".webm"
    dest = Path(audio_dir()) / f"{job_id}{suffix}"
    content = await audio.read()
    dest.write_bytes(content)

    await run_in_threadpool(jobs.create_job, job_id, lang)
    remaining = await run_in_threadpool(records.remaining_balance)
    await run_in_threadpool(jobs.update_job, job_id, remaining=remaining)
    background.add_task(run_task, job_id, str(dest), lang)
    return {"job_id": job_id, "status": jobs.STATUS_PENDING, "remaining": remaining}


@app.get("/tasks/{job_id}")
async def get_task(job_id: str):
    """Devuelve el estado del job. Siempre incluye remaining."""
    data = await run_in_threadpool(jobs.get_job, job_id)
    if data is None:
        raise HTTPException(status_code=404, detail="job no encontrado")
    if data.get("remaining") is None:
        data["remaining"] = await run_in_threadpool(records.remaining_balance)
    return data


@app.post("/tasks/{job_id}/approve")
async def approve_task(job_id: str, body: ApproveBody, background: BackgroundTasks):
    """Reanuda un job en WAITING_APPROVAL con la confirmación del usuario."""
    data = await run_in_threadpool(jobs.get_job, job_id)
    if data is None:
        raise HTTPException(status_code=404, detail="job no encontrado")
    if data["status"] != jobs.STATUS_WAITING:
        raise HTTPException(
            status_code=409,
            detail=f"job en estado {data['status']}, se espera WAITING_APPROVAL",
        )
    background.add_task(resume_task, job_id, body.detail)
    return JSONResponse(
        status_code=202,
        content={
            "job_id": job_id,
            "status": jobs.STATUS_RUNNING,
            "remaining": data.get("remaining"),
        },
    )
