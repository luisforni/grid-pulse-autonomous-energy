#!/usr/bin/env bash
set -euo pipefail

echo "Setting up GridPulse development environment..."

python -m venv .venv
source .venv/bin/activate

pip install -e ".[dev]"

cp -n .env.example .env || true

echo ""
echo "Setup complete."
echo "  Activate venv:   source .venv/bin/activate"
echo "  Start services:  docker compose up -d db redis mosquitto"
echo "  Run migrations:  cd backend && alembic upgrade head"
echo "  Start API:       uvicorn app.main:app --reload"
echo "  Run tests:       pytest"
