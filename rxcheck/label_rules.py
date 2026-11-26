"""Sentence-level DDI extraction from FDA label sections.

Adapted from OpenRx (backend/services/knowledge/ingestion/ddi_extractor.py and
knowledge/interaction_rules.py). For a source drug's label and the other drug's
name/class tokens, find sentences that:
  - mention one of the tokens,
  - use interaction language (required outside the Drug Interactions section),
  - are not negative statements ("no clinically significant interaction"),
  - are not a combination-product mention ("simvastatin and ezetimibe tablets"),
  - in Contraindications / Boxed Warning, explicitly describe co-use.
Each hit carries the section it came from; severity is derived from the section
and from strong clinical language.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

INTERACTION_KEYWORDS = (
    "interaction", "interactions", "interact", "concomitant", "coadminister", "co-administ",
    "combined with", "combined use", "concurrent use", "avoid", "contraindicated",
    "not recommended", "monitor", "adjust dose", "dose adjustment", "increased risk",
    "increase the risk", "increases the risk", "risk of", "may increase", "may decrease",
    "may enhance", "potentiate", "plasma concentrations", "serum concentrations", "auc",
    "cmax", "clearance", "cyp", "inhibitor", "inducer", "bleeding", "hemorrhage",
    "qt prolongation", "serotonin syndrome", "hypotension", "hyperkalemia", "hypoglycemia",
    "toxicity", "monitor inr", "affect hemostasis",
)

NEGATIVE_PHRASES = (
    "no interaction", "not been studied", "has not been studied", "no clinically significant",
    "no clinically important", "no meaningful clinically important", "no significant interaction",
    "no pharmacokinetic interaction", "no interaction was observed", "does not interact",
    "no known interaction", "did not affect", "did not alter", "no effect on",
)

CO_USE_TERMS = (
    "concomitant", "coadminister", "co-administ", "combined with", "interaction",
    "avoid use with", "should not be used with", "in combination with", "with strong",
    "taking", "receiving",
)

STRONG_LANGUAGE = re.compile(
    r"\b(contraindicat\w*|avoid\w*|do not (use|coadminister|co-administer)|should not be used|"
    r"fatal|life[- ]threatening|serious|torsade\w*|serotonin syndrome|hemorrhag\w*|"
    r"major bleeding|rhabdomyolysis|respiratory depression)\b",
    re.I,
)

_PRODUCT_WORDS = ("tablet", "tablets", "capsule", "capsules", "solution", "suspension", "product")


@dataclass(frozen=True)
class LabelHit:
    section: str
    sentence: str
    token: str

    @property
    def strong(self) -> bool:
        return bool(STRONG_LANGUAGE.search(self.sentence))


def _token_pattern(tokens: list[str]) -> re.Pattern | None:
    toks = sorted({t.strip() for t in tokens if t and len(t.strip()) >= 3}, key=len, reverse=True)
    if not toks:
        return None
    return re.compile(r"\b(" + "|".join(re.escape(t) for t in toks) + r")\b", re.I)


def is_negative(sentence: str) -> bool:
    s = sentence.lower()
    return any(p in s for p in NEGATIVE_PHRASES)


def is_combination_product(sentence: str, source: str, target: str) -> bool:
    s, a, b = sentence.lower(), source.lower(), target.lower()
    combos = (f"{a} and {b}", f"{b} and {a}", f"{a}/{b}", f"{b}/{a}", f"{a}-{b}", f"{b}-{a}")
    return any(c in s for c in combos) and any(w in s for w in _PRODUCT_WORDS)


def extract_hits(section: str, text: str, source_ingredient: str, tokens: list[str]) -> list[LabelHit]:
    pat = _token_pattern(tokens)
    if pat is None or not text:
        return []
    hits: list[LabelHit] = []
    for sent in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)):
        sent = sent.strip()
        if not sent:
            continue
        low = sent.lower()
        if section != "drug_interactions" and not any(k in low for k in INTERACTION_KEYWORDS):
            continue
        if is_negative(sent):
            continue
        for tok in {m.group(0).lower() for m in pat.finditer(sent)}:
            if is_combination_product(sent, source_ingredient, tok):
                continue
            if section in ("contraindications", "boxed_warning") and not any(t in low for t in CO_USE_TERMS):
                continue
            hits.append(LabelHit(section, sent, tok))
    return hits


def severity_from_hits(hits: list[LabelHit]) -> str:
    """Map label evidence to a DDInter-style severity.
    Boxed warning / contraindication co-use, or strong language anywhere -> Major.
    Drug Interactions or Warnings mention -> Moderate. Nothing -> None.
    (Rules never emit Minor: labels rarely mark an interaction as minor.)"""
    if not hits:
        return "None"
    if any(h.section in ("boxed_warning", "contraindications") or h.strong for h in hits):
        return "Major"
    return "Moderate"
