"""Tests für den Self-Repair-Retry in run_agent_loop.

Strategie: compliance.detect_violations läuft REAL (kein Mock), damit
is_accepted() echtes Verhalten zeigt. llm.chat und mem werden gemockt.
Der Task enthält ein reales expected_rules-Feld; make_record ruft
compliance.evaluate auf dem echten Output auf.

Echte Trigger:
- `<div onClick={...}>` → div_onclick (error) → is_accepted=False
- `<button onClick={...}>` → keine blocking violation → is_accepted=True
"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, call

import pytest

from runner.agentloop import run_agent_loop

# ------------------------------------------------------------------ fixtures

_TASK = {
    "id": "T_REPAIR",
    "label": "repair test task",
    "prompt": "Build an accessible click handler component.",
    "expected_rules": ["button"],
    "expected_categories": ["A11Y"],
}

# Output mit blocking violation (div_onclick, error-severity)
_BAD_OUTPUT = """\
```tsx
export default function BadComponent() {
  return <div onClick={() => console.log('x')}>click me</div>
}
```
"""

# Sauberer Output ohne blocking violation
_GOOD_OUTPUT = """\
```tsx
export default function GoodComponent() {
  return <button onClick={() => undefined}>click me</button>
}
```
"""

_USAGE = {"prompt_tokens": 100, "completion_tokens": 200}


def _make_mem():
    mem = MagicMock()
    mem.create_session.return_value = "sess-repair"
    mem.retrieve.return_value = ""
    mem.query_entities.return_value = []
    mem.extract_tags.return_value = []
    mem.pin_entity.return_value = True
    return mem


def _run(llm, mem, tmp_path, tasks=None):
    return run_agent_loop(
        tasks=tasks if tasks is not None else [_TASK],
        spec=[("A11Y", "use button for click targets")],
        llm=llm,
        mem=mem,
        model="test-model",
        max_tokens=200,
        out_dir=str(tmp_path),
        spec_tokens=50,
        window=32768,
    )


# ------------------------------------------------------------------ Fall 1
def test_repair_succeeds_on_second_attempt(tmp_path):
    """Erster Output blocking → Retry mit Feedback → zweiter Output akzeptiert."""
    llm = MagicMock()
    llm.chat.side_effect = [
        (_BAD_OUTPUT, _USAGE),   # erster Versuch: blocking div_onclick
        (_GOOD_OUTPUT, _USAGE),  # Retry: sauber
    ]
    mem = _make_mem()

    steps = _run(llm, mem, tmp_path)

    assert len(steps) == 1
    step = steps[0]
    assert step["accepted"] is True

    # llm.chat muss zweimal aufgerufen worden sein
    assert llm.chat.call_count == 2

    # Zweiter Aufruf muss Feedback im Prompt enthalten
    _, second_call_kwargs = llm.chat.call_args_list[1][0], llm.chat.call_args_list[1]
    second_prompt = llm.chat.call_args_list[1][0][1]  # positionales Arg: user-prompt
    assert "CI feedback" in second_prompt
    assert "div_onclick" in second_prompt or "button" in second_prompt.lower() or "A11Y" in second_prompt

    # Record enthält repaired=True
    rec_file = tmp_path / "T_REPAIR_agentloop.json"
    rec = json.loads(rec_file.read_text())
    assert rec["repaired"] is True


# ------------------------------------------------------------------ Fall 2
def test_no_repair_when_first_output_accepted(tmp_path):
    """Erster Output sauber → kein Retry, repaired=False."""
    llm = MagicMock()
    llm.chat.return_value = (_GOOD_OUTPUT, _USAGE)
    mem = _make_mem()

    steps = _run(llm, mem, tmp_path)

    assert steps[0]["accepted"] is True
    assert llm.chat.call_count == 1

    rec = json.loads((tmp_path / "T_REPAIR_agentloop.json").read_text())
    assert rec["repaired"] is False


# ------------------------------------------------------------------ Fall 3
def test_repair_fails_when_retry_also_blocking(tmp_path):
    """Beide Outputs blocking → am Ende rejected, llm.chat 2×."""
    llm = MagicMock()
    llm.chat.side_effect = [
        (_BAD_OUTPUT, _USAGE),
        (_BAD_OUTPUT, _USAGE),   # Retry auch schlecht
    ]
    mem = _make_mem()

    steps = _run(llm, mem, tmp_path)

    assert steps[0]["accepted"] is False
    assert llm.chat.call_count == 2

    rec = json.loads((tmp_path / "T_REPAIR_agentloop.json").read_text())
    # repaired=False, weil der Retry nicht erfolgreich war
    assert rec["repaired"] is False


# ------------------------------------------------------------------ Fall 4
def test_no_crash_when_first_llm_call_raises(tmp_path):
    """Exception beim ersten llm.chat → rejected, kein Retry, kein Crash."""
    llm = MagicMock()
    llm.chat.side_effect = RuntimeError("LLM timeout")
    mem = _make_mem()

    steps = _run(llm, mem, tmp_path)

    assert steps[0]["accepted"] is False
    assert llm.chat.call_count == 1  # kein Retry nach erster Exception

    rec = json.loads((tmp_path / "T_REPAIR_agentloop.json").read_text())
    assert "error" in rec
    assert rec["repaired"] is False


# ------------------------------------------------------------------ Fall 5 (bonus)
def test_repaired_field_always_present(tmp_path):
    """Jedes Record hat 'repaired', auch ohne Retry-Logik (Konsistenz)."""
    llm = MagicMock()
    llm.chat.return_value = (_GOOD_OUTPUT, _USAGE)
    mem = _make_mem()

    _run(llm, mem, tmp_path)

    rec = json.loads((tmp_path / "T_REPAIR_agentloop.json").read_text())
    assert "repaired" in rec


# ------------------------------------------------------------------ Fall 6 (bonus)
def test_no_crash_when_retry_llm_call_raises(tmp_path):
    """Exception beim Retry → Abbruch, ursprüngliches rec bleibt, kein Crash."""
    llm = MagicMock()
    llm.chat.side_effect = [
        (_BAD_OUTPUT, _USAGE),      # erster Versuch: blocking
        RuntimeError("retry boom"), # Retry wirft
    ]
    mem = _make_mem()

    steps = _run(llm, mem, tmp_path)

    assert steps[0]["accepted"] is False
    assert llm.chat.call_count == 2  # Retry wurde versucht

    rec = json.loads((tmp_path / "T_REPAIR_agentloop.json").read_text())
    assert rec["repaired"] is False
