#!/usr/bin/env bash
# Levanta Redis, Phoenix y la API con un solo comando.
set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -f .env ]]; then
  echo "Copia .env.example a .env y completa las API keys."
  exit 1
fi

docker compose up --build -d
echo "API: http://localhost:8000"
echo "Docs: http://localhost:8000/docs"
echo "Phoenix: http://localhost:6006"
