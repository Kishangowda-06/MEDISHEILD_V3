#!/usr/bin/env bash
# MedShield one-command start (Linux / macOS). Needs Python 3.10+.
set -e
cd "$(dirname "$0")/backend"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
echo "Starting MedShield on http://localhost:8000  (Ctrl+C to stop)"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
