#!/usr/bin/env python3
"""LLM-as-judge code-quality scoring over already-generated outputs (no regen).

A stronger model scores each saved output on a 1-5 rubric, blind to which mode
produced it. Pass one or more run dirs; passing both the semvec run and a
full-injection baseline (run_agentloop.py --mode full) lets the report anchor
semvec quality against full-injection. Writes quality.json into the first run
dir and the report to reports/quality.md.

Usage:
  python score_quality.py results/agentloop_<ts> --judge-model qwen/qwen3-vl-8b
  python score_quality.py results/agentloop_<ts> results/full_<ts> --judge-model qwen/qwen3-vl-8b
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
    ap.add_argument("run_dir", nargs="+",
                    help="one or more run dirs (e.g. the semvec run and the full-injection baseline)")
    ap.add_argument("--judge-model", default="openai/gpt-oss-20b")
    args = ap.parse_args()

    files = sorted(p for d in args.run_dir for p in Path(d).glob("T*.json"))
    if not files:
        sys.exit(f"no T*.json in {args.run_dir}")
    # Shuffle so the judge sees modes interleaved, not all-semvec-then-all-full (mode-blindness).
    import random
    random.shuffle(files)
    out_dir = Path(args.run_dir[0])

    llm = LLMClient(os.environ["OPENAI_BASE_URL"], os.environ.get("OPENAI_API_KEY", "lm-studio"))
    print(f"judging {len(files)} outputs with {args.judge_model} (blind to mode)…")

    judged = []
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        scores = judge_output(llm, args.judge_model, d["prompt"], d.get("output", ""))
        note = scores.pop("note", None) if scores else None
        judged.append({"task_id": d["task_id"], "mode": d["mode"], "scores": scores, "note": note,
                       "input_tokens": d.get("input_tokens", 0)})
        ov = round(sum(scores.values()) / len(scores), 2) if scores else "—"
        print(f"  {d['task_id']:5} {d['mode']:9} overall={ov} {scores or '(unparseable/empty)'}", flush=True)

    (out_dir / "quality.json").write_text(json.dumps(judged, indent=2), encoding="utf-8")
    agg = aggregate_quality(judged)

    reports_dir = ROOT / "reports"
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "quality.md").write_text(
        report.build_quality_table(agg, judged, args.judge_model), encoding="utf-8")
    print("\n=== aggregate ===")
    print(json.dumps(agg, indent=2))
    print(f"\nwrote {out_dir}/quality.json and reports/quality.md")


if __name__ == "__main__":
    main()
