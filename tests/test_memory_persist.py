"""Unit-Tests für SemvecMemory.export_session und import_session.
Keine echten HTTP-Calls — requests.Session wird vollständig gemockt."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from runner.memory import SemvecMemory


@pytest.fixture()
def mem():
    return SemvecMemory("http://localhost:9000", "test-key")


# ---------------------------------------------------------- export_session
def test_export_session_calls_correct_url(mem):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"state_dict": {"bm25": "data"}}
    mem.s.get = MagicMock(return_value=mock_resp)

    mem.export_session("sess-abc")

    mem.s.get.assert_called_once_with(
        "http://localhost:9000/v1/session/sess-abc/export",
        timeout=mem.timeout,
    )


def test_export_session_raises_on_error(mem):
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = Exception("500 Server Error")
    mem.s.get = MagicMock(return_value=mock_resp)

    with pytest.raises(Exception, match="500 Server Error"):
        mem.export_session("sess-abc")


def test_export_session_returns_state_dict_when_present(mem):
    state = {"bm25": "index-data", "vectors": [1, 2, 3]}
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"state_dict": state, "extra": "ignored"}
    mem.s.get = MagicMock(return_value=mock_resp)

    result = mem.export_session("sess-abc")

    assert result == state


def test_export_session_returns_full_body_when_no_state_dict_key(mem):
    """Fallback: wenn kein 'state_dict'-Key, gibt den ganzen Body zurück."""
    body = {"bm25": "index-data", "vectors": [1, 2, 3]}
    mock_resp = MagicMock()
    mock_resp.json.return_value = body
    mem.s.get = MagicMock(return_value=mock_resp)

    result = mem.export_session("sess-abc")

    assert result == body


# ---------------------------------------------------------- import_session
def test_import_session_calls_create_then_post(mem):
    mem.create_session = MagicMock(return_value="new-sess-xyz")

    mock_post_resp = MagicMock()
    mem.s.post = MagicMock(return_value=mock_post_resp)

    state = {"bm25": "data"}
    mem.import_session(state)

    mem.create_session.assert_called_once()


def test_import_session_posts_state_dict_to_correct_url(mem):
    mem.create_session = MagicMock(return_value="new-sess-xyz")

    mock_post_resp = MagicMock()
    mem.s.post = MagicMock(return_value=mock_post_resp)

    state = {"bm25": "data"}
    mem.import_session(state)

    mem.s.post.assert_called_once_with(
        "http://localhost:9000/v1/session/new-sess-xyz/import",
        json={"state_dict": state},
        timeout=mem.timeout,
    )


def test_import_session_returns_session_id(mem):
    mem.create_session = MagicMock(return_value="new-sess-xyz")
    mock_post_resp = MagicMock()
    mem.s.post = MagicMock(return_value=mock_post_resp)

    result = mem.import_session({"bm25": "data"})

    assert result == "new-sess-xyz"


def test_import_session_raises_on_post_error(mem):
    mem.create_session = MagicMock(return_value="new-sess-xyz")
    mock_post_resp = MagicMock()
    mock_post_resp.raise_for_status.side_effect = Exception("400 Bad Request")
    mem.s.post = MagicMock(return_value=mock_post_resp)

    with pytest.raises(Exception, match="400 Bad Request"):
        mem.import_session({"bm25": "data"})
