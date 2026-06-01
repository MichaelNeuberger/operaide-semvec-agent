"""OpenAI-compatible chat client (LM Studio). Returns content + ground-truth
token usage from the API response — not tiktoken estimates."""
from __future__ import annotations

import requests


class LLMClient:
    def __init__(self, base_url: str, api_key: str = "lm-studio", timeout: int = 900) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def chat(self, system: str, user: str, *, model: str,
             max_tokens: int = 8000, temperature: float = 0.0,
             seed: int = 42) -> tuple[str, dict]:
        """Return (content, usage). usage has prompt_tokens / completion_tokens."""
        r = requests.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "seed": seed,
            },
            timeout=self.timeout,
        )
        r.raise_for_status()
        data = r.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {}) or {}
        return content, usage

    def list_models(self) -> list[str]:
        r = requests.get(f"{self.base_url}/models",
                         headers={"Authorization": f"Bearer {self.api_key}"}, timeout=30)
        r.raise_for_status()
        return [m["id"] for m in r.json().get("data", [])]
