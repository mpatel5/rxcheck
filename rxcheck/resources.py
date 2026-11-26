"""Shared lookups used by every system: normalized drugs and label passages."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .normalize import Drug, RxNorm, clean_name
from .openfda import OpenFDA, Passage


class Resources:
    """Wraps RxNorm + openFDA with caches. Pass `offline=True` to use only what
    `rxcheck-fetch` already stored in data/cache/drugs.json (no network)."""

    def __init__(self, cache_dir: str, use_classes: bool = True, offline: bool = False):
        self.cache_dir = cache_dir
        self.use_classes = use_classes
        self.offline = offline
        self.rx = RxNorm(cache_dir)
        self.fda = OpenFDA(cache_dir)
        self._drugs: dict[str, dict] = {}
        p = Path(cache_dir) / "drugs.json"
        if p.exists():
            self._drugs = json.loads(p.read_text())

    @lru_cache(maxsize=None)
    def drug(self, name: str) -> Drug:
        rec = self._drugs.get(clean_name(name))
        if rec is not None:
            return Drug(query=name, ingredients=rec["ingredients"], rxcuis=rec["rxcuis"], classes=rec["classes"])
        if self.offline:
            return Drug(query=name, ingredients=[clean_name(name)])
        return self.rx.normalize(name, with_classes=self.use_classes)

    @lru_cache(maxsize=None)
    def passages(self, name: str) -> tuple[Passage, ...]:
        d = self.drug(name)
        out: list[Passage] = []
        for ing in d.ingredients or [clean_name(name)]:
            if self.offline and self.fda.cache.get(f"label:{ing.lower()}") is None:
                continue  # never touch the network in offline mode
            out.extend(self.fda.passages(ing))
        return tuple(out)
