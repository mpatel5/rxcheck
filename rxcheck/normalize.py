"""Drug-name normalization with the NLM RxNav APIs.

Every drug is mapped to RxNorm *ingredient* concepts (TTY=IN) so brand names,
salts and combination products line up with DDInter and openFDA names.
Optionally expands each ingredient with its drug classes (ATC, EPC) so label
text like "NSAIDs" or "CYP3A4 inhibitors" can be matched to ibuprofen or
clarithromycin.

API docs: https://lhncbc.nlm.nih.gov/RxNav/APIs/
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import requests

from .cache import DiskCache

RXNAV = "https://rxnav.nlm.nih.gov/REST"
_DRUG_CLASS_TYPES = frozenset({"MOA", "EPC", "CHEM", "TC", "VA"})
_CHEM_SELF_RELAS = frozenset({"has_ingredient", "has_active_moiety"})
_SALTS = re.compile(
    r"\b(hydrochloride|hcl|sodium|potassium|calcium|magnesium|sulfate|mesylate|"
    r"maleate|tartrate|succinate|besylate|citrate|acetate|bromide|phosphate|fumarate)\b",
    re.I,
)


def clean_name(name: str) -> str:
    """Lowercase, strip salts, dosage text and punctuation."""
    s = name.lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\d+(\.\d+)?\s*(mg|mcg|g|ml|%)\b", " ", s)
    s = re.sub(r"[^a-z0-9\- ]", " ", s)
    toks = s.split()
    # Drop salt words only after the first token, so "potassium chloride" stays intact
    # while "sertraline hydrochloride" -> "sertraline".
    if len(toks) > 1:
        toks = [toks[0]] + [t for t in toks[1:] if not _SALTS.fullmatch(t)]
    return " ".join(toks)


@dataclass
class Drug:
    query: str
    ingredients: list[str] = field(default_factory=list)  # ingredient names, lowercase
    rxcuis: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)  # class names, lowercase

    @property
    def key(self) -> str:
        return "+".join(sorted(self.ingredients)) or clean_name(self.query)

    def match_terms(self, include_classes: bool = True) -> list[str]:
        terms = set(self.ingredients) | {clean_name(self.query)}
        if include_classes:
            terms |= set(self.classes)
        return sorted(t for t in terms if len(t) >= 3)


class RxNorm:
    def __init__(self, cache_dir: str, session: requests.Session | None = None, timeout: float = 15):
        self.cache = DiskCache(cache_dir, "rxnav")
        self.http = session or requests.Session()
        self.timeout = timeout

    def _get(self, path: str, params: dict) -> dict:
        key = path + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))

        def fetch():
            r = self.http.get(f"{RXNAV}{path}", params=params, timeout=self.timeout)
            r.raise_for_status()
            return r.json()

        return self.cache.get_or_compute(key, fetch)

    def rxcui(self, name: str) -> str | None:
        data = self._get("/rxcui.json", {"name": name, "search": 2})
        ids = (data.get("idGroup") or {}).get("rxnormId") or []
        if ids:
            return ids[0]
        data = self._get("/approximateTerm.json", {"term": name, "maxEntries": 1})
        cands = (data.get("approximateGroup") or {}).get("candidate") or []
        return cands[0]["rxcui"] if cands else None

    def ingredients(self, rxcui: str) -> list[tuple[str, str]]:
        data = self._get(f"/rxcui/{rxcui}/related.json", {"tty": "IN"})
        out = []
        for grp in (data.get("relatedGroup") or {}).get("conceptGroup") or []:
            for c in grp.get("conceptProperties") or []:
                out.append((c["rxcui"], c["name"].lower()))
        return out

    def classes(self, rxcui: str) -> list[str]:
        """Pharmacologic classes from MED-RT (mechanism, established class, chemical, VA),
        excluding disease / physiologic-effect tags and the CHEM row that is the drug
        itself. Filter adapted from OpenRx's normalization/rxnorm.py."""
        data = self._get("/rxclass/class/byRxcui.json", {"rxcui": rxcui, "relaSource": "MEDRT"})
        names: set[str] = set()
        for info in (data.get("rxclassDrugInfoList") or {}).get("rxclassDrugInfo") or []:
            item = info.get("rxclassMinConceptItem") or {}
            ctype = str(item.get("classType") or "").upper()
            rela = str(info.get("rela") or "").lower()
            if ctype not in _DRUG_CLASS_TYPES or (ctype == "CHEM" and rela in _CHEM_SELF_RELAS):
                continue
            if item.get("className"):
                names.add(re.sub(r"\s*\[\w+\]$", "", item["className"].lower()))
        return sorted(names)

    def normalize(self, name: str, with_classes: bool = True) -> Drug:
        drug = Drug(query=name)
        cui = self.rxcui(clean_name(name)) or self.rxcui(name)
        if not cui:
            return drug
        ings = self.ingredients(cui) or [(cui, clean_name(name))]
        drug.rxcuis = [c for c, _ in ings]
        drug.ingredients = sorted({n for _, n in ings})
        if with_classes:
            drug.classes = sorted({c for cui_i in drug.rxcuis for c in self.classes(cui_i)})
        return drug
