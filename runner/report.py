"""Markdown report for the LLM-as-judge code-quality scores.

The judge aggregate is produced by runner.judge.aggregate_quality over the
per-task records in a results/agentloop_<ts>/ run directory.
"""
from __future__ import annotations


def build_quality_table(agg: dict) -> str:
    """Markdown table of LLM-as-judge quality scores (1-5) per mode."""
    from runner.judge import DIMENSIONS
    modes = [m for m in ("semvec", "full", "agentloop") if m in agg]
    lines = [
        "# Code-quality (LLM-as-judge, 1–5)",
        "",
        "A stronger model scored each generated output on a rubric. It rates "
        "*apparent* quality of the code fragment (no execution), as an independent "
        "cross-check of the substring compliance metric.",
        "",
        "| Dimension | " + " | ".join(f"{m} (n={agg['n'].get(m,0)})" for m in modes) + " |",
        "|---|" + "---|" * len(modes),
    ]
    for d in DIMENSIONS + ["overall"]:
        row = " | ".join(f"{agg[m].get(d, '—')}" for m in modes)
        lines.append(f"| {d} | {row} |")
    return "\n".join(lines)
