"""Result-record assembly + spec rendering shared by the agent loop.

A *record* is the JSON-serializable per-task dict written to
results/agentloop_<ts>/T<NN>_agentloop.json, including compliance scoring.
"""
from __future__ import annotations

from dataclasses import asdict

from runner import compliance


def full_spec_text(spec: list[tuple[str, str]]) -> str:
    """Render the whole spec as tagged lines — used only to size the
    full-injection baseline the agent loop tracks for feasibility."""
    return "\n".join(f"[{cat}] {text}" for cat, text in spec)


def make_record(task: dict, mode: str, model: str, output: str,
                usage: dict, seconds: float, *,
                retrieved_tags: list[str] | None = None,
                context: str | None = None) -> dict:
    """Assemble one JSON-serializable result record, including compliance."""
    result = compliance.evaluate(output, task["expected_rules"])
    return {
        "task_id": task["id"],
        "label": task["label"],
        "prompt": task["prompt"],
        "mode": mode,
        "model": model,
        "input_tokens": usage.get("prompt_tokens", 0),
        "output_tokens": usage.get("completion_tokens", 0),
        "total_seconds": round(seconds, 2),
        "expected_categories": task["expected_categories"],
        "retrieved_tags": retrieved_tags or [],
        "retrieved_context": context or "",
        "output": output,
        "compliance": {
            "expected_rule_hits": result.expected_rule_hits,
            "expected_rule_total": result.expected_rule_total,
            "compliance_score": result.compliance_score,
            "tag_references_count": result.tag_references_count,
            "tag_references": result.tag_references,
            "violations_count": result.violations_count,
            "violations": [asdict(v) for v in result.violations],
        },
    }
