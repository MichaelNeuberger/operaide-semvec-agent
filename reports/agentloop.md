# Realistic Agent-Loop — semvec accumulation vs full-injection feasibility

One accumulating session, gated re-ingest (CI-green = no hard violations). Context window assumed **32,768** tokens; full spec ≈ **11,733** tokens.

| Step | Task | gate | semvec input tok | full-injection tok (spec+accepted code) | full still fits? | new code entities |
|---|---|---|---|---|---|---|
| 1 | T01 Root app shell and tenant layout | ✓ accepted | 4,284 | 13,733 | yes | 12 |
| 2 | T02 Authentication sign-in and sign-up pages | ✓ accepted | 4,236 | 15,282 | yes | 6 |
| 3 | T03 Protected route middleware and RBAC helper | ✓ accepted | 4,193 | 17,282 | yes | 1 |
| 4 | T04 Design-system primitives | ✓ accepted | 4,285 | 19,282 | yes | 8 |
| 5 | T05 Drizzle data schema and tenant scoping | ✓ accepted | 4,265 | 21,282 | yes | 0 |
| 6 | T06 Global error and not-found boundaries | ✓ accepted | 4,188 | 23,035 | yes | 5 |
| 7 | T07 Toast provider with optimistic feedback | ✓ accepted | 4,261 | 25,035 | yes | 6 |
| 8 | T08 Typed API client and server-action wrapper | ✓ accepted | 3,984 | 27,035 | yes | 1 |
| 9 | T09 Dashboard KPI overview page | ✓ accepted | 4,160 | 29,035 | yes | 3 |
| 10 | T10 Projects list with filters | ✓ accepted | 4,138 | 31,035 | yes | 6 |
| 11 | T11 New project wizard | ✓ accepted | 4,066 | 33,035 | **NO — exceeds window** | 3 |
| 12 | T12 Project detail page | ✓ accepted | 4,170 | 35,035 | **NO — exceeds window** | 4 |
| 13 | T13 Project edit form | ✓ accepted | 3,980 | 37,035 | **NO — exceeds window** | 3 |
| 14 | T14 Project delete with confirmation | ✓ accepted | 4,065 | 38,728 | **NO — exceeds window** | 3 |
| 15 | T15 Project members panel | ✓ accepted | 4,030 | 40,728 | **NO — exceeds window** | 4 |
| 16 | T16 Tasks list within a project | ✓ accepted | 3,992 | 42,728 | **NO — exceeds window** | 5 |
| 17 | T17 Task create and edit form | ✓ accepted | 4,240 | 44,728 | **NO — exceeds window** | 4 |
| 18 | T18 Kanban task board | ✓ accepted | 4,237 | 46,728 | **NO — exceeds window** | 7 |
| 19 | T19 Task comments thread | ✓ accepted | 4,248 | 48,728 | **NO — exceeds window** | 4 |
| 20 | T20 Mentions in comments | ✓ accepted | 4,086 | 50,728 | **NO — exceeds window** | 5 |
| 21 | T21 Activity feed | ✓ accepted | 3,998 | 52,728 | **NO — exceeds window** | 3 |
| 22 | T22 Real-time presence indicators | ✓ accepted | 4,021 | 54,728 | **NO — exceeds window** | 3 |
| 23 | T23 Team members list and roles | ✓ accepted | 4,005 | 56,728 | **NO — exceeds window** | 5 |
| 24 | T24 Invite team member flow | ✓ accepted | 4,068 | 58,728 | **NO — exceeds window** | 2 |
| 25 | T25 Role and permission matrix editor | ✓ accepted | 3,973 | 60,728 | **NO — exceeds window** | 6 |
| 26 | T26 Notification preferences | ✓ accepted | 3,946 | 62,728 | **NO — exceeds window** | 8 |
| 27 | T27 In-app notification center | ✓ accepted | 3,949 | 64,728 | **NO — exceeds window** | 7 |
| 28 | T28 Email digest settings | ✓ accepted | 4,074 | 66,728 | **NO — exceeds window** | 3 |
| 29 | T29 Global command palette | ✓ accepted | 4,007 | 68,728 | **NO — exceeds window** | 8 |
| 30 | T30 Saved filters and views | ✓ accepted | 3,938 | 70,728 | **NO — exceeds window** | 3 |
| 31 | T31 Bulk actions on lists | ✓ accepted | 4,235 | 72,728 | **NO — exceeds window** | 3 |
| 32 | T32 CSV import wizard | ✓ accepted | 4,091 | 74,728 | **NO — exceeds window** | 1 |
| 33 | T33 Data export | ✓ accepted | 4,189 | 76,728 | **NO — exceeds window** | 2 |
| 34 | T34 Audit log viewer | ✓ accepted | 3,896 | 78,728 | **NO — exceeds window** | 6 |
| 35 | T35 Virtualized data table | ✓ accepted | 4,177 | 80,728 | **NO — exceeds window** | 4 |
| 36 | T36 Advanced filter builder | ✓ accepted | 3,940 | 82,728 | **NO — exceeds window** | 9 |
| 37 | T37 Analytics dashboard with charts | ✓ accepted | 4,016 | 84,728 | **NO — exceeds window** | 8 |
| 38 | T38 Chart component library | ✓ accepted | 3,972 | 86,728 | **NO — exceeds window** | 2 |
| 39 | T39 Custom report builder | ✓ accepted | 3,981 | 88,728 | **NO — exceeds window** | 5 |
| 40 | T40 Usage metrics page | ✓ accepted | 4,149 | 90,728 | **NO — exceeds window** | 5 |
| 41 | T41 Scheduled report delivery | ✓ accepted | 4,121 | 92,728 | **NO — exceeds window** | 3 |
| 42 | T42 Export report to PDF | ✓ accepted | 3,946 | 94,728 | **NO — exceeds window** | 4 |
| 43 | T43 Settings page with tabs | ✓ accepted | 4,295 | 96,728 | **NO — exceeds window** | 4 |
| 44 | T44 User profile editor | ✓ accepted | 4,116 | 98,728 | **NO — exceeds window** | 4 |
| 45 | T45 Billing and subscription page | ✓ accepted | 4,364 | 100,728 | **NO — exceeds window** | 2 |
| 46 | T46 Usage-based billing meter | ✓ accepted | 3,930 | 102,728 | **NO — exceeds window** | 5 |
| 47 | T47 API key management | ✓ accepted | 4,084 | 104,728 | **NO — exceeds window** | 5 |
| 48 | T48 Webhook configuration | ✓ accepted | 4,009 | 106,728 | **NO — exceeds window** | 6 |
| 49 | T49 Onboarding checklist flow | ✓ accepted | 3,930 | 108,728 | **NO — exceeds window** | 5 |
| 50 | T50 Accessibility audit CI plan | ✓ accepted | 4,117 | 110,689 | **NO — exceeds window** | 0 |

## Takeaway

- Accepted (CI-green) tasks: 50/50
- semvec per-task input stays roughly flat (peak 4,364 tok) — retrieval is bounded regardless of how much project code accumulates.
- **Full-injection becomes infeasible at T11**: spec + accumulated accepted code exceeds the 32,768-token window. From that point a full-injection agent cannot run at all, while the semvec agent continues.