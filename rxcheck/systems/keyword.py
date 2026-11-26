"""Baseline A: flag a pair if either drug's label interaction section names the other.

Severity is a crude text heuristic (no model): a matching passage that also
contains strong language ("contraindicated", "avoid", "fatal", ...) -> Major,
any other match -> Moderate, no match -> None. It never predicts Minor.
This is deliberately simple: it shows what label text alone gives you.
"""
from __future__ import annotations

import re

from ..resources import Resources
from .base import Prediction, System

STRONG = re.compile(
    r"\b(contraindicat\w*|avoid\w*|do not (use|coadminister|co-administer)|fatal|life[- ]threatening|"
    r"serious|torsade\w*|serotonin syndrome|hemorrhag\w*|bleeding)\b",
    re.I,
)


def mentions(text: str, terms: list[str]) -> bool:
    t = text.lower()
    return any(re.search(rf"\b{re.escape(term)}\b", t) for term in terms)


class KeywordBaseline(System):
    name = "keyword"

    def __init__(self, res: Resources, use_classes: bool = False):
        self.res = res
        self.use_classes = use_classes

    def predict(self, drug_a: str, drug_b: str) -> Prediction:
        hits = []
        for src, other in ((drug_a, drug_b), (drug_b, drug_a)):
            terms = self.res.drug(other).match_terms(include_classes=self.use_classes)
            hits += [p for p in self.res.passages(src) if mentions(p.text, terms)]
        if not hits:
            return Prediction("None", evidence="none")
        strong = any(STRONG.search(p.text) for p in hits)
        return Prediction(
            "Major" if strong else "Moderate",
            citations=[p.cite for p in hits[:3]],
            evidence="label",
        )
