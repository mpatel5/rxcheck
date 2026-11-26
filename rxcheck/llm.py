"""LLM client with an on-disk response cache (same prompt -> same answer, free reruns)."""
from __future__ import annotations

import json
import os
import re
from typing import Any

from .cache import DiskCache


class LLM:
    def __init__(self, cfg: dict, cache_dir: str, client: Any | None = None):
        self.model = cfg.get("model") or os.environ.get("RXCHECK_MODEL")
        if not self.model:
            raise ValueError("No model set: put llm.model in the config or export RXCHECK_MODEL")
        cfg["model"] = self.model  # so results files record it
        self.temperature = cfg.get("temperature", 0)
        self.max_tokens = cfg.get("max_tokens", 600)
        self.prompt_version = cfg.get("prompt_version", "p1")
        self.cache = DiskCache(cache_dir, f"llm_{self.model}_{self.prompt_version}")
        self._client = client

    @property
    def client(self):
        if self._client is None:
            import anthropic  # reads ANTHROPIC_API_KEY

            self._client = anthropic.Anthropic()
        return self._client

    def complete(self, system: str, user: str) -> str:
        key = json.dumps([system, user, self.temperature, self.max_tokens])

        def call():
            msg = self.client.messages.create(
                model=self.model,
                system=system,
                messages=[{"role": "user", "content": user}],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

        return self.cache.get_or_compute(key, call)


def parse_json(text: str) -> dict:
    """Pull the first JSON object out of a model reply."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no JSON in reply: {text[:200]!r}")
    return json.loads(m.group(0))
