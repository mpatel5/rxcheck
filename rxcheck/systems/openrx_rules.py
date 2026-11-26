"""Baseline A2: OpenRx-style label rules (no model).

Scans the boxed warning, contraindications, drug interactions and warnings
sections of both drugs' labels with the sentence-level extractor in
`rxcheck.label_rules` (adapted from OpenRx), matching the other drug by
ingredient name and MED-RT drug class. Severity comes from which section
matched and from strong clinical language.
"""
from __future__ import annotations

from ..label_rules import extract_hits, severity_from_hits
from ..resources import Resources
from .base import Prediction, System


class OpenRxRules(System):
    name = "openrx_rules"

    def __init__(self, res: Resources, use_classes: bool = True):
        self.res = res
        self.use_classes = use_classes

    def predict(self, drug_a: str, drug_b: str) -> Prediction:
        hits, cites = [], []
        for src, other in ((drug_a, drug_b), (drug_b, drug_a)):
            tokens = self.res.drug(other).match_terms(include_classes=self.use_classes)
            for p in self.res.passages(src):
                h = extract_hits(p.section, p.text, p.drug, tokens)
                if h:
                    hits += h
                    cites.append(p.cite)
        sev = severity_from_hits(hits)
        if sev == "None":
            return Prediction("None", evidence="none")
        top = sorted(hits, key=lambda h: (h.section not in ("boxed_warning", "contraindications"), not h.strong))[0]
        return Prediction(sev, mechanism=top.sentence[:300], citations=list(dict.fromkeys(cites))[:3],
                          evidence="label")
