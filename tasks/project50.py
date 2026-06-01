"""A 50-task coherent project: building one multi-tenant B2B SaaS platform
("Operaide") end to end, in a realistic build order so later tasks reuse the
components, models and helpers created by earlier ones (literal-cache reuse).

Each task is a dict: id, label, prompt, expected_categories (which standard
domains the retrieval should surface), expected_rules (concrete substrings used
for compliance scoring). Ordered foundations → core entities → collaboration →
search/data → insights → account/billing → ops, so the agent loop accumulates a
real codebase and the literal cache keeps paying off.
"""
from __future__ import annotations

TASKS: list[dict] = [
    # ---------------------------------------------------------------- foundations
    {
        "id": "T01", "label": "Root app shell and tenant layout",
        "prompt": ("Build the root /app/layout.tsx and a tenant-aware /app/(dashboard)/layout.tsx: "
                   "sidebar nav, top bar with tenant switcher, theme provider, and a shared PageHeader "
                   "component. Server components by default; resolve the current tenant from the session."),
        "expected_categories": ["ARCH", "PAGE", "COMP", "AUTH", "STYLE"],
        "expected_rules": ["App Router", "PageHeader", "tenant", "server component"],
    },
    {
        "id": "T02", "label": "Authentication sign-in and sign-up pages",
        "prompt": ("Build /app/(auth)/sign-in and /sign-up using Clerk. Redirect authenticated users to "
                   "the dashboard, show validation errors, and keep the pages accessible (labels, focus order)."),
        "expected_categories": ["AUTH", "PAGE", "COMP", "ERR", "A11Y"],
        "expected_rules": ["Clerk", "redirect", "aria-label", "FormField"],
    },
    {
        "id": "T03", "label": "Protected route middleware and RBAC helper",
        "prompt": ("Add middleware.ts that protects /app/(dashboard) routes, plus a requireRole(role) RBAC "
                   "helper used by server actions. Unauthorized access returns 403, unauthenticated redirects to sign-in."),
        "expected_categories": ["AUTH", "ARCH", "ERR", "API"],
        "expected_rules": ["middleware", "RBAC", "requireRole", "Clerk"],
    },
    {
        "id": "T04", "label": "Design-system primitives",
        "prompt": ("Build reusable primitives in components/ui: Button, Input, Card, Badge, and Skeleton, "
                   "styled with semantic design tokens (no raw hex). Export a consistent variant API for reuse everywhere."),
        "expected_categories": ["COMP", "STYLE", "NAME", "A11Y"],
        "expected_rules": ["design tokens", "Button", "Card", "Skeleton"],
    },
    {
        "id": "T05", "label": "Drizzle data schema and tenant scoping",
        "prompt": ("Define the Drizzle schema for tenants, users, memberships, projects and tasks, all "
                   "tenant-scoped with foreign keys. Add a tenant-scoped query helper so no query leaks across tenants."),
        "expected_categories": ["DB", "DATA", "ARCH", "AUTH"],
        "expected_rules": ["Drizzle", "tenant", "foreign key", "schema"],
    },
    {
        "id": "T06", "label": "Global error and not-found boundaries",
        "prompt": ("Add app-wide error.tsx and not-found.tsx with a friendly empty/error state, a retry action, "
                   "and structured error logging. Never expose stack traces to users."),
        "expected_categories": ["ERR", "PAGE", "LOG", "COMP"],
        "expected_rules": ["error.tsx", "not-found", "pino", "empty state"],
    },
    {
        "id": "T07", "label": "Toast provider with optimistic feedback",
        "prompt": ("Build a Toast provider and useToast hook for success/error feedback, wired so mutations "
                   "can show optimistic toasts and roll back on failure. Toasts are accessible (role=status)."),
        "expected_categories": ["COMP", "STATE", "A11Y", "ERR"],
        "expected_rules": ["useToast", "optimistic", "role=status", "rollback"],
    },
    {
        "id": "T08", "label": "Typed API client and server-action wrapper",
        "prompt": ("Create a typed fetch client and an actionClient wrapper for server actions that validates "
                   "input with Zod, enforces RBAC via requireRole, and returns typed results or field errors."),
        "expected_categories": ["API", "ARCH", "DATA", "AUTH", "ERR"],
        "expected_rules": ["Zod", "server action", "requireRole", "typed"],
    },
    # ---------------------------------------------------------- dashboard & projects
    {
        "id": "T09", "label": "Dashboard KPI overview page",
        "prompt": ("Build /app/(dashboard)/page.tsx with KPI Cards (active projects, open tasks, members) and a "
                   "recent-activity feed for the current tenant. Reuse the Card and PageHeader components. "
                   "Server-render initial data, client refresh via TanStack Query, with Skeleton loading states."),
        "expected_categories": ["PAGE", "DATA", "STATE", "COMP", "PERF"],
        "expected_rules": ["PageHeader", "Card", "TanStack Query", "Skeleton"],
    },
    {
        "id": "T10", "label": "Projects list with filters",
        "prompt": ("Build /app/(dashboard)/projects: a paginated projects table with status/owner filters held "
                   "in URL state, cursor pagination, and a New Project button. Reuse the tenant-scoped query helper."),
        "expected_categories": ["PAGE", "DATA", "STATE", "COMP", "PERF"],
        "expected_rules": ["nuqs", "cursor", "tenant", "queryKey"],
    },
    {
        "id": "T11", "label": "New project wizard",
        "prompt": ("Add a multi-step New Project wizard at /projects/new: step 1 name (required, min 3) + "
                   "description (max 500), step 2 owner picker, step 3 review. Validate per step with react-hook-form "
                   "+ Zod, submit via a server action, redirect to the detail page."),
        "expected_categories": ["PAGE", "STATE", "COMP", "ERR", "DATA"],
        "expected_rules": ["react-hook-form", "Zod", "server action", "FormField"],
    },
    {
        "id": "T12", "label": "Project detail page",
        "prompt": ("Build /projects/[id]: header with project name/status, tabs for Overview / Tasks / Members / "
                   "Settings driven by URL ?tab=, and server-rendered overview. Reuse PageHeader and the Tabs pattern."),
        "expected_categories": ["PAGE", "COMP", "STATE", "DATA"],
        "expected_rules": ["Tabs", "nuqs", "?tab=", "PageHeader"],
    },
    {
        "id": "T13", "label": "Project edit form",
        "prompt": ("Add an edit form on the project Settings tab to update name, description and status. "
                   "Reuse the FormField components and Zod schema from the create wizard; submit via server action "
                   "with optimistic toast feedback."),
        "expected_categories": ["COMP", "STATE", "DATA", "ERR"],
        "expected_rules": ["react-hook-form", "Zod", "optimistic", "server action"],
    },
    {
        "id": "T14", "label": "Project delete with confirmation",
        "prompt": ("Add a destructive Delete Project action guarded by an AlertDialog confirmation, RBAC-restricted "
                   "to admins via requireRole, that cascades task deletion and redirects to the projects list."),
        "expected_categories": ["COMP", "AUTH", "ERR", "A11Y"],
        "expected_rules": ["AlertDialog", "requireRole", "RBAC", "redirect"],
    },
    {
        "id": "T15", "label": "Project members panel",
        "prompt": ("Build the project Members tab: list members with their role, add existing tenant users, and "
                   "remove members (confirm dialog). Reuse the tenant-scoped query and Card components."),
        "expected_categories": ["COMP", "DATA", "AUTH", "A11Y"],
        "expected_rules": ["AlertDialog", "role", "tenant", "aria-label"],
    },
    {
        "id": "T16", "label": "Tasks list within a project",
        "prompt": ("Build the project Tasks tab: a filterable task table (status, assignee, due date) with URL "
                   "state and cursor pagination. Reuse the projects table patterns and tenant-scoped query helper."),
        "expected_categories": ["DATA", "PAGE", "STATE", "COMP", "PERF"],
        "expected_rules": ["nuqs", "cursor", "queryKey", "tenant"],
    },
    {
        "id": "T17", "label": "Task create and edit form",
        "prompt": ("Add a Task form (create + edit) with title, description, assignee picker, due date and priority. "
                   "react-hook-form + Zod validation, server action submit, optimistic insert into the task list."),
        "expected_categories": ["COMP", "STATE", "DATA", "ERR"],
        "expected_rules": ["react-hook-form", "Zod", "optimistic", "FormField"],
    },
    {
        "id": "T18", "label": "Kanban task board",
        "prompt": ("Build a Kanban board for tasks with drag-and-drop between status columns. Use accessible "
                   "drag handles (keyboard-movable, not a clickable div), and persist moves via an optimistic server action."),
        "expected_categories": ["COMP", "STATE", "A11Y", "PERF"],
        "expected_rules": ["aria-label", "optimistic", "keyboard", "onMutate"],
    },
    # ----------------------------------------------------------------- collaboration
    {
        "id": "T19", "label": "Task comments thread",
        "prompt": ("Build a comments thread on the task detail: list comments with author/time, add a comment via "
                   "server action with optimistic append, and edit/delete own comments. Reuse the tenant-scoped query."),
        "expected_categories": ["COMP", "DATA", "STATE", "ERR"],
        "expected_rules": ["optimistic", "server action", "tenant", "TanStack Query"],
    },
    {
        "id": "T20", "label": "Mentions in comments",
        "prompt": ("Add @mention autocomplete in the comment box that suggests tenant members, inserts a mention "
                   "token, and triggers a notification. Keep the combobox accessible (aria-activedescendant)."),
        "expected_categories": ["COMP", "DATA", "A11Y", "STATE"],
        "expected_rules": ["combobox", "aria-activedescendant", "mention", "tenant"],
    },
    {
        "id": "T21", "label": "Activity feed",
        "prompt": ("Build a tenant activity feed aggregating project/task/comment events with cursor pagination "
                   "and relative timestamps. Reuse the recent-activity component from the dashboard."),
        "expected_categories": ["DATA", "COMP", "PAGE", "PERF"],
        "expected_rules": ["cursor", "queryKey", "tenant", "Skeleton"],
    },
    {
        "id": "T22", "label": "Real-time presence indicators",
        "prompt": ("Add presence avatars showing who is currently viewing a project, updated via a subscription. "
                   "Clean up subscriptions on unmount; show a graceful fallback when realtime is unavailable."),
        "expected_categories": ["STATE", "COMP", "PERF", "ERR"],
        "expected_rules": ["useEffect", "cleanup", "fallback", "Avatar"],
    },
    {
        "id": "T23", "label": "Team members list and roles",
        "prompt": ("Build /app/(dashboard)/team: a members list with an inline role dropdown per member. Role "
                   "changes are RBAC-protected server actions; removing a member needs an AlertDialog confirmation."),
        "expected_categories": ["AUTH", "COMP", "DATA", "A11Y", "ERR"],
        "expected_rules": ["RBAC", "AlertDialog", "role", "aria-label"],
    },
    {
        "id": "T24", "label": "Invite team member flow",
        "prompt": ("Build an invite flow: email entry, role picker, send invite via server action, and a pending-"
                   "invites list with resend/revoke. Only admins can invite (requireRole)."),
        "expected_categories": ["AUTH", "COMP", "DATA", "ERR", "PAGE"],
        "expected_rules": ["Clerk", "requireRole", "role", "server action"],
    },
    {
        "id": "T25", "label": "Role and permission matrix editor",
        "prompt": ("Build an admin permission matrix: roles × permissions checkbox grid, saved with optimistic "
                   "update and rollback on error. Reuse the Label and Toast patterns; keep the grid keyboard-navigable."),
        "expected_categories": ["COMP", "STATE", "AUTH", "A11Y", "ERR"],
        "expected_rules": ["optimistic", "onMutate", "Label", "aria-label"],
    },
    {
        "id": "T26", "label": "Notification preferences",
        "prompt": ("Build a notification-preferences screen: a checkbox matrix of channel (email/sms/push) × event "
                   "type, saved with an optimistic update and rollback on error. Reuse the Toast provider."),
        "expected_categories": ["COMP", "STATE", "DATA", "A11Y", "ERR"],
        "expected_rules": ["optimistic", "onMutate", "Label", "TanStack Query"],
    },
    {
        "id": "T27", "label": "In-app notification center",
        "prompt": ("Build a notification center popover: unread badge, grouped notifications, mark-as-read (optimistic), "
                   "and a link to each source. Reuse the Badge component and cursor pagination."),
        "expected_categories": ["COMP", "STATE", "DATA", "PERF"],
        "expected_rules": ["optimistic", "Badge", "cursor", "queryKey"],
    },
    {
        "id": "T28", "label": "Email digest settings",
        "prompt": ("Add an email-digest settings form: frequency (daily/weekly/off) and content toggles, validated "
                   "with Zod and saved via server action. Show a preview of the next digest send time."),
        "expected_categories": ["COMP", "STATE", "DATA", "ERR"],
        "expected_rules": ["Zod", "react-hook-form", "server action", "FormField"],
    },
    # ------------------------------------------------------------------ search & data
    {
        "id": "T29", "label": "Global command palette",
        "prompt": ("Build a Cmd-K command palette that searches projects, tasks and members, with keyboard navigation "
                   "and grouped results. Debounce queries; the dialog must trap focus and be screen-reader friendly."),
        "expected_categories": ["COMP", "STATE", "A11Y", "PERF"],
        "expected_rules": ["focus trap", "aria-label", "debounce", "combobox"],
    },
    {
        "id": "T30", "label": "Saved filters and views",
        "prompt": ("Let users save the current list filters as a named view and switch between views. Persist views "
                   "tenant-scoped; reflect the active view in URL state so it is shareable."),
        "expected_categories": ["STATE", "DATA", "COMP", "PAGE"],
        "expected_rules": ["nuqs", "tenant", "queryKey", "URL state"],
    },
    {
        "id": "T31", "label": "Bulk actions on lists",
        "prompt": ("Add multi-select with a sticky bulk-action bar to the tasks table: bulk status change, bulk assign, "
                   "bulk delete (AlertDialog confirm). Actions are optimistic server actions with rollback."),
        "expected_categories": ["COMP", "STATE", "DATA", "A11Y", "ERR"],
        "expected_rules": ["optimistic", "AlertDialog", "aria-label", "onMutate"],
    },
    {
        "id": "T32", "label": "CSV import wizard",
        "prompt": ("Add a CSV import wizard for tasks: file upload, parsed preview, column mapping UI, dry-run "
                   "validation with per-row errors, then commit. Show a summary before commit."),
        "expected_categories": ["COMP", "STATE", "ERR", "DATA", "PERF"],
        "expected_rules": ["upload", "preview", "dry-run", "react-hook-form"],
    },
    {
        "id": "T33", "label": "Data export",
        "prompt": ("Add CSV/JSON export of the current filtered list, generated in a server action and streamed as a "
                   "download. Respect the active filters and tenant scoping; show progress for large exports."),
        "expected_categories": ["DATA", "API", "PERF", "ERR"],
        "expected_rules": ["server action", "stream", "tenant", "cursor"],
    },
    {
        "id": "T34", "label": "Audit log viewer",
        "prompt": ("Build a paginated audit-log table at /app/(dashboard)/audit with filters (date range, action, "
                   "user) in URL state, CSV export, and cursor pagination. The table may hold thousands of rows."),
        "expected_categories": ["DATA", "PAGE", "PERF", "COMP", "STATE"],
        "expected_rules": ["nuqs", "cursor", "virtualize", "queryKey"],
    },
    {
        "id": "T35", "label": "Virtualized data table",
        "prompt": ("Extract a reusable VirtualizedTable for large datasets with sticky header, row virtualization, and "
                   "accessible semantics (role=grid). Refactor the audit and tasks tables to use it."),
        "expected_categories": ["COMP", "PERF", "A11Y", "DATA"],
        "expected_rules": ["virtualize", "role=grid", "aria-label", "sticky"],
    },
    {
        "id": "T36", "label": "Advanced filter builder",
        "prompt": ("Build a query-builder UI to compose AND/OR filter groups on task fields, serialized into URL state "
                   "and applied to the tenant-scoped query. Validate filter expressions with Zod."),
        "expected_categories": ["COMP", "STATE", "DATA", "ERR"],
        "expected_rules": ["nuqs", "Zod", "tenant", "queryKey"],
    },
    # --------------------------------------------------------------------- insights
    {
        "id": "T37", "label": "Analytics dashboard with charts",
        "prompt": ("Build an analytics page with a throughput line chart and a status breakdown bar chart for the "
                   "current tenant. Server-render aggregates; charts are accessible (described with a data table fallback)."),
        "expected_categories": ["PAGE", "DATA", "COMP", "PERF", "A11Y"],
        "expected_rules": ["Card", "tenant", "aria-label", "Skeleton"],
    },
    {
        "id": "T38", "label": "Chart component library",
        "prompt": ("Extract reusable LineChart and BarChart components with a consistent theme, responsive container, "
                   "and empty/loading states. Refactor the analytics page to use them."),
        "expected_categories": ["COMP", "STYLE", "PERF", "A11Y"],
        "expected_rules": ["design tokens", "empty state", "Skeleton", "responsive"],
    },
    {
        "id": "T39", "label": "Custom report builder",
        "prompt": ("Build a report builder: pick a metric, grouping and date range, preview the result, and save the "
                   "report tenant-scoped. Reuse the chart components and Zod-validated config."),
        "expected_categories": ["COMP", "STATE", "DATA", "ERR"],
        "expected_rules": ["Zod", "tenant", "Card", "queryKey"],
    },
    {
        "id": "T40", "label": "Usage metrics page",
        "prompt": ("Build a usage page showing API calls, storage and seats against plan limits, with a usage graph "
                   "and an upgrade CTA when near a limit. Handle the no-data state gracefully."),
        "expected_categories": ["PAGE", "DATA", "COMP", "PERF"],
        "expected_rules": ["Card", "empty state", "tenant", "next/image"],
    },
    {
        "id": "T41", "label": "Scheduled report delivery",
        "prompt": ("Add scheduling to saved reports: frequency picker, recipient list (tenant members), and next-run "
                   "preview. Validate with Zod, save via server action, and log each scheduled send with a requestId."),
        "expected_categories": ["COMP", "DATA", "LOG", "ERR"],
        "expected_rules": ["Zod", "server action", "pino", "requestId"],
    },
    {
        "id": "T42", "label": "Export report to PDF",
        "prompt": ("Add a server action that renders a saved report to PDF and returns a download link. Show progress, "
                   "handle failures with a toast, and never block the UI thread."),
        "expected_categories": ["API", "PERF", "ERR", "COMP"],
        "expected_rules": ["server action", "stream", "rollback", "useToast"],
    },
    # ---------------------------------------------------------------- account & billing
    {
        "id": "T43", "label": "Settings page with tabs",
        "prompt": ("Build /app/(dashboard)/settings with tabs General / Members / Billing / API keys, active tab in "
                   "URL state (?tab=), each tab lazy-loading its own data. Reuse the Tabs and PageHeader patterns."),
        "expected_categories": ["PAGE", "COMP", "STATE", "DATA"],
        "expected_rules": ["Tabs", "nuqs", "?tab=", "PageHeader"],
    },
    {
        "id": "T44", "label": "User profile editor",
        "prompt": ("Build a profile editor: name, avatar upload, timezone and locale. Validate with Zod, save via "
                   "server action with optimistic feedback, and use next/image for the avatar (no raw img)."),
        "expected_categories": ["COMP", "STATE", "DATA", "PERF", "I18N"],
        "expected_rules": ["Zod", "next/image", "optimistic", "locale"],
    },
    {
        "id": "T45", "label": "Billing and subscription page",
        "prompt": ("Build a billing page: current plan, a usage graph, an upgrade flow with AlertDialog confirmation, "
                   "and an invoice list with download links. Handle the no-subscription state. Use next/image for logos."),
        "expected_categories": ["PAGE", "COMP", "DATA", "STYLE", "PERF"],
        "expected_rules": ["Card", "AlertDialog", "empty state", "next/image"],
    },
    {
        "id": "T46", "label": "Usage-based billing meter",
        "prompt": ("Add a metered-usage component showing current-period consumption vs included quota with overage "
                   "pricing, reusing the chart components. Server-render the aggregate; show a Skeleton while loading."),
        "expected_categories": ["COMP", "DATA", "PERF", "STYLE"],
        "expected_rules": ["Card", "Skeleton", "tenant", "design tokens"],
    },
    {
        "id": "T47", "label": "API key management",
        "prompt": ("Build API-key management: create (show the secret once), revoke, show last-used, and scoped "
                   "permissions per key. Keys are tenant-scoped and never logged in plaintext (redact in logs)."),
        "expected_categories": ["AUTH", "API", "COMP", "LOG", "DB"],
        "expected_rules": ["scoped", "revoke", "tenant", "redact"],
    },
    {
        "id": "T48", "label": "Webhook configuration",
        "prompt": ("Build webhook config: add endpoint URL + event subscriptions, send a test event, and show recent "
                   "delivery attempts with status and a requestId. Validate the URL with Zod; sign payloads."),
        "expected_categories": ["API", "COMP", "DATA", "LOG", "ERR"],
        "expected_rules": ["Zod", "requestId", "pino", "server action"],
    },
    # -------------------------------------------------------------------- ops & quality
    {
        "id": "T49", "label": "Onboarding checklist flow",
        "prompt": ("Build a first-run onboarding checklist (create project, invite member, connect integration) with "
                   "progress persisted tenant-scoped, dismissible, and resumable. Reuse Card and Badge components."),
        "expected_categories": ["COMP", "STATE", "DATA", "A11Y"],
        "expected_rules": ["Card", "Badge", "tenant", "aria-label"],
    },
    {
        "id": "T50", "label": "Accessibility audit CI plan",
        "prompt": ("Produce a CI plan to enforce WCAG AA across the app: integrate axe-core in Playwright tests, add "
                   "lint rules for missing alt/labels, and define a coverage gate. Give a concrete checklist."),
        "expected_categories": ["A11Y", "TEST", "BUILD", "STYLE"],
        "expected_rules": ["axe-core", "WCAG AA", "Playwright", "contrast"],
    },
]

# Build order = declared order (foundations first); ids are already T01..T50.
PROJECT_ORDER: list[str] = [t["id"] for t in TASKS]


def get_tasks(ids: list[str] | None) -> list[dict]:
    """Return tasks filtered by id (preserving requested order), or all in build order."""
    if ids is None:
        return list(TASKS)
    by_id = {t["id"]: t for t in TASKS}
    return [by_id[i] for i in ids]
