#!/usr/bin/env python3
"""LLM-as-judge code-quality scoring over already-generated outputs (no regen).

A stronger model (default gpt-oss-20b) scores each saved agent-loop output on a
rubric — an independent cross-check of the substring compliance metric. Writes
quality.json into the run dir and reports/quality.md.

Usage:
  python score_quality.py results/agentloop_20260530_024203
  python score_quality.py results/agentloop_<ts> --judge-model openai/gpt-oss-20b
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from runner.llm import LLMClient
from runner.judge import judge_output, aggregate_quality
from runner import report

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
    ap = argparse.ArgumentParser(description="LLM-as-judge code-quality scoring")
    ap.add_argument("run_dir")
    ap.add_argument("--judge-model", default="openai/gpt-oss-20b")
    args = ap.parse_args()

    run_dir = Path(args.run_dir)
    files = sorted(run_dir.glob("T*.json"))
    if not files:
        sys.exit(f"no T*.json in {run_dir}")

    llm = LLMClient(os.environ["OPENAI_BASE_URL"], os.environ.get("OPENAI_API_KEY", "lm-studio"))
    print(f"judging {len(files)} outputs with {args.judge_model} (blind to mode)…")

    judged = []
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        scores = judge_output(llm, args.judge_model, d["prompt"], d.get("output", ""))
        judged.append({"task_id": d["task_id"], "mode": d["mode"], "scores": scores})
        ov = round(sum(scores.values()) / len(scores), 2) if scores else "—"
        print(f"  {d['task_id']:5} {d['mode']:9} overall={ov} {scores or '(unparseable/empty)'}", flush=True)

    (run_dir / "quality.json").write_text(json.dumps(judged, indent=2), encoding="utf-8")
    agg = aggregate_quality(judged)

    reports_dir = ROOT / "reports"
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "quality.md").write_text(report.build_quality_table(agg), encoding="utf-8")
    print("\n=== aggregate ===")
    print(json.dumps(agg, indent=2))
    print(f"\nwrote {run_dir}/quality.json and reports/quality.md")


if __name__ == "__main__":
    main()
