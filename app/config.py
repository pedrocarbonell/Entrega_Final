"""Configuración leída desde variables de entorno."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent


def _env(name: str) -> str:
    """Lee una variable de entorno. Si falta, falla."""
    value = os.getenv(name)
    if value is None or value == "":
        raise RuntimeError(f"Falta {name} en .env")
    return value


def _chat(model: str, api_key: str, base_url: str | None = None):
    """Cliente de chat. base_url apunta a xAI cuando es el respaldo."""
    from langchain_openai import ChatOpenAI

    kwargs = {"model": model, "api_key": api_key, "temperature": 0}
    if base_url:
        kwargs["base_url"] = base_url
    return ChatOpenAI(**kwargs)


def invoke_structured(messages: list, schema: type):
    """OpenAI primero. Si falla o no parsea, el mismo esquema en xAI."""
    try:
        parsed = (
            _chat(_env("CHAT_MODEL"), _env("OPENAI_API_KEY"))
            .with_structured_output(schema)
            .invoke(messages)
        )
    except Exception:  # noqa: BLE001 — el fallback es el manejo de error
        parsed = None
    if parsed is not None:
        return parsed, "openai"

    parsed = (
        _chat(
            _env("CHAT_MODEL_FALLBACK"),
            _env("XAI_API_KEY"),
            "https://api.x.ai/v1",
        )
        .with_structured_output(schema)
        .invoke(messages)
    )
    return parsed, "xai"


def db_path() -> str:
    """Ruta del archivo SQLite del libro contable."""
    return _env("SQLITE_PATH")


def policies_dir() -> str:
    """Carpeta con los markdown de la política personal."""
    return _env("POLICIES_DIR")


def chroma_path() -> str:
    """Carpeta persistente de Chroma para el RAG."""
    return _env("CHROMA_PATH")


def audio_dir() -> str:
    """Carpeta temporal para los audios subidos."""
    path = _env("AUDIO_DIR")
    Path(path).mkdir(parents=True, exist_ok=True)
    return path


def transcription_language() -> str:
    """Idioma por defecto para la transcripción (ISO-639-1)."""
    return _env("TRANSCRIPTION_LANGUAGE")


def transcribe_primary() -> str:
    """Modelo principal de transcripción (OpenAI)."""
    return _env("TRANSCRIBE_MODEL_PRIMARY")


def transcribe_fallback() -> str:
    """Modelo de respaldo de transcripción (xAI / Grok)."""
    return _env("TRANSCRIBE_MODEL_FALLBACK")
