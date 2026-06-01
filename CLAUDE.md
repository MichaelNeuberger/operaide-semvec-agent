# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A self-contained demo: an Operaide-class coding agent driving a small local LLM, backed by a
**semvec** semantic-memory layer, building one **50-task coherent SaaS project** end to end.
The repo *is* the harness — no application code ships here. Two services must run for any
LLM-touching command: the **semvec server** (this repo's `.venv`, port 8082, via `serve.sh`)
and **LM Studio** (the local LLM, port 1234).

## Commands

```bash
./setup.sh                                   # one-time: build .venv (semvec[api] + torch CPU + sentence-transformers + bm25s), create .env
./serve.sh                                   # start semvec server on :8082 (leave running)

.venv/bin/python run_agentloop.py --ingest-cache results/standard_cache.json   # the 50-task loop (cached ingest)
.venv/bin/python score_quality.py results/agentloop_<ts> --judge-model qwen/qwen3-vl-8b
.venv/bin/python -m pytest -q                # logic suite, no services needed
.venv/bin/python -m pytest tests/test_agentloop_repair.py -q   # single file
```

## Architecture

Ingest the 353-rule standard **once** → per task: retrieve rules (`/v1/run`) + query the
literal cache for existing code symbols → focused prompt → LLM → CI-green gate (with one
self-repair retry) → on acceptance write code back to both stores. Per-task JSON lands in
`results/agentloop_<ts>/`; the loop report in `reports/agentloop.md`.

- `spec/operaide_standard.py` — 353 atomic `(CATEGORY, rule)` tuples across 19 domains.
- `tasks/project50.py` — 50 coherent SaaS tasks in build order (foundations first, so later
  tasks reuse earlier symbols via the literal cache).
- `runner/memory.py` — semvec REST client. Channels: **semantic** (`/v1/run`+`/v1/store`) and
  the **literal cache** (`/v1/session/{id}/entities`; entity `kind` ∈
  variable/function/class/path/error/signature/constant/type — `rule` 422s). Plus
  `export_session`/`import_session` for the `--ingest-cache`.
- `runner/agentloop.py` — accumulating loop: gated re-ingest + literal-cache index +
  **one self-repair retry** (`max_repairs=1`: on a CI-blocking violation, regenerate with the
  failing checks fed back) + full-injection feasibility tracking. Records carry a `repaired` flag.
- `runner/compliance.py` — anti-pattern detection with eslint severity. Inline-code-span
  mentions (`` `<img>` ``) are stripped before detection so prose doesn't false-positive.
- `runner/record.py`, `runner/judge.py`, `runner/report.py`, `runner/llm.py` — record assembly,
  LLM-as-judge, markdown reports, OpenAI-compatible chat client (ground-truth token usage).

## Non-obvious gotchas

- **LM Studio must load gemma with `n_ctx` ≥ 8192** (retrieved context ~4.2k tokens); the default
  4096 makes every task 400 with `n_keep >= n_ctx`.
- **`sentence-transformers` + `bm25s` are required** (installed by `setup.sh`): without the embedder
  `/v1/session/create` 500s; without `bm25s` the hybrid `[TAG]` routing degrades to ~33–50% coverage.
- **`--ingest-cache` is the way to skip the ~8-min ingest** (session export/import, ~0.1 s import).
  The embedder sidecar and `/v1/memory` inject were tried and don't work for this (sidecar fragile
  in WSL; `/v1/memory` injects aren't retrievable).
- On CPU gemma generates ~12 tok/s; `--max-tokens 2000` is enough for a code fragment (5000 is needlessly slow).
- `.env` (git-ignored) holds the semvec license JWT + LLM endpoint — never commit it.
