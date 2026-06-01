#!/usr/bin/env python3
"""Run the Operaide coding agent over a 50-task coherent project, backed by a
semvec memory layer.

One accumulating semvec session ingests the Operaide App Standard once, then for
each task retrieves the relevant rules + the code symbols built in earlier tasks
(literal cache), generates code with a focused prompt, gates on CI-green (with one
self-repair retry on a blocking violation), and writes accepted code back. It also
tracks where a full-injection agent (spec + all accepted code) would blow the
model's context window.

Usage:
  python run_agentloop.py
  python run_agentloop.py --context-window 32768 --max-tokens 2000
  python run_agentloop.py --ingest-cache results/standard_cache.json   # skip re-ingest
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from spec.operaide_standard import OPERAIDE_SPEC
from tasks.project50 import get_tasks, PROJECT_ORDER
from runner.record import full_spec_text
from runner.llm import LLMClient
from runner.memory import SemvecMemory
from runner.agentloop import run_agent_loop, build_loop_report

ROOT = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())


def main() -> None:
    _load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser(description="Operaide × Semvec agent loop (50-task project)")
    p.add_argument("--model", default=os.environ.get("LLM_MODEL", "google/gemma-4-e4b"))
    p.add_argument("--max-tokens", type=int, default=2000)
    p.add_argument("--context-window", type=int, default=32768,
                   help="assumed model context window for the full-injection feasibility check")
    p.add_argument("--ingest-cache", default=None, metavar="PATH",
                   help="path to cache file: write after first ingest, import on subsequent runs")
    p.add_argument("--mode", default="agentloop", choices=["agentloop", "full"],
                   help="agentloop (default) = semvec retrieval; full = full-injection baseline (no retrieval)")
    p.add_argument("--max-tasks", type=int, default=None,
                   help="run only the first N tasks (e.g. --mode full --max-tasks 10 for the in-window baseline)")
    args = p.parse_args()

    tasks = get_tasks(PROJECT_ORDER)
    if args.max_tasks is not None:
        tasks = tasks[:args.max_tasks]
    spec_tokens = len(full_spec_text(OPERAIDE_SPEC)) // 4  # ~chars/4 estimate of full-injection size

    llm = LLMClient(os.environ["OPENAI_BASE_URL"], os.environ.get("OPENAI_API_KEY", "lm-studio"))
    mem = SemvecMemory(os.environ["SEMVEC_URL"], os.environ["SEMVEC_LICENSE_KEY"])

    ts = time.strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "results" / f"{args.mode}_{ts}"
    print(f"{args.mode} · {len(tasks)} tasks · model {args.model} · window {args.context_window} · "
          f"spec≈{spec_tokens} tok\nresults → {out_dir}")

    steps = run_agent_loop(tasks, OPERAIDE_SPEC, llm=llm, mem=mem, model=args.model,
                           max_tokens=args.max_tokens, out_dir=out_dir,
                           spec_tokens=spec_tokens, window=args.context_window,
                           ingest_cache=args.ingest_cache, mode=args.mode)

    if args.mode == "full":
        print(f"\nfull-injection baseline → {out_dir} (judge it against the semvec run with score_quality.py)")
        return
    reports_dir = ROOT / "reports"
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "agentloop.md").write_text(
        build_loop_report(steps, spec_tokens, args.context_window), encoding="utf-8")
    print(f"\nreport → {reports_dir}/agentloop.md")


if __name__ == "__main__":
    main()
