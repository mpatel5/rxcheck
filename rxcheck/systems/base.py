from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .. import SEVERITIES


@dataclass
class Prediction:
    severity: str                      # one of SEVERITIES
    mechanism: str = ""
    action: str = ""
    citations: list[str] = field(default_factory=list)  # Passage.cite ids
    evidence: str = "none"             # "label" | "model_knowledge" | "none"
    error: str = ""

    def __post_init__(self):
        if self.severity not in SEVERITIES:
            raise ValueError(f"bad severity {self.severity!r}")

    def row(self) -> dict:
        d = asdict(self)
        d["citations"] = ";".join(self.citations)
        return d


class System:
    name = "base"

    def predict(self, drug_a: str, drug_b: str) -> Prediction:  # pragma: no cover
        raise NotImplementedError
