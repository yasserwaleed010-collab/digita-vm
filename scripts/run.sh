#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

command -v python3 >/dev/null 2>&1 || { echo "Python 3 is required." >&2; exit 1; }
command -v npm >/dev/null 2>&1 || { echo "Node.js and npm are required." >&2; exit 1; }

if [[ ! -d frontend/node_modules ]]; then
  echo "Installing UI dependencies..."
  (cd frontend && npm install)
fi

python3 -m backend.app --host 127.0.0.1 --port 8765 &
API_PID=$!
cleanup() {
  kill "$API_PID" 2>/dev/null || true
  wait "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 1
(cd frontend && npm run dev -- --host 127.0.0.1)
