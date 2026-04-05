#!/usr/bin/env bash
# Create and activate a virtual environment, install deps, then start the server.
set -e

VENV_DIR="$(dirname "$0")/.venv"

if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtual environment…"
  python3 -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet -r "$(dirname "$0")/requirements.txt"

echo "Starting FastAPI server on ws://0.0.0.0:8000/ws/analyze"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
