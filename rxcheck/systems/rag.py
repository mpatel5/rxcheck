"""RxCheck: retrieve label passages for the pair, then the LLM classifies and cites.

Retrieval scores each passage from both labels against the *other* drug:
  - exact name match of the other drug's ingredients  -> +3
  - match of one of its drug classes (ATC / EPC)       -> +2
  - BM25 over the other drug's terms                   -> +normalized score
Top-k passages are numbered P1..Pk and sent to the LLM.
"""
from __future__ import annotations

import re

from rank_bm25 import BM25Okapi

from ..llm import LLM, parse_json
from ..openfda import Passage

SECTION_NAMES = {"boxed_warning": "Boxed Warning", "contraindications": "Contraindications",
                 "drug_interactions": "Drug Interactions", "warnings_and_cautions": "Warnings and Precautions",
                 "warnings_and_precautions": "Warnings and Precautions", "warnings": "Warnings"}
from ..prompts import RAG as RAG_PROMPT
from ..prompts import SYSTEM
from ..resources import Resources
from .base import Prediction, System
from .keyword import mentions
from .llm_only import coerce_severity

_TOK = re.compile(r"[a-z0-9]+")


def tokenize(s: str) -> list[str]:
    return _TOK.findall(s.lower())


def retrieve(res: Resources, drug_a: str, drug_b: str, k: int) -> list[Passage]:
    scored: list[tuple[float, Passage]] = []
    for src, other in ((drug_a, drug_b), (drug_b, drug_a)):
        ps = list(res.passages(src))
        if not ps:
            continue
        od = res.drug(other)
        names, classes = od.match_terms(include_classes=False), od.classes
        bm = BM25Okapi([tokenize(p.text) for p in ps])
        q = tokenize(" ".join(names + classes))
        bm_scores = bm.get_scores(q) if q else [0.0] * len(ps)
        top = max(bm_scores) or 1.0
        for p, b in zip(ps, bm_scores):
            s = b / top
            if mentions(p.text, names):
                s += 3
            if classes and mentions(p.text, classes):
                s += 2
            if s >= 2 and p.section in ("boxed_warning", "contraindications"):
                s += 1  # a co-use mention in BW/CI is the strongest label evidence
            scored.append((s, p))
    scored.sort(key=lambda x: -x[0])
    return [p for s, p in scored[:k] if s > 0]


class RAG(System):
    name = "rxcheck"

    def __init__(self, res: Resources, llm: LLM, top_k: int = 6):
        self.res, self.llm, self.top_k = res, llm, top_k

    def predict(self, drug_a: str, drug_b: str) -> Prediction:
        ps = retrieve(self.res, drug_a, drug_b, self.top_k)
        block = "\n".join(f"[P{i+1}] ({p.drug} label, {SECTION_NAMES.get(p.section, p.section)}) {p.text}"
                          for i, p in enumerate(ps)) or "(no passages found)"
        da, db = self.res.drug(drug_a), self.res.drug(drug_b)
        prompt = RAG_PROMPT.format(a=drug_a, b=drug_b, passages=block,
                            a_classes=", ".join(da.classes[:6]) or "unknown",
                            b_classes=", ".join(db.classes[:6]) or "unknown")
        try:
            out = parse_json(self.llm.complete(SYSTEM, prompt))
        except Exception as e:
            return Prediction("None", error=str(e)[:200])
        cites = []
        for c in out.get("citations") or []:
            m = re.fullmatch(r"P(\d+)", str(c).strip())
            if m and 1 <= int(m.group(1)) <= len(ps):
                cites.append(ps[int(m.group(1)) - 1].cite)
        sev = coerce_severity(out.get("severity", ""))
        evidence = out.get("evidence", "none")
        if evidence == "label" and not cites:  # claimed label support but cited nothing valid
            evidence = "label_uncited"
        return Prediction(sev, out.get("mechanism", ""), out.get("action", ""), cites, evidence)
