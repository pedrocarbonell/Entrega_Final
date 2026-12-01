"""Nodo que convierte el audio en texto."""

import asyncio

from langchain_core.messages import HumanMessage

from app.state import OrchestratorState
from app.transcription import transcribe_audio


def transcriber_node(state: OrchestratorState) -> dict:
    """Transcribe el audio del job y guarda el texto en el estado."""
    result = asyncio.run(
        transcribe_audio(state["audio_path"], state.get("language"))
    )
    text = result.get("text") or ""
    provider = result.get("provider", "?")
    note = f"Transcripción ({provider}): {text or '(vacío)'}"
    return {
        "transcript": text or None,
        "messages": [HumanMessage(content=note, name="transcriber")],
    }
