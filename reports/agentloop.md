# Agent-loop feasibility — semvec keeps building where full-injection can't

A small local model built **50/50** features of a SaaS app CI-green by retrieving only the relevant rules + earlier code symbols each task (semvec), holding its prompt **flat at ~4,093 tokens**. A full-injection agent re-feeding the whole standard + all prior code every turn **crosses the 32,768-token window at T11 and cannot run thereafter.**

## The two numbers that matter

| | semvec (measured) | full-injection (projected) |
|---|---|---|
| Tasks completed CI-green | **50 / 50** | **10** (stops at T11) |
| Self-repairs needed | 3 (T11, T22, T29), all succeeded | — |
| Input tokens / task | flat **3,896–4,364** (mean 4,093) | **13,733 → 110,689**, grows every turn |
| Crosses 32,768-tok window | never | **at T11** |
| Prompt vs window at T50 | ~4,093 of 32,768 (~12%) | 110,689 = **3.4× over window** |

## The crossover (the whole point)

```
full-injection prompt tokens (spec + all accepted code)
  T01   13,733  ┤ fits
  T10   31,035  ┤ fits   ← last task that fits
  T11   33,035  ┤ ✗ OVER 32,768 — full-injection stops here
  T50  110,689  ┤ ✗ 3.4× over window

semvec prompt tokens (retrieved rules + code symbols)
  T01–T50: flat band 3,896 – 4,364 ─────────  always fits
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
| 1 | T01 Root app shell and tenant layout | ✓ | 4,284 | 13,733 | yes | 12 |
| 2 | T02 Authentication sign-in and sign-up pages | ✓ | 4,236 | 15,282 | yes | 6 |
| 3 | T03 Protected route middleware and RBAC helper | ✓ | 4,193 | 17,282 | yes | 1 |
| 4 | T04 Design-system primitives | ✓ | 4,285 | 19,282 | yes | 8 |
| 5 | T05 Drizzle data schema and tenant scoping | ✓ | 4,265 | 21,282 | yes | 0 |
| 6 | T06 Global error and not-found boundaries | ✓ | 4,188 | 23,035 | yes | 5 |
| 7 | T07 Toast provider with optimistic feedback | ✓ | 4,261 | 25,035 | yes | 6 |
| 8 | T08 Typed API client and server-action wrapper | ✓ | 3,984 | 27,035 | yes | 1 |
| 9 | T09 Dashboard KPI overview page | ✓ | 4,160 | 29,035 | yes | 3 |
| 10 | T10 Projects list with filters | ✓ | 4,138 | 31,035 | yes | 6 |
| 11 | T11 New project wizard | ✓ (repaired) | 4,066 | 33,035 | **NO** | 3 |
| 12 | T12 Project detail page | ✓ | 4,170 | 35,035 | **NO** | 4 |
| 13 | T13 Project edit form | ✓ | 3,980 | 37,035 | **NO** | 3 |
| 14 | T14 Project delete with confirmation | ✓ | 4,065 | 38,728 | **NO** | 3 |
| 15 | T15 Project members panel | ✓ | 4,030 | 40,728 | **NO** | 4 |
| 16 | T16 Tasks list within a project | ✓ | 3,992 | 42,728 | **NO** | 5 |
| 17 | T17 Task create and edit form | ✓ | 4,240 | 44,728 | **NO** | 4 |
| 18 | T18 Kanban task board | ✓ | 4,237 | 46,728 | **NO** | 7 |
| 19 | T19 Task comments thread | ✓ | 4,248 | 48,728 | **NO** | 4 |
| 20 | T20 Mentions in comments | ✓ | 4,086 | 50,728 | **NO** | 5 |
| 21 | T21 Activity feed | ✓ | 3,998 | 52,728 | **NO** | 3 |
| 22 | T22 Real-time presence indicators | ✓ (repaired) | 4,021 | 54,728 | **NO** | 3 |
| 23 | T23 Team members list and roles | ✓ | 4,005 | 56,728 | **NO** | 5 |
| 24 | T24 Invite team member flow | ✓ | 4,068 | 58,728 | **NO** | 2 |
| 25 | T25 Role and permission matrix editor | ✓ | 3,973 | 60,728 | **NO** | 6 |
| 26 | T26 Notification preferences | ✓ | 3,946 | 62,728 | **NO** | 8 |
| 27 | T27 In-app notification center | ✓ | 3,949 | 64,728 | **NO** | 7 |
| 28 | T28 Email digest settings | ✓ | 4,074 | 66,728 | **NO** | 3 |
| 29 | T29 Global command palette | ✓ (repaired) | 4,007 | 68,728 | **NO** | 8 |
| 30 | T30 Saved filters and views | ✓ | 3,938 | 70,728 | **NO** | 3 |
| 31 | T31 Bulk actions on lists | ✓ | 4,235 | 72,728 | **NO** | 3 |
| 32 | T32 CSV import wizard | ✓ | 4,091 | 74,728 | **NO** | 1 |
| 33 | T33 Data export | ✓ | 4,189 | 76,728 | **NO** | 2 |
| 34 | T34 Audit log viewer | ✓ | 3,896 | 78,728 | **NO** | 6 |
| 35 | T35 Virtualized data table | ✓ | 4,177 | 80,728 | **NO** | 4 |
| 36 | T36 Advanced filter builder | ✓ | 3,940 | 82,728 | **NO** | 9 |
| 37 | T37 Analytics dashboard with charts | ✓ | 4,016 | 84,728 | **NO** | 8 |
| 38 | T38 Chart component library | ✓ | 3,972 | 86,728 | **NO** | 2 |
| 39 | T39 Custom report builder | ✓ | 3,981 | 88,728 | **NO** | 5 |
| 40 | T40 Usage metrics page | ✓ | 4,149 | 90,728 | **NO** | 5 |
| 41 | T41 Scheduled report delivery | ✓ | 4,121 | 92,728 | **NO** | 3 |
| 42 | T42 Export report to PDF | ✓ | 3,946 | 94,728 | **NO** | 4 |
| 43 | T43 Settings page with tabs | ✓ | 4,295 | 96,728 | **NO** | 4 |
| 44 | T44 User profile editor | ✓ | 4,116 | 98,728 | **NO** | 4 |
| 45 | T45 Billing and subscription page | ✓ | 4,364 | 100,728 | **NO** | 2 |
| 46 | T46 Usage-based billing meter | ✓ | 3,930 | 102,728 | **NO** | 5 |
| 47 | T47 API key management | ✓ | 4,084 | 104,728 | **NO** | 5 |
| 48 | T48 Webhook configuration | ✓ | 4,009 | 106,728 | **NO** | 6 |
| 49 | T49 Onboarding checklist flow | ✓ | 3,930 | 108,728 | **NO** | 5 |
| 50 | T50 Accessibility audit CI plan | ✓ | 4,117 | 110,689 | **NO** | 0 |

</details>

## Takeaways

1. **Feasibility, not just efficiency:** past T10, full-injection is *impossible* on this model — semvec is the only mode that finishes the project.
2. **Bounded by design:** semvec input stays flat (peak 4,364 tok) regardless of accumulated code.
3. **Quality held:** all 50/50 CI-green; see quality.md for the blind-judge breakdown.

Provenance: window 32,768 · spec ≈ 11,733 tok · code `runner/agentloop.py`.