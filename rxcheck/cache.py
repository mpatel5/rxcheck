"""Tiny JSON-on-disk cache so every network or LLM call is made once and the
evaluation can be rerun offline with identical inputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable


class DiskCache:
    def __init__(self, root: str | Path, namespace: str):
        self.dir = Path(root) / namespace
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        h = hashlib.sha256(key.encode()).hexdigest()[:24]
        return self.dir / f"{h}.json"

    def get(self, key: str) -> Any | None:
        p = self._path(key)
        if p.exists():
            return json.loads(p.read_text())["value"]
        return None

    def set(self, key: str, value: Any) -> None:
        self._path(key).write_text(json.dumps({"key": key, "value": value}))

    def get_or_compute(self, key: str, fn: Callable[[], Any]) -> Any:
        hit = self.get(key)
        if hit is not None:
            return hit
        value = fn()
        self.set(key, value)
        return value
