# Presupuesto personal por voz

Sistema multiagente para el presupuesto personal de Pedro: graba un gasto hablado, lo transcribe, aplica una política con RAG y actualiza el saldo restante con una proyección lineal del período.

Base: preentregas 6 y 7 (supervisor LangGraph, FastAPI, Redis, Phoenix, HITL). Dominio cambiado de precios a presupuesto personal.

## Arranque

```bash
cp .env.example .env
# completar OPENAI_API_KEY y XAI_API_KEY
./run.sh
# o: docker compose up --build
```

- API y página: http://localhost:8000
- OpenAPI: http://localhost:8000/docs
- Phoenix: http://localhost:6006

Python 3.12+. Variables en `.env` (ver `.env.example`). Ninguna API key va en el código.

## Grafo

```mermaid
flowchart TD
    inicio([inicio]) --> supervisor
    supervisor -->|transcribir| transcriber
    supervisor -->|extraer| extractor
    supervisor -->|politica| researcher
    supervisor -->|calcular| analyst
    supervisor -->|FINISH| fin([fin])
    transcriber --> supervisor
    extractor --> supervisor
    researcher --> supervisor
    analyst -->|dentro de tope| supervisor
    analyst -->|supera tope| hitl
    hitl -->|confirmacion| analyst
```

## Decisiones

- **SQLite vs Redis.** SQLite guarda el libro contable (`budgets`, `transactions`). Redis guarda el estado de jobs y el checkpointer de LangGraph. No se mezclan.
- **Transcripción.** Primario `gpt-transcribe` (OpenAI). Si falla o viene vacío, `grok-voice-transcribe-2.0` (xAI). Idioma por `TRANSCRIPTION_LANGUAGE` o por request.
- **Chat de agentes.** Extractor y researcher usan `CHAT_MODEL` (OpenAI). Si esa llamada falla, el mismo esquema va a `CHAT_MODEL_FALLBACK` (`grok-4.20-0309-non-reasoning`) en xAI. Supervisor y analyst no llaman a un modelo.
- **RAG.** Chroma local sobre markdown de política personal. Sin Pinecone.
- **Alcance.** Solo Pedro. Regalo a un amigo y transferencia entre cuentas propias no restan. Supermercado, restaurante, transporte y arriendo sí.

## API

| Método | Path | Qué hace |
|--------|------|----------|
| `POST` | `/budgets` | Crea presupuesto (monto, inicio, fin) |
| `GET` | `/budgets/active` | Saldo restante, proyección y alerta |
| `POST` | `/expenses` | Audio multipart + idioma opcional → `job_id` |
| `GET` | `/tasks/{id}` | Estado del job; siempre incluye `remaining` |
| `POST` | `/tasks/{id}/approve` | Reanuda HITL |
| `GET` | `/` | Página para grabar y ver saldo |

## Evidencia Phoenix

Correr al menos cinco flujos y guardar capturas en `screenshots/`:

1. Gasto feliz (supermercado / restaurante / transporte / arriendo) con saldo restante.
2. Fallback al modelo de Grok.
3. Extracción incompleta sin débito, con saldo restante.
4. Gasto sobre tope que pausa en HITL, con saldo restante.
5. Regalo o transferencia: política dice que no resta; saldo igual.

## Estructura

```
app/           # API, grafo, agentes, records, RAG, transcripción
data/policies/ # Markdown de política personal
static/        # Página única
screenshots/   # Capturas de Phoenix
docker-compose.yml
run.sh
```

## Desarrollo local sin Docker (solo API)

```bash
docker compose up -d redis phoenix
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # REDIS_URL=redis://localhost:6379
uvicorn app.main:app --reload --port 8000
```
