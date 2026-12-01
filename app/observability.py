"""Registro de trazas con Arize Phoenix."""

from app.config import _env

_env("PHOENIX_COLLECTOR_ENDPOINT")

from phoenix.otel import register

tracer_provider = register(
    project_name="presupuesto-voz",
    protocol="http/protobuf",
    auto_instrument=True,
)
