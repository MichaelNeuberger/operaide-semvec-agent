"""Structural tests for the Operaide spec. Enforces the PLAN.md acceptance bar:
>=250 chunks, all 19 categories covered, well-formed and non-duplicated."""
from __future__ import annotations

from collections import Counter

import pytest

from spec.operaide_standard import OPERAIDE_SPEC
from runner.compliance import DEFAULT_TAGS


def test_at_least_250_chunks():
    assert len(OPERAIDE_SPEC) >= 250


def test_every_chunk_is_category_text_tuple():
    for chunk in OPERAIDE_SPEC:
        assert isinstance(chunk, tuple) and len(chunk) == 2
        cat, text = chunk
        assert cat in DEFAULT_TAGS, f"unknown category {cat!r}"
        assert isinstance(text, str) and 15 <= len(text) <= 600


def test_all_19_categories_present():
    cats = {c for c, _ in OPERAIDE_SPEC}
    assert cats == set(DEFAULT_TAGS)


def test_each_category_has_minimum_coverage():
    counts = Counter(c for c, _ in OPERAIDE_SPEC)
    for tag in DEFAULT_TAGS:
        assert counts[tag] >= 8, f"{tag} under-covered: {counts[tag]}"


def test_no_duplicate_rule_text():
    texts = [t.strip().lower() for _, t in OPERAIDE_SPEC]
    dupes = [t for t, n in Counter(texts).items() if n > 1]
    assert not dupes, f"duplicate rules: {dupes[:3]}"


@pytest.mark.parametrize("needle", [
    "console.log", "next/image", "tenantid", "react-hook-form",
])
def test_load_bearing_rules_exist(needle):
    """Compliance anti-pattern checks rely on these rules being in the spec."""
    blob = " ".join(t.lower() for _, t in OPERAIDE_SPEC)
    assert needle.lower() in blob
