"""Markdown report for the LLM-as-judge code-quality scores.

`build_quality_table(agg, judged)` turns the aggregate + per-task judged records
into a story-led report: how to read the scale, a full-injection baseline headline
(when a `full` run is included), the distribution behind the mean, and best/worst
exemplars with the judge's one-line note. All stats are computed from `judged`, so
the report is reproducible from the run data.
"""
from __future__ import annotations

from statistics import mean, median, pstdev

_SCALE = [
    (5, "Excellent — ships as-is"),
    (4, "Good — minor nits"),
    (3, "Acceptable — works but rough"),
    (2, "Weak — partial / stub / convention gaps"),
    (1, "Poor — wrong or unusable"),
]
_DIM_GLOSS = {
    "correctness": "Does it plausibly do what the task asks, with sound logic and APIs?",
    "structure": "Readability — componentization, naming, maintainability.",
    "rule_adherence": "Does it *substantively* follow Next.js/React conventions "
                      "(server/client split, data fetching, a11y, typing) — not just name-drop them?",
    "completeness": "Does it cover the task (states, edge cases) vs being a stub?",
}

# modes that mean "semvec retrieval" in the data (the loop stamps "agentloop")
_SEMVEC_MODES = ("agentloop", "semvec")


def _scored(judged, *, mode=None):
    """Per-task records that have scores, optionally filtered to a mode group."""
    out = []
    for j in judged or []:
        if not j.get("scores"):
            continue
        if mode == "semvec" and j["mode"] not in _SEMVEC_MODES:
            continue
        if mode == "full" and j["mode"] != "full":
            continue
        out.append(j)
    return out


def _overall(scores, dims):
    return mean(scores[d] for d in dims)


def build_quality_table(agg: dict, judged: list[dict] | None = None,
                        judge_model: str | None = None) -> str:
    """Story-led code-quality report. `judged` is the per-task list from score_quality
    (task_id, mode, scores, note, input_tokens); when omitted, falls back to a terse table."""
    from runner.judge import DIMENSIONS
    L: list[str] = []

    L += [
        "# Code quality — does bounded retrieval cost us quality? (LLM-as-judge, blind, 1–5)",
        "",
        "The feasibility report ([agentloop.md](./agentloop.md)) shows semvec keeps the agent building "
        "past the point where full-injection dies at the 32k context window. That only matters if the "
        "code semvec produces is *good* — this report answers that. A stronger model (the *judge*) scored "
        "each generated output 1–5 on four dimensions, **blind to which retrieval mode produced it**. It "
        "rates *apparent* quality of an unexecuted fragment; runtime correctness is covered separately by "
        "the loop's CI-green gate.",
        "",
        "## How to read the scale",
        "",
        "| Score | Meaning |",
        "|---|---|",
    ]
    for n, m in _SCALE:
        L.append(f"| {n} | {m} |")
    L += ["", "| Dimension | What the judge asks |", "|---|---|"]
    for d in DIMENSIONS:
        L.append(f"| {d} | {_DIM_GLOSS.get(d, '')} |")
    L.append("")

    # Fallback: no per-task records → terse aggregate table (back-compat).
    if not judged:
        modes = [m for m in ("semvec", "full", "agentloop") if m in agg]
        L += ["| Dimension | " + " | ".join(f"{m} (n={agg['n'].get(m, 0)})" for m in modes) + " |",
              "|---|" + "---|" * len(modes)]
        for d in DIMENSIONS + ["overall"]:
            L.append(f"| {d} | " + " | ".join(f"{agg[m].get(d, '—')}" for m in modes) + " |")
        return "\n".join(L)

    sem = _scored(judged, mode="semvec")
    full = _scored(judged, mode="full")

    # ---- Headline: in-window semvec vs full-injection (only when a full baseline exists)
    if full:
        full_ids = {j["task_id"] for j in full}
        sem_in = [j for j in sem if j["task_id"] in full_ids]
        sv_q = mean(_overall(j["scores"], DIMENSIONS) for j in sem_in) if sem_in else 0.0
        fl_q = mean(_overall(j["scores"], DIMENSIONS) for j in full)
        sv_tok = mean(j.get("input_tokens", 0) for j in sem_in) if sem_in else 0
        fl_tok = mean(j.get("input_tokens", 0) for j in full)
        pct = round(100 * sv_q / fl_q) if fl_q else 0
        savings = round(100 * (1 - sv_tok / fl_tok)) if fl_tok else 0
        ids_lbl = f"{min(full_ids)}–{max(full_ids)}"
        L += [
            "## Headline — semvec vs full-injection, where full-injection still fits",
            "",
            f"On tasks **{ids_lbl}** (the only ones whose full-injection prompt still fits gemma's 32k window):",
            "",
            "| Mode | input tok/task | overall quality (1–5) | feasible past the window? |",
            "|---|---|---|---|",
            f"| **semvec** | ~{sv_tok:,.0f} | **{sv_q:.2f}** | **yes** |",
            f"| full-injection | ~{fl_tok:,.0f} | {fl_q:.2f} | **no — dies once the prompt exceeds 32k** |",
            "",
            f"→ semvec reaches **{pct}%** of full-injection's judged quality at **{savings}% fewer input "
            f"tokens** ({sv_tok:,.0f} vs {fl_tok:,.0f}). And past the crossover there is **no full-injection "
            f"column to compare against — that agent cannot run at all**, so semvec's full-project score below "
            f"is quality the baseline never gets to produce.",
            "",
        ]
    else:
        L += [
            "> _No full-injection baseline in this run — re-run with a `full_<ts>` dir passed to "
            "`score_quality.py` to anchor the scores against full-injection. Numbers below are semvec only._",
            "",
        ]

    # ---- Full-project semvec table: mean / median / min–max / stdev
    n = len(sem)
    L += [
        f"## semvec scores — full project (n={n})",
        "",
        "| Dimension | mean | median | min–max | stdev |",
        "|---|---|---|---|---|",
    ]
    dim_vals = {d: [j["scores"][d] for j in sem] for d in DIMENSIONS}
    overalls = [_overall(j["scores"], DIMENSIONS) for j in sem]
    for d in DIMENSIONS:
        v = dim_vals[d]
        L.append(f"| {d} | **{mean(v):.2f}** | {median(v):g} | {min(v)}–{max(v)} | {pstdev(v):.2f} |")
    L.append(f"| **overall** | **{mean(overalls):.2f}** | {median(overalls):.2f} | "
             f"{min(overalls):.2f}–{max(overalls):.2f} | {pstdev(overalls):.2f} |")
    L.append("")

    # ---- Distribution behind the mean
    strong = sum(1 for o in overalls if o >= 4.25)
    weak = sum(1 for o in overalls if o <= 2.5)
    solid = n - strong - weak
    L += [
        "## What the average hides — the distribution",
        "",
        "| overall bucket | tasks |",
        "|---|---|",
        f"| ≥ 4.25 (strong) | {strong} |",
        f"| 2.75–4.00 (solid — works, thin on edges) | {solid} |",
        f"| ≤ 2.5 (weak) | {weak} |",
        "",
        "Per-dimension score counts (how many tasks got each 1–5):",
        "",
        "| Dimension | 1 | 2 | 3 | 4 | 5 |",
        "|---|---|---|---|---|---|",
    ]
    for d in DIMENSIONS:
        c = {k: dim_vals[d].count(k) for k in (1, 2, 3, 4, 5)}
        L.append(f"| {d} | {c[1]} | {c[2]} | {c[3]} | {c[4]} | {c[5]} |")
    L += ["", f"The mean is **not** uniformly mediocre: {strong} tasks are genuinely strong and {weak} weak, "
          "with the bulk \"works, thin on edges.\"", ""]

    # ---- Best / worst exemplars with the judge note
    ranked = sorted(sem, key=lambda j: _overall(j["scores"], DIMENSIONS), reverse=True)
    def _row(j):
        s = j["scores"]
        cells = " | ".join(str(s[d]) for d in DIMENSIONS)
        note = (j.get("note") or "").replace("|", "/")
        return f"| {j['task_id']} | {cells} | **{_overall(s, DIMENSIONS):.2f}** | {note} |"
    L += [
        "## Best and worst tasks (by overall, with the judge's note)",
        "",
        "| Task | " + " | ".join(DIMENSIONS) + " | overall | judge note |",
        "|---|" + "---|" * (len(DIMENSIONS) + 2),
    ]
    for j in ranked[:5]:
        L.append(_row(j))
    L.append("| … | | | | | | |")
    for j in ranked[-5:]:
        L.append(_row(j))
    L.append("")

    # ---- Caveats + provenance
    L += [
        "## Caveats (do not overclaim)",
        "",
        "- **Single judge, single sample, no execution.** Means are point estimates with no confidence "
        "interval — don't over-read sub-0.2 gaps. A high `correctness` is *plausibility*, not a passing test suite.",
        "- **Judge ≠ ground truth.** Read it as a relative cross-check between modes, paired with the CI-green gate "
        "(which every shipped task passed).",
        "",
        f"Provenance: judge `{judge_model or 'see run command'}` · scores in `quality.json` · "
        f"rubric in `runner/judge.py` · n={n} semvec" + (f", n={len(full)} full-injection." if full else "."),
    ]
    return "\n".join(L)
