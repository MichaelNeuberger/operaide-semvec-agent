"""Thin REST wrapper around the semvec server: create a session, ingest the
tagged spec once, retrieve top-K rules per task query."""
from __future__ import annotations

import re

import requests

_TAG_RE = re.compile(r"\[([A-Z][A-Z0-9]{1,5})\]")  # category tags start with a letter


class SemvecMemory:
    def __init__(self, url: str, license_key: str, *, dimension: int = 768,
                 model_name: str = "paraphrase-multilingual-mpnet-base-v2",
                 timeout: int = 300) -> None:
        self.url = url.rstrip("/")
        self.dimension = dimension
        self.model_name = model_name
        self.timeout = timeout
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {license_key}"
        self.s.headers["Content-Type"] = "application/json"

    def create_session(self) -> str:
        r = self.s.post(f"{self.url}/v1/session/create",
                        json={"dimension": self.dimension, "model_name": self.model_name},
                        timeout=self.timeout)
        r.raise_for_status()
        return r.json()["session_id"]

    def ingest(self, session_id: str, spec: list[tuple[str, str]]) -> None:
        """Push each tagged chunk into the session memory."""
        for cat, text in spec:
            msg = f"[{cat}] {text}"
            self.s.post(f"{self.url}/v1/run", json={"session_id": session_id, "message": msg}, timeout=30)
            self.s.post(f"{self.url}/v1/store", json={"session_id": session_id, "response": msg}, timeout=30)

    def retrieve(self, session_id: str, query: str) -> str:
        r = self.s.post(f"{self.url}/v1/run",
                        json={"session_id": session_id, "message": query}, timeout=30)
        r.raise_for_status()
        return r.json().get("context", "")

    def store_text(self, session_id: str, text: str) -> None:
        """Write a free-text memory back into the semantic store (accepted code)."""
        self.s.post(f"{self.url}/v1/run", json={"session_id": session_id, "message": text}, timeout=30)
        self.s.post(f"{self.url}/v1/store", json={"session_id": session_id, "response": text}, timeout=30)

    def pin_entity(self, session_id: str, key: str, kind: str, value: str,
                   context: str = "", importance: float = 1.0) -> bool:
        """Register a verbatim code entity in the literal cache. kind must be one of
        variable/function/class/path/error/signature/constant/type. Returns success."""
        r = self.s.post(f"{self.url}/v1/session/{session_id}/entities",
                        json={"key": key, "kind": kind, "value": value,
                              "context": context, "importance": importance}, timeout=30)
        return r.status_code in (200, 201)

    def query_entities(self, session_id: str, q: str, max_results: int = 10) -> list[dict]:
        """Keyword-query the literal cache for existing code entities."""
        r = self.s.get(f"{self.url}/v1/session/{session_id}/entities",
                       params={"q": q, "max_results": max_results}, timeout=30)
        r.raise_for_status()
        return r.json().get("entities", [])

    def export_session(self, session_id: str) -> dict:
        r = self.s.get(f"{self.url}/v1/session/{session_id}/export", timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        return body.get("state_dict", body)

    def import_session(self, state_dict: dict) -> str:
        sid = self.create_session()
        r = self.s.post(f"{self.url}/v1/session/{sid}/import",
                        json={"state_dict": state_dict}, timeout=self.timeout)
        r.raise_for_status()
        return sid

    @staticmethod
    def extract_tags(context: str) -> list[str]:
        return _TAG_RE.findall(context)
