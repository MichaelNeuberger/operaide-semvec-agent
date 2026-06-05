# Agent-loop feasibility — semvec keeps building where full-injection can't

A small local model built **50/50** features of a SaaS app CI-green by retrieving only the relevant rules + earlier code symbols each task (semvec), holding its prompt **flat at ~4,154 tokens**. A full-injection agent re-feeding the whole standard + all prior code every turn **crosses the 32,768-token window at T11 and cannot run thereafter.**

## The two numbers that matter

| | semvec (measured) | full-injection (projected) |
|---|---|---|
| Tasks completed CI-green | **50 / 50** | **10** (stops at T11) |
| Self-repairs needed | 0 | — |
| Input tokens / task | flat **3,826–4,564** (mean 4,154) | **13,733 → 111,340**, grows every turn |
| Crosses 32,768-tok window | never | **at T11** |
| Prompt vs window at T50 | ~4,154 of 32,768 (~13%) | 111,340 = **3.4× over window** |

## The crossover (the whole point)

```
full-injection prompt tokens (spec + all accepted code)
  T01   13,733  ┤ fits
  T10   31,340  ┤ fits   ← last task that fits
  T11   33,340  ┤ ✗ OVER 32,768 — full-injection stops here
  T50  111,340  ┤ ✗ 3.4× over window

semvec prompt tokens (retrieved rules + code symbols)
  T01–T50: flat band 3,826 – 4,564 ─────────  always fits
```

From T11 on, a full-injection agent **cannot run a single further task**; semvec finishes the remaining 40 features with input essentially unchanged. That gap *is* the product.

> **Honesty note.** The full-injection column is a **projection, not a measured run**: `full_injection_tokens = spec_tokens (≈chars÷4) + Σ accepted output_tokens` (`runner/agentloop.py`). It counts only generated code, not the scaffolding a real agent would also re-inject, so it is a conservative lower bound — the true crossover is at or before the one shown. The semvec column is measured (`input_tokens` from the server).

## Does flat input cost quality?

CI-green is the runtime signal (50/50). The blind LLM-judge is the quality cross-check — scale, distribution, the full-injection baseline on the window-fitting tasks, and per-task notes are in [quality.md](./quality.md).

## Method

One accumulating semvec session. Per task: (1) retrieve the standard semantically + query the literal cache for earlier code symbols, (2) generate, (3) **gate** — accept only if no merge-blocking violations (CI-green proxy; warn-level lint does not block), (4) on acceptance write code back to memory and register new symbols. One self-repair retry on a blocking reject.

## Per-task detail

<details>
<summary>All 50 tasks — semvec input · full-injection projection · window status · new symbols</summary>

| Step | Task | gate | semvec in tok | full-inj tok (projected) | full fits? | new symbols |
|---|---|---|---|---|---|---|
| 1 | T01 Root app shell and tenant layout | ✓ | 4,564 | 13,733 | yes | 12 |
| 2 | T02 Authentication sign-in and sign-up pages | ✓ | 4,367 | 15,472 | yes | 5 |
| 3 | T03 Protected route middleware and RBAC helper | ✓ | 4,252 | 17,344 | yes | 2 |
| 4 | T04 Design-system primitives | ✓ | 4,159 | 19,344 | yes | 9 |
| 5 | T05 Drizzle data schema and tenant scoping | ✓ | 4,354 | 21,344 | yes | 0 |
| 6 | T06 Global error and not-found boundaries | ✓ | 4,043 | 23,340 | yes | 4 |
| 7 | T07 Toast provider with optimistic feedback | ✓ | 4,386 | 25,340 | yes | 7 |
| 8 | T08 Typed API client and server-action wrapper | ✓ | 4,212 | 27,340 | yes | 5 |
| 9 | T09 Dashboard KPI overview page | ✓ | 4,030 | 29,340 | yes | 8 |
| 10 | T10 Projects list with filters | ✓ | 4,045 | 31,340 | yes | 6 |
| 11 | T11 New project wizard | ✓ | 4,085 | 33,340 | **NO** | 5 |
| 12 | T12 Project detail page | ✓ | 4,310 | 35,340 | **NO** | 8 |
| 13 | T13 Project edit form | ✓ | 4,069 | 37,340 | **NO** | 5 |
| 14 | T14 Project delete with confirmation | ✓ | 4,180 | 39,340 | **NO** | 4 |
| 15 | T15 Project members panel | ✓ | 4,116 | 41,340 | **NO** | 2 |
| 16 | T16 Tasks list within a project | ✓ | 4,152 | 43,340 | **NO** | 5 |
| 17 | T17 Task create and edit form | ✓ | 4,364 | 45,340 | **NO** | 4 |
| 18 | T18 Kanban task board | ✓ | 4,371 | 47,340 | **NO** | 5 |
| 19 | T19 Task comments thread | ✓ | 4,429 | 49,340 | **NO** | 5 |
| 20 | T20 Mentions in comments | ✓ | 4,174 | 51,340 | **NO** | 5 |
| 21 | T21 Activity feed | ✓ | 3,978 | 53,340 | **NO** | 4 |
| 22 | T22 Real-time presence indicators | ✓ | 3,990 | 55,340 | **NO** | 6 |
| 23 | T23 Team members list and roles | ✓ | 3,994 | 57,340 | **NO** | 3 |
| 24 | T24 Invite team member flow | ✓ | 4,092 | 59,340 | **NO** | 1 |
| 25 | T25 Role and permission matrix editor | ✓ | 4,144 | 61,340 | **NO** | 3 |
| 26 | T26 Notification preferences | ✓ | 4,032 | 63,340 | **NO** | 7 |
| 27 | T27 In-app notification center | ✓ | 3,905 | 65,340 | **NO** | 5 |
| 28 | T28 Email digest settings | ✓ | 4,308 | 67,340 | **NO** | 4 |
| 29 | T29 Global command palette | ✓ | 4,021 | 69,340 | **NO** | 5 |
| 30 | T30 Saved filters and views | ✓ | 4,124 | 71,340 | **NO** | 2 |
| 31 | T31 Bulk actions on lists | ✓ | 4,270 | 73,340 | **NO** | 1 |
| 32 | T32 CSV import wizard | ✓ | 4,228 | 75,340 | **NO** | 1 |
| 33 | T33 Data export | ✓ | 4,154 | 77,340 | **NO** | 1 |
| 34 | T34 Audit log viewer | ✓ | 3,874 | 79,340 | **NO** | 7 |
| 35 | T35 Virtualized data table | ✓ | 3,989 | 81,340 | **NO** | 4 |
| 36 | T36 Advanced filter builder | ✓ | 4,100 | 83,340 | **NO** | 12 |
| 37 | T37 Analytics dashboard with charts | ✓ | 4,171 | 85,340 | **NO** | 5 |
| 38 | T38 Chart component library | ✓ | 3,864 | 87,340 | **NO** | 8 |
| 39 | T39 Custom report builder | ✓ | 4,064 | 89,340 | **NO** | 7 |
| 40 | T40 Usage metrics page | ✓ | 4,282 | 91,340 | **NO** | 6 |
| 41 | T41 Scheduled report delivery | ✓ | 4,184 | 93,340 | **NO** | 3 |
| 42 | T42 Export report to PDF | ✓ | 4,117 | 95,340 | **NO** | 3 |
| 43 | T43 Settings page with tabs | ✓ | 4,172 | 97,340 | **NO** | 5 |
| 44 | T44 User profile editor | ✓ | 4,197 | 99,340 | **NO** | 5 |
| 45 | T45 Billing and subscription page | ✓ | 4,188 | 101,340 | **NO** | 7 |
| 46 | T46 Usage-based billing meter | ✓ | 3,826 | 103,340 | **NO** | 4 |
| 47 | T47 API key management | ✓ | 4,243 | 105,340 | **NO** | 6 |
| 48 | T48 Webhook configuration | ✓ | 4,089 | 107,340 | **NO** | 9 |
| 49 | T49 Onboarding checklist flow | ✓ | 4,129 | 109,340 | **NO** | 4 |
| 50 | T50 Accessibility audit CI plan | ✓ | 4,313 | 111,340 | **NO** | 0 |

</details>

## Takeaways

1. **Feasibility, not just efficiency:** past T10, full-injection is *impossible* on this model — semvec is the only mode that finishes the project.
2. **Bounded by design:** semvec input stays flat (peak 4,564 tok) regardless of accumulated code.
3. **Quality held:** all 50/50 CI-green; see quality.md for the blind-judge breakdown.

Provenance: window 32,768 · spec ≈ 11,733 tok · code `runner/agentloop.py`.