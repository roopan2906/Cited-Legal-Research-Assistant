#!/usr/bin/env bash
#
# One-command local installation for the Cited Legal Research Assistant.
#
#   ./setup.sh
#
# Creates a Python virtual environment, installs backend dependencies,
# installs frontend dependencies, ingests the sample legal corpus and starts
# the backend + frontend dev servers. No manual code changes required.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "==> Cited Legal Research Assistant — one-command setup"

# --- Python backend ---
if [ ! -d ".venv" ]; then
  echo "==> Creating Python virtual environment"
  python3 -m venv .venv
fi

echo "==> Installing backend dependencies"
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -q -r backend/requirements.txt

# --- Environment ---
if [ ! -f ".env" ]; then
  echo "==> Creating .env from .env.example (edit to add your GEMINI_API_KEY / auth)"
  cp .env.example .env
fi

# --- Corpus ingestion ---
echo "==> Ingesting legal corpus"
.venv/bin/python -m backend.app.ingest

# --- Frontend ---
echo "==> Installing frontend dependencies"
( cd frontend && npm install --no-audit --no-fund )

echo ""
echo "============================================================"
echo " Setup complete."
echo " Start the app with:  ./start.sh"
echo " (or run backend and frontend manually, see README.md)"
echo "============================================================"
