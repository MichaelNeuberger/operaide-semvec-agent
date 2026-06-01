#!/usr/bin/env bash
# One-time setup: build a single venv with the semvec server + this harness.
# Idempotent — safe to re-run.
set -euo pipefail
cd "$(dirname "$0")"

python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip

# CPU-only torch first, so the semvec install below reuses it instead of
# pulling the multi-GB CUDA build.
pip install torch --index-url https://download.pytorch.org/whl/cpu

pip install -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo
  echo ">> Created .env from .env.example — fill in SEMVEC_LICENSE_KEY and the LLM endpoint."
fi

echo
echo "Setup complete. Next:"
echo "  1. ./serve.sh                       # start the semvec server (leave running)"
echo "  2. .venv/bin/python run_agentloop.py   # run the agent loop"
