#!/usr/bin/env bash
# Run REMO from this folder without installing (uses ./.venv if present).
cd "$(dirname "$0")"
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
exec "$PY" -m remo "$@"
