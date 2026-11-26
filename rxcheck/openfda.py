"""openFDA drug label API: fetch the interaction-relevant sections for an ingredient.

https://open.fda.gov/apis/drug/label/
Set OPENFDA_API_KEY to raise the rate limit (optional).

Sections scanned (adapted from OpenRx's DDI ingestion section list): boxed warning,
contraindications, drug interactions, and warnings / warnings and precautions.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

import requests

from .cache import DiskCache

LABEL_URL = "https://api.fda.gov/drug/label.json"

# openFDA field -> short tag used in citations and prompts. Order = display priority.
SECTIONS = {
    "boxed_warning": "BW",
    "contraindications": "CI",
    "drug_interactions": "DI",
    "warnings_and_cautions": "WP",
    "warnings_and_precautions": "WP",
    "warnings": "W",
}


@dataclass(frozen=True)
class Passage:
    drug: str       # ingredient whose label this came from
    set_id: str     # label set id, for citation
    section: str    # openFDA field name, e.g. "contraindications"
    idx: int        # passage index within the section
    text: str

    @property
    def cite(self) -> str:
        return f"{self.drug}#{self.set_id[:8]}:{SECTIONS.get(self.section, '?')}{self.idx}"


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
            f'openfda.generic_name:"{q}"',
            f'openfda.substance_name:"{q}"',
        ]

        def fetch():
            for s in searches:
                params = {"search": s, "limit": 5}
                if self.api_key:
                    params["api_key"] = self.api_key
                r = self.http.get(LABEL_URL, params=params, timeout=self.timeout)
                if r.status_code == 404:  # openFDA returns 404 for "no matches"
                    continue
                r.raise_for_status()
                data = r.json()
                if data.get("results"):
                    return data
            return {"results": []}

        return self.cache.get_or_compute(f"label:{ingredient.lower()}", fetch)

    def sections(self, ingredient: str) -> tuple[str, dict[str, str]] | None:
        """Return (set_id, {section: text}) for the label with the most interaction-relevant
        text (usually the innovator label), or None if no label has any of the sections."""
        best = None
        for res in self._search(ingredient).get("results", []):
            secs = {f: " ".join(res.get(f) or []).strip() for f in SECTIONS}
            secs = {k: v for k, v in secs.items() if v}
            size = sum(len(v) for v in secs.values())
            if secs and (best is None or size > best[2]):
                set_id = res.get("set_id") or (res.get("openfda") or {}).get("spl_set_id", ["unknown"])[0]
                best = (set_id, secs, size)
        return (best[0], best[1]) if best else None

    def passages(self, ingredient: str) -> list[Passage]:
        got = self.sections(ingredient)
        if not got:
            return []
        set_id, secs = got
        out: list[Passage] = []
        for field, text in secs.items():
            out += [Passage(ingredient, set_id, field, i, p) for i, p in enumerate(split_passages(text))]
        return out
