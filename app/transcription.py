"""Transcripción de audio: OpenAI primero, Grok como respaldo."""

from pathlib import Path

import httpx
from openai import AsyncOpenAI

from app.config import (
    _env,
    transcribe_fallback,
    transcribe_primary,
    transcription_language,
)


async def _openai_transcribe(audio_path: str, language: str) -> str:
    """Transcribe con el modelo principal de OpenAI."""
    client = AsyncOpenAI(api_key=_env("OPENAI_API_KEY"))
    with open(audio_path, "rb") as audio_file:
        result = await client.audio.transcriptions.create(
            model=transcribe_primary(),
            file=audio_file,
            languages=[language],
        )
    return (result.text or "").strip()


async def _grok_transcribe(audio_path: str, language: str) -> str:
    """Transcribe con el modelo de respaldo de xAI."""
    api_key = _env("XAI_API_KEY")
    url = "https://api.x.ai/v1/stt"
    path = Path(audio_path)
    async with httpx.AsyncClient(timeout=120.0) as client:
        with path.open("rb") as audio_file:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                files={"file": (path.name, audio_file, "application/octet-stream")},
                data={
                    "model": transcribe_fallback(),
                    "language": language,
                    "format": "true",
                },
            )
        response.raise_for_status()
        data = response.json()
    return (data.get("text") or "").strip()


async def transcribe_audio(audio_path: str, language: str | None = None) -> dict:
    """Transcribe el audio. Usa OpenAI y, si falla, Grok."""
    lang = language or transcription_language()
    try:
        text = await _openai_transcribe(audio_path, lang)
        if text:
            return {"text": text, "provider": "openai", "model": transcribe_primary()}
    except Exception as exc:  # noqa: BLE001 — el fallback es el manejo de error
        openai_error = str(exc)
    else:
        openai_error = "texto vacío"

    text = await _grok_transcribe(audio_path, lang)
    return {
        "text": text,
        "provider": "xai",
        "model": transcribe_fallback(),
        "fallback_reason": openai_error,
    }
