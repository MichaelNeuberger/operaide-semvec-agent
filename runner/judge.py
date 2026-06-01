"""LLM-as-judge: rate generated code on a quality rubric, independent of the
expected-rule substring metric. The judge is BLIND to which retrieval mode
produced the output, so semvec and full are scored on the same footing.

Caveat: the judge sees a code fragment without execution — it rates *apparent*
quality (correctness, structure, semantic rule-adherence, completeness), not
verified runtime correctness.
"""
from __future__ import annotations

import json
import re
import statistics as st

DIMENSIONS = ["correctness", "structure", "rule_adherence", "completeness"]

_RUBRIC = """\
You are a senior staff frontend engineer reviewing a Next.js/TypeScript code snippet a
junior produced for a task. Judge ONLY the code's quality, not its length. Score each
dimension as an integer 1-5 (5 = excellent):
- correctness: does it plausibly do what the task asks, with sound logic and APIs?
- structure: readability, componentization, naming, maintainability.
- rule_adherence: does it actually FOLLOW good Next.js/React conventions in substance
  (server/client split, data fetching, accessibility, typing) — not just mention them?
- completeness: does it cover the task (states, edge cases) vs being a stub?

Return ONLY a JSON object, no prose:
{"correctness":N,"structure":N,"rule_adherence":N,"completeness":N,"note":"<=12 words"}"""


def build_judge_prompt(task_prompt: str, code: str) -> str:
    """Blind judge prompt: task + code only, no mode hint."""
    return f"{_RUBRIC}\n\n## Task\n{task_prompt}\n\n## Code to review\n{code}"


def _coerce_score(v) -> int | None:
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return max(1, min(5, n))


def parse_judge_response(text: str) -> dict | None:
    """Extract the JSON object and return clamped integer scores for all DIMENSIONS,
    or None if it can't be parsed / a dimension is missing."""
    matches = re.findall(r"\{.*?\}", text, re.DOTALL)
    for blob in matches:
        try:
            obj = json.loads(blob)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        scores: dict[str, int] = {}
        ok = True
        for d in DIMENSIONS:
            s = _coerce_score(obj.get(d))
            if s is None:
                ok = False
                break
            scores[d] = s
        if ok:
            note = obj.get("note")
            if isinstance(note, str) and note.strip():
                scores["note"] = note.strip()[:120]
            return scores
    return None


def aggregate_quality(judged: list[dict]) -> dict:
    """Mean per-dimension + overall score per mode, plus per-mode counts."""
    by_mode: dict[str, list[dict]] = {}
    for j in judged:
        if not j.get("scores"):
            continue
        by_mode.setdefault(j["mode"], []).append(j["scores"])

    agg: dict = {"n": {}}
    for mode, rows in by_mode.items():
        agg["n"][mode] = len(rows)
        per_dim = {d: round(st.mean(r[d] for r in rows), 2) for d in DIMENSIONS}
        per_dim["overall"] = round(st.mean(per_dim[d] for d in DIMENSIONS), 2)
        agg[mode] = per_dim
    return agg


def judge_output(llm, model: str, task_prompt: str, code: str) -> dict | None:
    """Run one judge call and return parsed scores (or None on failure/refusal)."""
    if not code.strip():
        return None
    system = "You are a strict, fair senior code reviewer. Output only JSON."
    out, _ = llm.chat(system, build_judge_prompt(task_prompt, code), model=model, max_tokens=512)
    return parse_judge_response(out)
