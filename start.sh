#!/usr/bin/env bash
#
# Start the Cited Legal Research Assistant backend + frontend.
#
#   ./start.sh
#
# Requires setup.sh to have been run first. Backend on :8000, frontend on :5173.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [ ! -d ".venv" ]; then
  echo "ERROR: virtual environment not found. Run ./setup.sh first." >&2
  exit 1
fi
if [ ! -d "frontend/node_modules" ]; then
  echo "ERROR: frontend dependencies not installed. Run ./setup.sh first." >&2
  exit 1
fi

cleanup() {
  echo ""
  echo "==> Stopping services"
  [ -n "${BACKEND_PID:-}" ] && kill "$BACKEND_PID" 2>/dev/null || true
  [ -n "${FRONTEND_PID:-}" ] && kill "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "==> Starting backend on http://localhost:8000"
.venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

echo "==> Starting frontend on http://localhost:5173"
( cd frontend && npm run dev -- --host 0.0.0.0 ) &
FRONTEND_PID=$!

echo ""
echo "============================================================"
echo " App running:"
echo "   Frontend:  http://localhost:5173"
echo "   Backend:   http://localhost:8000/api/health"
echo "   API docs:  http://localhost:8000/docs"
echo " Press Ctrl+C to stop."
echo "============================================================"

wait
