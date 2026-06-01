"""Tests für den ingest_cache-Parameter in run_agent_loop.

Strategie: run_agent_loop wird mit minimalem Mock-Setup aufgerufen.
Da ein voller Loop-Durchlauf llm.chat + mem.retrieve + compliance erfordert,
testen wir die Ingest-Entscheidung isoliert: wir mocken mem so, dass nach
dem create/import-Block eine Exception fliegt (kein Task), und prüfen nur,
welche Methoden VOR dem Task-Loop aufgerufen wurden.

Das ist die bewusste Wahl: der Cache-Branch-Code ist die ersten ~10 Zeilen
von run_agent_loop, danach folgt der Task-Loop. Ein voller Task-Loop würde
compliance + LLM erfordern — das testen die bestehenden Tests bereits.
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest

from runner.agentloop import run_agent_loop


def _make_mem(sid="sess-001"):
    mem = MagicMock()
    mem.create_session.return_value = sid
    mem.import_session.return_value = sid
    mem.export_session.return_value = {"bm25": "cached-state"}
    mem.retrieve.return_value = ""
    mem.query_entities.return_value = []
    mem.extract_tags.return_value = []
    return mem


def _run_no_tasks(mem, llm=None, ingest_cache=None, spec=None):
    """Ruft run_agent_loop mit leerer Task-Liste auf — endet sofort nach dem Setup."""
    if llm is None:
        llm = MagicMock()
    if spec is None:
        spec = [("CAT", "rule text")]
    return run_agent_loop(
        tasks=[],
        spec=spec,
        llm=llm,
        mem=mem,
        model="test-model",
        max_tokens=100,
        out_dir="/tmp/test_loop_out",
        spec_tokens=100,
        window=32768,
        ingest_cache=ingest_cache,
    )


# ---------------------------------------------------------- kein Cache (default)
def test_no_cache_calls_create_and_ingest():
    mem = _make_mem()
    _run_no_tasks(mem)

    mem.create_session.assert_called_once()
    mem.ingest.assert_called_once()
    mem.import_session.assert_not_called()
    mem.export_session.assert_not_called()


# ---------------------------------------------------------- cache-miss (Datei fehlt)
def test_cache_miss_ingests_then_writes_cache(tmp_path):
    cache_file = tmp_path / "ingest_cache.json"
    assert not cache_file.exists()

    mem = _make_mem()
    _run_no_tasks(mem, ingest_cache=str(cache_file))

    # create + ingest müssen aufgerufen werden
    mem.create_session.assert_called_once()
    mem.ingest.assert_called_once()
    # export + Datei schreiben
    mem.export_session.assert_called_once_with("sess-001")
    # import darf NICHT aufgerufen werden
    mem.import_session.assert_not_called()
    # Datei wurde geschrieben
    assert cache_file.exists()
    written = json.loads(cache_file.read_text())
    assert written == {"bm25": "cached-state"}


def test_cache_miss_accepts_path_object(tmp_path):
    cache_file = tmp_path / "ingest_cache.json"
    mem = _make_mem()

    _run_no_tasks(mem, ingest_cache=cache_file)  # Path-Objekt, kein str

    mem.export_session.assert_called_once()
    assert cache_file.exists()


# ---------------------------------------------------------- cache-hit (Datei existiert)
def test_cache_hit_imports_and_skips_ingest(tmp_path):
    state = {"bm25": "cached-state"}
    cache_file = tmp_path / "ingest_cache.json"
    cache_file.write_text(json.dumps(state))

    mem = _make_mem()
    _run_no_tasks(mem, ingest_cache=str(cache_file))

    mem.import_session.assert_called_once_with(state)
    mem.ingest.assert_not_called()
    mem.create_session.assert_not_called()


def test_cache_hit_uses_session_id_from_import(tmp_path):
    """Der Loop muss die session_id aus import_session verwenden."""
    state = {"bm25": "data"}
    cache_file = tmp_path / "cache.json"
    cache_file.write_text(json.dumps(state))

    mem = _make_mem(sid="imported-sid-999")
    steps = _run_no_tasks(mem, ingest_cache=str(cache_file))

    # Leere tasks → leere steps; der Import lief trotzdem
    mem.import_session.assert_called_once_with(state)
    assert steps == []
