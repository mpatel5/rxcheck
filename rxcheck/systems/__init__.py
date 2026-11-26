from __future__ import annotations

from ..llm import LLM
from ..resources import Resources
from .base import Prediction, System
from .keyword import KeywordBaseline
from .llm_only import LLMOnly
from .rag import RAG

NAMES = ["keyword", "llm_only", "rxcheck"]


def build(name: str, cfg: dict, res: Resources, llm: LLM | None = None) -> System:
    if name == "keyword":
        return KeywordBaseline(res)
    llm = llm or LLM(cfg["llm"], cfg["paths"]["cache_dir"])
    if name == "llm_only":
        return LLMOnly(llm)
    if name == "rxcheck":
        return RAG(res, llm, cfg["retrieval"]["top_k"])
    raise ValueError(f"unknown system {name!r}; choose from {NAMES}")


__all__ = ["Prediction", "System", "build", "NAMES"]
