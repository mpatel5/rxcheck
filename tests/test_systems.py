import json

import pandas as pd

from rxcheck import evaluate, splits
from rxcheck.llm import LLM
from rxcheck.resources import Resources
from rxcheck.systems.keyword import KeywordBaseline
from rxcheck.systems.llm_only import LLMOnly
from rxcheck.systems.rag import RAG, retrieve


class FakeLLM(LLM):
    """Returns a canned reply and records the prompt."""

    def __init__(self, reply: dict | str):
        self.reply, self.prompts = reply, []

    def complete(self, system, user):
        self.prompts.append(user)
        return self.reply if isinstance(self.reply, str) else json.dumps(self.reply)


def res(ws):
    return Resources(str(ws / "data/cache"), offline=True)


def test_keyword_finds_named_drug_and_strong_language(workspace):
    kw = KeywordBaseline(res(workspace))
    assert kw.predict("simvastatin", "clarithromycin").severity == "Major"   # "contraindicated"
    assert kw.predict("ibuprofen", "warfarin").severity == "Major"           # "serious bleeding"
    assert kw.predict("lisinopril", "sertraline").severity == "None"


def test_retrieval_uses_drug_classes(workspace):
    # warfarin label says "nonsteroidal anti-inflammatory drugs (NSAIDs)"; ibuprofen's class matches.
    ps = retrieve(res(workspace), "warfarin", "ibuprofen", k=2)
    assert ps and "bleeding" in ps[0].text.lower()


def test_rag_maps_citations_and_flags_uncited(workspace):
    llm = FakeLLM({"severity": "Major", "mechanism": "additive bleeding", "action": "avoid",
                   "evidence": "label", "citations": ["P1", "P99"]})
    p = RAG(res(workspace), llm, top_k=3).predict("warfarin", "ibuprofen")
    # P1 = the top-ranked passage (7.2 bleeding risk); P99 is out of range and dropped
    assert p.severity == "Major" and p.citations == ["warfarin#set-warf:DI1"]
    assert "[P1]" in llm.prompts[0]

    p2 = RAG(res(workspace), FakeLLM({"severity": "major", "evidence": "label", "citations": []}),
             top_k=3).predict("warfarin", "ibuprofen")
    assert p2.severity == "Major" and p2.evidence == "label_uncited"


def test_llm_only_bad_json_degrades_to_none(workspace):
    p = LLMOnly(FakeLLM("sorry, I can't help")).predict("a", "b")
    assert p.severity == "None" and p.error


def test_end_to_end_split_and_eval_offline(workspace, monkeypatch):
    monkeypatch.chdir(workspace)
    cfg = str(workspace / "configs/test.yaml")
    splits.main(["--config", cfg])
    held = pd.read_csv(workspace / "data/splits/heldout.csv")
    assert len(held) == 3
    evaluate.main(["--config", cfg, "--split", "heldout", "--systems", "keyword", "--offline"])
    out = workspace / "results/test/heldout"
    assert (out / "keyword_predictions.csv").exists()
    m = json.loads((out / "metrics.json").read_text())["metrics"]["keyword"]
    assert 0 <= m["major_sens_strict"]["point"] <= 1
    assert "Major sensitivity" in (out / "summary.md").read_text()
    # held-out is frozen
    import pytest
    with pytest.raises(SystemExit):
        splits.main(["--config", cfg])
