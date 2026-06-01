"""Tests for runner.judge — LLM-as-judge pure logic (prompt, parsing, aggregation)."""
from __future__ import annotations

from runner.judge import (
    DIMENSIONS,
    build_judge_prompt,
    parse_judge_response,
    aggregate_quality,
)


def test_build_judge_prompt_is_blind_and_complete():
    p = build_judge_prompt("Build a dashboard", "export default function P(){}")
    assert "Build a dashboard" in p
    assert "export default function P(){}" in p
    # blind: must not leak which retrieval mode produced it
    assert "semvec" not in p.lower() and "full-injection" not in p.lower()
    for d in DIMENSIONS:
        assert d in p
    assert "JSON" in p


def test_parse_plain_json():
    r = parse_judge_response('{"correctness":4,"structure":5,"rule_adherence":3,"completeness":4}')
    assert r == {"correctness": 4, "structure": 5, "rule_adherence": 3, "completeness": 4}


def test_parse_json_in_fences_with_prose():
    raw = "Sure, here is my review:\n```json\n{\"correctness\": 5, \"structure\": 4, " \
          "\"rule_adherence\": 4, \"completeness\": 5, \"note\": \"solid\"}\n```\nDone."
    r = parse_judge_response(raw)
    assert r["correctness"] == 5 and r["completeness"] == 5


def test_parse_clamps_out_of_range():
    r = parse_judge_response('{"correctness":9,"structure":0,"rule_adherence":3,"completeness":4}')
    assert r["correctness"] == 5  # clamped down
    assert r["structure"] == 1    # clamped up


def test_parse_coerces_float_and_string_numbers():
    r = parse_judge_response('{"correctness":"4","structure":3.0,"rule_adherence":3,"completeness":4}')
    assert r["correctness"] == 4 and r["structure"] == 3


def test_parse_missing_key_returns_none():
    assert parse_judge_response('{"correctness":4,"structure":5}') is None


def test_parse_garbage_returns_none():
    assert parse_judge_response("the model refused to answer") is None


def test_aggregate_quality_per_mode():
    judged = [
        {"mode": "semvec", "scores": {"correctness": 4, "structure": 4, "rule_adherence": 4, "completeness": 4}},
        {"mode": "semvec", "scores": {"correctness": 2, "structure": 2, "rule_adherence": 2, "completeness": 2}},
        {"mode": "full", "scores": {"correctness": 5, "structure": 3, "rule_adherence": 4, "completeness": 4}},
    ]
    agg = aggregate_quality(judged)
    assert agg["semvec"]["correctness"] == 3.0
    assert agg["semvec"]["overall"] == 3.0
    assert agg["full"]["correctness"] == 5.0
    assert agg["n"]["semvec"] == 2 and agg["n"]["full"] == 1


def test_aggregate_ignores_unscored():
    judged = [{"mode": "semvec", "scores": None},
              {"mode": "semvec", "scores": {"correctness": 4, "structure": 4, "rule_adherence": 4, "completeness": 4}}]
    agg = aggregate_quality(judged)
    assert agg["n"]["semvec"] == 1
