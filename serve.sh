#!/usr/bin/env bash
# Start the semvec server with the retrieval config the agent loop expects.
# Leave this running in its own terminal, then run run_agentloop.py.
#
# Override the budget knob inline if you want, e.g.:
#   SEMVEC_CONTEXT_BUDGET_CHARS=24000 ./serve.sh
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "Missing .env — run ./setup.sh first, then fill in SEMVEC_LICENSE_KEY." >&2
  exit 1
fi
KEY=$(grep '^SEMVEC_LICENSE_KEY=' .env | cut -d= -f2-)
if [ -z "$KEY" ]; then
  echo "SEMVEC_LICENSE_KEY is empty in .env." >&2
  exit 1
fi

SEMVEC_LICENSE_KEY="$KEY" \
SEMVEC_CONTEXT_BUDGET_CHARS="${SEMVEC_CONTEXT_BUDGET_CHARS:-16000}" \
SEMVEC_RUN_TOP_K="${SEMVEC_RUN_TOP_K:-30}" \
SEMVEC_HYBRID_BM25=1 \
SEMVEC_RERANK_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2 \
  .venv/bin/semvec serve --host 127.0.0.1 --port 8083 --log-level info
