from __future__ import annotations

from ..llm import LLM
from ..resources import Resources
from .base import Prediction, System
from .keyword import KeywordBaseline
from .llm_only import LLMOnly
from .openrx_rules import OpenRxRules
from .rag import RAG

NAMES = ["keyword", "openrx_rules", "llm_only", "rxcheck"]


def build(name: str, cfg: dict, res: Resources, llm: LLM | None = None) -> System:
    if name == "keyword":
        return KeywordBaseline(res)
    if name == "openrx_rules":
        return OpenRxRules(res, cfg["retrieval"]["use_drug_classes"])
    llm = llm or LLM(cfg["llm"], cfg["paths"]["cache_dir"])
    if name == "llm_only":
        return LLMOnly(llm)
    if name == "rxcheck":
        return RAG(res, llm, cfg["retrieval"]["top_k"])
    raise ValueError(f"unknown system {name!r}; choose from {NAMES}")


__all__ = ["Prediction", "System", "build", "NAMES"]
