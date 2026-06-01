# Code quality — does bounded retrieval cost us quality? (LLM-as-judge, blind, 1–5)

The feasibility report ([agentloop.md](./agentloop.md)) shows semvec keeps the agent building past the point where full-injection dies at the 32k context window. That only matters if the code semvec produces is *good* — this report answers that. A stronger model (the *judge*) scored each generated output 1–5 on four dimensions, **blind to which retrieval mode produced it**. It rates *apparent* quality of an unexecuted fragment; runtime correctness is covered separately by the loop's CI-green gate.

## How to read the scale

| Score | Meaning |
|---|---|
| 5 | Excellent — ships as-is |
| 4 | Good — minor nits |
| 3 | Acceptable — works but rough |
| 2 | Weak — partial / stub / convention gaps |
| 1 | Poor — wrong or unusable |

| Dimension | What the judge asks |
|---|---|
| correctness | Does it plausibly do what the task asks, with sound logic and APIs? |
| structure | Readability — componentization, naming, maintainability. |
| rule_adherence | Does it *substantively* follow Next.js/React conventions (server/client split, data fetching, a11y, typing) — not just name-drop them? |
| completeness | Does it cover the task (states, edge cases) vs being a stub? |

## Headline — semvec vs full-injection, where full-injection still fits

On tasks **T01–T10** (the only ones whose full-injection prompt still fits gemma's 32k window):

| Mode | input tok/task | overall quality (1–5) | feasible past the window? |
|---|---|---|---|
| **semvec** | ~4,199 | **3.35** | **yes** |
| full-injection | ~12,023 | 3.60 | **no — dies once the prompt exceeds 32k** |

→ semvec reaches **93%** of full-injection's judged quality at **65% fewer input tokens** (4,199 vs 12,023). And past the crossover there is **no full-injection column to compare against — that agent cannot run at all**, so semvec's full-project score below is quality the baseline never gets to produce.

## semvec scores — full project (n=50)

| Dimension | mean | median | min–max | stdev |
|---|---|---|---|---|
| correctness | **3.90** | 4 | 3–5 | 0.64 |
| structure | **3.42** | 3 | 3–5 | 0.57 |
| rule_adherence | **2.96** | 3 | 2–5 | 0.72 |
| completeness | **2.92** | 3 | 2–5 | 0.80 |
| **overall** | **3.30** | 3.25 | 2.50–5.00 | 0.61 |

## What the average hides — the distribution

| overall bucket | tasks |
|---|---|
| ≥ 4.25 (strong) | 8 |
| 2.5–4.25 (solid: works, thin on edges) | 33 |
| ≤ 2.5 (weak) | 9 |

Per-dimension score counts (how many tasks got each 1–5):

| Dimension | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| correctness | 0 | 0 | 13 | 29 | 8 |
| structure | 0 | 0 | 31 | 17 | 2 |
| rule_adherence | 0 | 12 | 30 | 6 | 2 |
| completeness | 0 | 16 | 24 | 8 | 2 |

The mean is **not** uniformly mediocre: 8 tasks are genuinely strong and 9 weak, with the bulk "works, thin on edges."

## Best and worst tasks (by overall, with the judge's note)

| Task | correctness | structure | rule_adherence | completeness | overall | judge note |
|---|---|---|---|---|---|---|
| T50 | 5 | 5 | 5 | 5 | **5.00** | Fully addresses WCAG AA with concrete, actionable steps. |
| T02 | 5 | 5 | 5 | 5 | **5.00** | Fully compliant with Clerk and Next.js standards. |
| T06 | 5 | 4 | 4 | 4 | **4.25** | Good structure, but missing server-side logging and error handling |
| T14 | 5 | 4 | 4 | 4 | **4.25** | Missing server action call in client-side form submission. |
| T12 | 5 | 4 | 4 | 4 | **4.25** | Good structure, but client/server split needs refinement. |
| … | | | | | | |
| T33 | 3 | 3 | 2 | 2 | **2.50** | Missing streaming, no real server action, incomplete JSON export |
| T16 | 3 | 3 | 2 | 2 | **2.50** | Incomplete implementation, lacks server/client split and URL state handling. |
| T30 | 3 | 3 | 2 | 2 | **2.50** | Missing URL sync, state management, and UI components |
| T36 | 3 | 3 | 2 | 2 | **2.50** | Incomplete UI, no state management or serialization |
| T35 | 3 | 3 | 2 | 2 | **2.50** | Missing virtualization logic, ARIA roles, and data fetching. |

## Caveats (do not overclaim)

- **Single judge, single sample, no execution.** Means are point estimates with no confidence interval — don't over-read sub-0.2 gaps. A high `correctness` is *plausibility*, not a passing test suite.
- **Judge ≠ ground truth.** Read it as a relative cross-check between modes, paired with the CI-green gate (which every shipped task passed).

Provenance: judge model in the run command · scores in `quality.json` · rubric in `runner/judge.py` · n=50 semvec, n=10 full-injection.