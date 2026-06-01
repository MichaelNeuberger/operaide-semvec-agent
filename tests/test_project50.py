"""Structural tests for the 50-task coherent project catalog."""
from __future__ import annotations

from tasks.project50 import TASKS, PROJECT_ORDER, get_tasks
from runner.compliance import DEFAULT_TAGS


def test_fifty_tasks():
    assert len(TASKS) == 50


def test_ids_sequential_and_unique():
    ids = [t["id"] for t in TASKS]
    assert ids == [f"T{i:02d}" for i in range(1, 51)]
    assert len(set(ids)) == 50


def test_project_order_covers_all_ids():
    assert PROJECT_ORDER == [t["id"] for t in TASKS]
    assert len(set(PROJECT_ORDER)) == 50


def test_required_fields_present_and_typed():
    for t in TASKS:
        assert isinstance(t["label"], str) and t["label"]
        assert isinstance(t["prompt"], str) and len(t["prompt"]) > 20
        assert isinstance(t["expected_categories"], list) and t["expected_categories"]
        assert isinstance(t["expected_rules"], list) and t["expected_rules"]


def test_expected_categories_are_valid_tags():
    for t in TASKS:
        for cat in t["expected_categories"]:
            assert cat in DEFAULT_TAGS, f"{t['id']} has unknown category {cat}"


def test_get_tasks_none_returns_all_in_build_order():
    got = get_tasks(None)
    assert len(got) == 50
    assert [t["id"] for t in got] == PROJECT_ORDER


def test_get_tasks_filters_by_id():
    got = get_tasks(["T05", "T01"])
    assert [t["id"] for t in got] == ["T05", "T01"]
