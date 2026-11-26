"""Baseline B: the LLM classifies the pair from drug names alone (no retrieval)."""
from __future__ import annotations

from .. import SEVERITIES
from ..llm import LLM, parse_json
from ..prompts import LLM_ONLY, SYSTEM
from .base import Prediction, System


def coerce_severity(s: str) -> str:
    s = (s or "").strip().capitalize()
    return s if s in SEVERITIES else "None"


class LLMOnly(System):
    name = "llm_only"

    def __init__(self, llm: LLM):
        self.llm = llm

    def predict(self, drug_a: str, drug_b: str) -> Prediction:
        try:
            out = parse_json(self.llm.complete(SYSTEM, LLM_ONLY.format(a=drug_a, b=drug_b)))
            sev = coerce_severity(out.get("severity", ""))
            return Prediction(sev, out.get("mechanism", ""), out.get("action", ""),
                              evidence="model_knowledge" if sev != "None" else "none")
        except Exception as e:
            return Prediction("None", error=str(e)[:200])
