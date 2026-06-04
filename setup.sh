#!/usr/bin/env bash
# One-time setup: build a single venv with the semvec server + this harness.
# Idempotent — safe to re-run.
set -euo pipefail
cd "$(dirname "$0")"

python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip

# CPU-only torch first, so the semvec install below reuses it instead of
# pulling the multi-GB CUDA build. --extra-index-url keeps PyPI available for
# torch's general deps (fsspec, jinja2, …) that the PyTorch index may not serve
# reliably; the +cpu wheel still comes from the PyTorch index. The longer timeout
# + retries guard against PyTorch-index read timeouts that otherwise send pip
# backtracking through every torch version.
pip install torch \
    --index-url https://download.pytorch.org/whl/cpu \
    --extra-index-url https://pypi.org/simple \
    --timeout 60 --retries 5

pip install -r requirements.txt

# Pre-fetch the embedding + re-rank models now, so the first server start and the
# first agent-loop run aren't blocked on a ~1.3 GB download. These names match the
# embedder in runner/memory.py and SEMVEC_RERANK_MODEL in serve.sh — keep them in sync.
echo
echo ">> Pre-fetching embedding + re-rank models (~1.3 GB, one time)…"
python -c "
from sentence_transformers import SentenceTransformer, CrossEncoder
SentenceTransformer('paraphrase-multilingual-mpnet-base-v2')   # semvec embedder (dim 768)
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')           # retrieval re-ranker
print('   models cached under ~/.cache/huggingface')
"

if [ ! -f .env ]; then
  cp .env.example .env
  echo
  echo ">> Created .env from .env.example — fill in SEMVEC_LICENSE_KEY and the LLM endpoint."
fi

echo
echo "Setup complete. Next:"
echo "  1. ./serve.sh                       # start the semvec server (leave running)"
echo "  2. .venv/bin/python run_agentloop.py   # run the agent loop"
