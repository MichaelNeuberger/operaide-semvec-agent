"""Tests for the realistic agent-loop pure logic (gating, code-entity extraction,
full-injection token accounting)."""
from __future__ import annotations

from runner.agentloop import (
    is_accepted,
    extract_code_entities,
    full_injection_tokens,
    exceeds_window,
    build_loop_system,
)


# ------------------------------------------------------------- acceptance gate
def _rec(violations):
    """violations: list of (code, severity)."""
    vs = [{"code": c, "severity": s} for c, s in violations]
    return {"compliance": {"violations_count": len(vs), "violations": vs}}


def test_accepted_when_no_violations():
    assert is_accepted(_rec([])) is True


def test_accepted_when_only_warnings():
    # CI-green proxy: warn-level lint (console.log, any) does not block a merge
    assert is_accepted(_rec([("console_log", "warn"), ("any_type", "warn")])) is True


def test_rejected_when_error_severity_violation():
    assert is_accepted(_rec([("raw_img", "error")])) is False


def test_rejected_on_error_record():
    rec = {"error": "boom", "compliance": {"violations_count": 0, "violations": []}}
    assert is_accepted(rec) is False


# ----------------------------------------------------- code-entity extraction
def test_extract_function_and_path():
    out = (
        "Here is the file `app/(dashboard)/users/page.tsx`:\n"
        "```tsx\n"
        "export default function UsersPage() { return null }\n"
        "export function UserRow() {}\n"
        "type UserRowProps = { id: string }\n"
        "```\n"
    )
    ents = extract_code_entities(out)
    keys = {(e["kind"], e["key"]) for e in ents}
    assert ("function", "UsersPage") in keys
    assert ("function", "UserRow") in keys
    assert ("type", "UserRowProps") in keys
    assert ("path", "app/(dashboard)/users/page.tsx") in keys


def test_extract_dedupes_and_skips_lowercase_helpers():
    out = "export function Foo(){}\nexport function Foo(){}\nfunction helper(){}"
    ents = extract_code_entities(out)
    foos = [e for e in ents if e["key"] == "Foo"]
    assert len(foos) == 1  # deduped
    # lowercase non-exported helper is not a public component entity
    assert all(e["key"] != "helper" for e in ents)


def test_extract_empty_output():
    assert extract_code_entities("") == []


# -------------------------------------------------- full-injection accounting
def test_full_injection_tokens_grows_with_accepted_code():
    assert full_injection_tokens(12000, []) == 12000
    assert full_injection_tokens(12000, [3000, 2500]) == 17500


def test_exceeds_window():
    assert exceeds_window(17500, 16000) is True
    assert exceeds_window(15000, 16000) is False


# --------------------------------------------------------------- prompt build
def test_build_loop_system_includes_standard_and_project_index():
    sys = build_loop_system("[PAGE] Use PageHeader.", ["UsersPage @ app/users/page.tsx"])
    assert "[PAGE] Use PageHeader." in sys
    assert "UsersPage @ app/users/page.tsx" in sys
    assert "Active Memory" in sys


def test_build_loop_system_handles_empty_project_index():
    sys = build_loop_system("[PAGE] x", [])
    assert "[PAGE] x" in sys  # no crash, no project section needed


# --------------------------------------------------------------- loop report
def test_build_loop_report_shows_crossover():
    from runner.agentloop import build_loop_report
    steps = [
        {"task_id": "T01", "label": "dash", "accepted": True, "input_tokens": 2200,
         "output_tokens": 3000, "compliance_score": 0.8, "violations": 0,
         "full_inj_tokens": 12000, "full_feasible": True, "n_entities": 4},
        {"task_id": "T02", "label": "form", "accepted": True, "input_tokens": 2400,
         "output_tokens": 2800, "compliance_score": 1.0, "violations": 0,
         "full_inj_tokens": 15000, "full_feasible": True, "n_entities": 3},
        {"task_id": "T03", "label": "audit", "accepted": False, "input_tokens": 2300,
         "output_tokens": 2600, "compliance_score": 0.5, "violations": 2,
         "full_inj_tokens": 17800, "full_feasible": False, "n_entities": 0},
    ]
    md = build_loop_report(steps, spec_tokens=12000, window=16000)
    assert "T01" in md and "T03" in md
    assert "✗" in md  # the rejected/over-window task is marked
    assert "16000" in md or "16,000" in md  # window referenced
    # crossover is communicated (the full-injection agent can no longer run)
    assert "cannot run" in md.lower() or "over window" in md.lower() or "crosses" in md.lower()
