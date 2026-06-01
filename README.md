# Operaide Coding Agent on a Local LLM — Semvec Memory Layer

A self-contained demo of what a semantic memory layer (**semvec**) buys an
Operaide-class **coding agent** running against a **small local LLM**, shown by
building one **50-feature SaaS project end to end**.

The bottleneck for such an agent isn't the model — it's the *system prompt*: the
document that codifies "what an Operaide app must look like." Inject it whole on every
turn and you saturate the context budget, slow generation, and leave no room for the
project's own accumulating code. This repo turns that standard into a **queryable
memory** and proves the agent keeps building long after a full-injection agent can't.

## What it does

One accumulating semvec session simulates how an Operaide agent actually works over a
real project — it keeps building, reuses its own earlier code, and only merges code that
passes a CI-green gate:

1. **Ingest once.** The ~353-rule Operaide App Standard (`spec/operaide_standard.py`, 19
   domains) is chunked into the session's semantic memory a single time.
2. **Per task, retrieve two ways.** Semantic memory (`/v1/run`) returns the standard's
   rules relevant to this task; the **literal cache** (`/v1/session/{id}/entities`) returns
   the exact code symbols (`function`/`class`/`type`/`path`) created in earlier tasks, so
   the agent reuses instead of duplicating.
3. **Generate** with a focused prompt = retrieved rules + existing-code index.
4. **Gate (CI-green proxy).** Accept only output with no *merge-blocking* violations
   (eslint-grounded severity: raw `<img>`, Pages Router, Prisma, `dangerouslySetInnerHTML`,
   clickable `<div>` block; `no-console`/`no-explicit-any` are warnings). On a block the
   agent does **one self-repair retry** — it regenerates with the failing checks fed back,
   mirroring a real coding agent reacting to a red build.
5. **Write back** accepted code into both stores (semantic summary + literal-cache symbols),
   so the project memory grows while the per-task prompt stays bounded.

Throughout, the loop tracks what a **full-injection** agent would have to feed each turn
(spec + all accepted code so far) and flags where that exceeds the model's context window.

## Headline result (measured)

50-task coherent project (`gemma-4-e4b`, 32k window; full report in
[`reports/agentloop.md`](reports/agentloop.md)):

| | semvec agent | full-injection agent |
|---|---|---|
| per-task input tokens | **flat ~4.0–4.4k** | grows past **60k** |
| feasible across the whole project? | **yes** | **no — exceeds the 32k window at task 11** |
| CI-green tasks merged | **50/50** (3 self-repaired) | (same model) |

This is the real argument: **full-injection isn't just expensive, it becomes impossible**
once the project's own code has to ride along in context. By task 11 the full-injection
prompt no longer fits the 32k window; it keeps climbing past 60k. The semvec agent's
per-task prompt never moves off ~4.4k because retrieval is bounded, and it keeps building
with a queryable code index.

**Code-quality cross-check (LLM-as-judge, blind):** on the tasks T01–T10 where full-injection
*can* still run, semvec reaches **93% of full-injection's judged quality (3.35 vs 3.60) at 65%
fewer input tokens** (~4.2k vs ~12k) — and past the crossover there is no full-injection column
to compare against, because it cannot run at all. Over all 50 tasks semvec averages **3.30/5**.
Full scale, distribution, and per-task notes in [`reports/quality.md`](reports/quality.md).

## Setup

Two services must run: the **semvec server** (this repo, one venv) and **LM Studio** (the LLM).

```bash
./setup.sh                  # builds .venv with semvec[api] + torch (CPU) + sentence-transformers + bm25s, creates .env
# edit .env: SEMVEC_LICENSE_KEY + the LM Studio endpoint
./serve.sh                  # starts the semvec server on :8082 (leave running)
```

**LM Studio** (the local LLM): load `google/gemma-4-e4b` **with a context length ≥ 8192**
(the retrieved context alone is ~4.2k tokens; the default 4096 makes every task fail with a
`n_keep >= n_ctx` 400). If running from WSL, enable "Serve on Local Network" and point
`OPENAI_BASE_URL` at the host IP (not `localhost`).

## Run

```bash
.venv/bin/python run_agentloop.py                                  # the 50-task agent loop (~2 h on CPU)
.venv/bin/python run_agentloop.py --ingest-cache results/standard_cache.json   # skip the ~8-min ingest on repeat runs
.venv/bin/python score_quality.py results/agentloop_<ts> --judge-model qwen/qwen3-vl-8b
.venv/bin/python -m pytest -q                                      # logic test suite (no services needed)
```

**Skip the ingest on repeat runs** with `--ingest-cache PATH`: the first run ingests the 353
rules, then exports the session state to that file; later runs import it in ~0.1 s (vs ~8 min).

Each task's record is written to `results/agentloop_<ts>/` as it completes; a failed call is
recorded and skipped rather than aborting the run.

## Architecture

```
spec/operaide_standard.py   353 atomic (CATEGORY, rule) tuples across 19 domains — the standard
tasks/project50.py          50 coherent SaaS tasks in build order (foundations → … → ops)
runner/memory.py            semvec REST client — session, ingest, retrieve, literal cache, export/import
runner/llm.py               OpenAI-compatible chat client (LM Studio); ground-truth token usage
runner/compliance.py        scores output: tag refs, expected-rule hits, anti-pattern violations (with severity)
runner/record.py            per-task result-record assembly + spec rendering
runner/agentloop.py         the accumulating loop: gated re-ingest + literal cache + self-repair + feasibility tracking
runner/judge.py             LLM-as-judge code-quality rubric
runner/report.py            markdown reports (loop + judge)
run_agentloop.py            entry point — the 50-task agent loop
score_quality.py            entry point — LLM-as-judge scoring over a finished run
```

## Notes

- **`sentence-transformers` and `bm25s` are required** (installed by `setup.sh`). Without the
  embedder, `/v1/session/create` 500s; without `bm25s`, the hybrid `[TAG]` routing degrades.
- **Token counts** are the API `usage` block (ground truth), never tiktoken estimates.
- On CPU, `gemma-4-e4b` generates ~12 tok/s; `--max-tokens 2000` is plenty for a code fragment.
- Internal validation artifact — Versino PsiOmega GmbH. Supply your own semvec license in `.env`.
