# Operaide Coding Agent on a Local LLM — Semvec Memory Layer

A self-contained demo of what a semantic memory layer (**semvec**) buys an Operaide-class
**coding agent** running against a **small local LLM** — shown by building one **50-feature SaaS
project end to end** and measuring it against the obvious alternative (injecting the whole
standard into every prompt).

**The problem.** An Operaide coding agent must follow a large "app standard" (stack choices,
component contracts, auth/accessibility rules — ~353 rules here). The naïve approach injects
that whole standard into the system prompt on every turn. On a small local model with a fixed
context window that (a) wastes most of the budget re-reading the same rules, and (b) becomes
*impossible* once the project's own accumulating code also has to ride along in the prompt.

**What semvec does about it.** It stores the standard once as a queryable memory and returns
only the handful of rules relevant to each task, keeping the per-task prompt small and flat —
so the agent keeps building long after a full-injection agent runs out of context window.

---

## What semvec buys you (measured, not estimated)

50-task project, model `google/gemma-4-e4b`, 32,768-token window:

| | semvec agent | full-injection agent |
|---|---|---|
| input tokens per task | **flat ~4.0–4.4k** | grows 13.7k → **110k** |
| finishes the 50-task project? | **yes (50/50 CI-green)** | **no — prompt exceeds the 32k window at task 11** |
| code quality, tasks T01–T10¹ | **3.35 / 5** | 3.60 / 5 |

¹ T01–T10 are the only tasks whose full-injection prompt still fits the window, so they are the
only fair quality comparison. There: **semvec reaches 93 % of full-injection's judged quality at
65 % fewer input tokens.** Past task 10 there is no full-injection column at all — that agent
can no longer run, while semvec finishes all 50 (overall judge score 3.30/5 across the full project).

**The headline isn't "semvec writes better code" — it's "semvec writes nearly-as-good code at a
third of the prompt, and is the only mode that can finish the project."** Full detail:
[`reports/agentloop.md`](reports/agentloop.md) (feasibility) and
[`reports/quality.md`](reports/quality.md) (quality, with per-task judge notes).

---

## How semvec is used here

semvec runs as a local server (`semvec serve`, started by `./serve.sh`) that this harness talks
to over REST (`runner/memory.py`). One **session** holds the project's memory across all 50 tasks.
It is used through two channels:

1. **Semantic memory** — `POST /v1/run` (retrieve) and `/v1/store` (write).
   - *Ingest (once):* each of the 353 rules is stored as a `[TAG] rule text` chunk.
   - *Retrieve (per task):* the task prompt is sent to `/v1/run`; semvec returns only the most
     relevant rules. Ranking is **hybrid** — sentence-embedding similarity + BM25 lexical match on
     the `[TAG]` prefixes + a cross-encoder re-rank — bounded by `SEMVEC_CONTEXT_BUDGET_CHARS` so
     the returned context stays ~4k tokens no matter how big the standard grows.
2. **Literal cache** — `/v1/session/{id}/entities`. After each accepted task the agent registers
   the exact code symbols it created (e.g. `function`/`class`/`type`/`path`); later tasks query it to
   reuse existing code instead of re-inventing it.

Per task the loop: **retrieve** relevant rules + existing symbols → **generate** with that focused
prompt → **gate** (accept only if no merge-blocking violation; one self-repair retry on a failure,
feeding the failing check back) → on acceptance **write** the code + its symbols back into both
channels. So project memory grows while the per-task prompt stays bounded.

The session state can be **exported and re-imported** (`/v1/session/{id}/export`+`/import`), which
is how `--ingest-cache` skips the one-time ~8-minute ingest on repeat runs (re-import is ~0.1 s).

---

## Prerequisites

- **Linux / macOS / WSL** with **bash** and **Python 3.10+** (`python3 --version`).
- **~4 GB free disk** — CPU PyTorch (~200 MB) + the embedding/re-rank models (~1.3 GB, fetched
  during `setup.sh`) + dependencies.
- A **semvec license key** (a JWT). The server refuses to start without it.
- **LM Studio** (or any OpenAI-compatible local LLM server) able to load `google/gemma-4-e4b`.
- Internet access during `setup.sh` only (to download the Python packages + the embedding models).

---

## Installation (step by step)

**1. Build the environment.** From the repo root:

```bash
./setup.sh
```

This creates `./.venv`, installs CPU PyTorch, `semvec[api]`, `sentence-transformers`, `bm25s`,
`requests`, `pytest`, **pre-downloads the embedding + re-rank models (~1.3 GB) so nothing else
has to fetch them later**, and copies `.env.example` → `.env`. Allow a few minutes (PyTorch +
model download). It is idempotent — safe to re-run (cached models are not re-downloaded).

**2. Verify the install without any services:**

```bash
.venv/bin/python -m pytest -q          # expect: all tests pass
```

Green tests confirm the code + dependencies are sound before you wire up the two services.

**3. Fill in `.env`** (created by step 1):

```ini
SEMVEC_URL=http://127.0.0.1:8082
SEMVEC_LICENSE_KEY=<your-semvec-license-jwt>
OPENAI_BASE_URL=http://<llm-host>:1234/v1     # LM Studio endpoint (see note below)
OPENAI_API_KEY=lm-studio                      # any non-empty string; LM Studio ignores it
LLM_MODEL=google/gemma-4-e4b
```

**Finding `<llm-host>`:** if LM Studio runs on the same machine and you are *not* in WSL, use
`127.0.0.1`. If this harness runs in **WSL** and LM Studio on the **Windows host**, `localhost`
won't reach it — and crucially **neither will the LAN IP that LM Studio shows in its UI** (WSL2
is a NAT network). The address that works is the **WSL default gateway**, which *is* the Windows
host from inside WSL2:

```bash
ip route show default | awk '{print $3}'      # e.g. 172.27.128.1  → OPENAI_BASE_URL=http://172.27.128.1:1234/v1
```

This IP can change across reboots; if LLM calls later time out, re-check it.

**4. Start the semvec server** (leave it running in its own terminal):

```bash
./serve.sh
```

It logs `Uvicorn running on http://127.0.0.1:8082` (the embedding models were already fetched in
step 1, so there is no download here). Verify from another terminal:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8082/      # 401 = up (auth required) — good
```

**5. Start LM Studio** (the local LLM):

- Load **`google/gemma-4-e4b`** with a **context length (`n_ctx`) of at least 8192** (16384 is
  comfortable). The retrieved context alone is ~4.2k tokens; with the default 4096 every task
  fails with a `n_keep >= n_ctx` 400 error.
- Start its **local server** on port 1234. If LM Studio runs on a different machine than this
  harness (e.g. Windows host, harness in WSL), enable **"Serve on Local Network"** and set
  `OPENAI_BASE_URL` in `.env` to that host's IP.
- (Optional, for the quality report) also have a stronger judge model available, e.g.
  `qwen/qwen3-vl-8b`.

---

## Running it

```bash
# First run: ingests the 353 rules once (~8 min), then runs all 50 tasks (~2 h on CPU).
# --ingest-cache writes the ingested session to a file so later runs skip the ingest (~0.1 s).
.venv/bin/python run_agentloop.py --ingest-cache results/standard_cache.json

# Result reports are written to:
#   reports/agentloop.md   — feasibility (token trajectory, crossover, per-task table)
#   results/agentloop_<ts>/ — one JSON record per task
```

**The ingest runs once, not every run.** The first run with `--ingest-cache` ingests the 353
rules into the semvec session (**~8 min**, one time) and writes the session state to
`results/standard_cache.json`. **Every later run with the same flag imports that file in ~0.1 s
and skips the ingest entirely** — so you pay the 8 minutes exactly once on this machine. (The
cache file is *not* shipped in this repo; your first run creates it. If you run *without*
`--ingest-cache`, the ingest happens on every run.) Delete the file to force a fresh ingest.

> Two separate one-time costs not to confuse: the **embedding models** (~1.3 GB) are downloaded
> during `./setup.sh`; the **353-rule ingest** (~8 min) happens on the first agent-loop run.

**Optional — reproduce the quality comparison** (this is how `reports/quality.md` is produced):

```bash
# 1. generate the full-injection baseline on the 10 window-fitting tasks (~35 min)
.venv/bin/python run_agentloop.py --mode full --max-tasks 10
# 2. judge the semvec run and the baseline together, blind, with per-task notes
.venv/bin/python score_quality.py results/agentloop_<ts> results/full_<ts> --judge-model qwen/qwen3-vl-8b
#    → writes reports/quality.md
```

`reports/agentloop.md` and `reports/quality.md` in this repo are reference outputs from a real run,
so you can see the expected result before running anything yourself.

---

## Architecture

```
spec/operaide_standard.py   353 atomic (CATEGORY, rule) tuples across 19 domains — the standard under test
tasks/project50.py          50 coherent SaaS tasks in build order (foundations → … → ops)
runner/memory.py            semvec REST client — session, ingest, retrieve, literal cache, export/import
runner/llm.py               OpenAI-compatible chat client (LM Studio); ground-truth token usage
runner/compliance.py        scores output: tag refs, expected-rule hits, anti-pattern violations (eslint severity)
runner/record.py            per-task result-record assembly + spec rendering
runner/agentloop.py         the accumulating loop: retrieve + gate + self-repair + write-back + feasibility tracking
runner/judge.py             LLM-as-judge code-quality rubric
runner/report.py            markdown reports (feasibility + quality)
run_agentloop.py            entry point — the agent loop (--mode agentloop|full, --ingest-cache, --max-tasks)
score_quality.py            entry point — blind LLM-as-judge scoring over finished run(s)
```

---

## Troubleshooting

| Symptom | Cause & fix |
|---|---|
| every task errors with HTTP **400**, `n_keep … >= n_ctx 4096` | gemma loaded with the default 4096 window — reload it in LM Studio with **`n_ctx ≥ 8192`**. |
| every task **REJECT** with `sv_in=0`, error **ConnectTimeout** / **000** | the LLM endpoint is wrong/unreachable (this is the #1 gotcha). Start LM Studio's server, enable "Serve on Local Network", and set `OPENAI_BASE_URL` to the **current** Windows host IP — from WSL: `ip route show default \| awk '{print $3}'`. The IP drifts across reboots, so re-check it if a previously-working setup starts timing out. |
| `/v1/session/create` returns **500** `No embedder available` | `sentence-transformers` missing — re-run `./setup.sh`. |
| server logs `bm25s nicht installiert` and retrieval looks generic | `bm25s` missing — re-run `./setup.sh`; it powers the `[TAG]` routing. |
| server won't start | `SEMVEC_LICENSE_KEY` empty or invalid in `.env`. |

---

## Notes

- **Token counts** come from the LLM API `usage` block (ground truth), never tiktoken estimates,
  so the token figures are exact. Quality/CI numbers can wobble a few points run-to-run because
  LM Studio's `seed` support is only partial.
- On CPU, `gemma-4-e4b` generates ~12 tok/s; `--max-tokens 2000` is plenty for a code fragment.
- The full-injection token trajectory in `reports/agentloop.md` is a *projection* (spec + accepted
  code), labelled as such — only the semvec column is a measured run.
- Internal validation artifact — Versino PsiOmega GmbH. Supply your own semvec license in `.env`.
