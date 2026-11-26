"""openFDA drug label API: fetch the "Drug Interactions" section for an ingredient.

https://open.fda.gov/apis/drug/label/
Set OPENFDA_API_KEY to raise the rate limit (optional).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

import requests

from .cache import DiskCache

LABEL_URL = "https://api.fda.gov/drug/label.json"


@dataclass
class Passage:
    drug: str       # ingredient whose label this came from
    set_id: str     # label set id, for citation
    idx: int        # passage index within the section
    text: str

    @property
    def cite(self) -> str:
        return f"{self.drug}#{self.set_id[:8]}:{self.idx}"


def split_passages(section: str, max_chars: int = 700) -> list[str]:
    """Split a label section into passage-sized chunks on sentence boundaries,
    keeping numbered subsection headers (e.g. "7.2 CYP3A4 Inhibitors") with their text."""
    text = re.sub(r"\s+", " ", section).strip()
    parts = re.split(r"(?=\b\d{1,2}\.\d{1,2}\s+[A-Z])", text)  # subsection headers
    out: list[str] = []
    for part in parts:
        sents = re.split(r"(?<=[.;])\s+(?=[A-Z(])", part.strip())
        buf = ""
        for s in sents:
            if buf and len(buf) + len(s) > max_chars:
                out.append(buf.strip())
                buf = ""
            buf += s + " "
        if buf.strip():
            out.append(buf.strip())
    return [p for p in out if len(p) > 20]


class OpenFDA:
    def __init__(self, cache_dir: str, session: requests.Session | None = None, timeout: float = 20):
        self.cache = DiskCache(cache_dir, "openfda")
        self.http = session or requests.Session()
        self.timeout = timeout
        self.api_key = os.environ.get("OPENFDA_API_KEY")

    def _search(self, ingredient: str) -> dict:
        # Prefer single-ingredient labels: exact generic_name match first, then substance_name.
        q = ingredient.replace('"', "")
        searches = [
            f'openfda.generic_name.exact:"{q.upper()}"',
            f'openfda.substance_name:"{q}"',
        ]

        def fetch():
            for s in searches:
                params = {"search": f"{s} AND _exists_:drug_interactions", "limit": 5}
                if self.api_key:
                    params["api_key"] = self.api_key
                r = self.http.get(LABEL_URL, params=params, timeout=self.timeout)
                if r.status_code == 404:  # openFDA returns 404 for "no matches"
                    continue
                r.raise_for_status()
                return r.json()
            return {"results": []}

        return self.cache.get_or_compute(f"label:{ingredient.lower()}", fetch)

    def interaction_section(self, ingredient: str) -> tuple[str, str] | None:
        """Return (set_id, drug_interactions text) or None if no label has one.
        Picks the label with the longest interaction section (usually the innovator label)."""
        results = self._search(ingredient).get("results", [])
        best = None
        for res in results:
            text = " ".join(res.get("drug_interactions") or [])
            if text and (best is None or len(text) > len(best[1])):
                best = (res.get("set_id", "unknown"), text)
        return best

    def passages(self, ingredient: str) -> list[Passage]:
        sec = self.interaction_section(ingredient)
        if not sec:
            return []
        set_id, text = sec
        return [Passage(ingredient, set_id, i, p) for i, p in enumerate(split_passages(text))]
