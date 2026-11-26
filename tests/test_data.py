import numpy as np
import pandas as pd

from rxcheck.ddinter import load_ddinter
from rxcheck.normalize import clean_name
from rxcheck.openfda import split_passages
from rxcheck.splits import build_splits, sample_negatives


def test_clean_name_strips_salts_and_strength():
    assert clean_name("Sertraline Hydrochloride 50 MG") == "sertraline"
    assert clean_name("Metoprolol Succinate (Toprol XL)") == "metoprolol"


def test_ddinter_drops_unknown_and_keeps_most_severe(workspace):
    df = load_ddinter(workspace / "data/raw/ddinter")
    key = {(r.drug_a, r.drug_b): r for r in df.itertuples()}
    assert ("lisinopril", "simvastatin") not in key            # Unknown dropped
    wi = key[("ibuprofen", "warfarin")]                         # unordered, deduped
    assert wi.severity == "Major" and wi.n_conflicts == 1       # Major beats Moderate


def test_split_passages_keeps_subsections():
    ps = split_passages("7.1 Foo Something happens. More text here. 7.2 Bar Another thing happens here.")
    assert ps[0].startswith("7.1 Foo") and ps[1].startswith("7.2 Bar")


def test_negatives_never_known_pairs():
    pairs = pd.DataFrame({"drug_a": ["a", "a"], "drug_b": ["b", "c"], "severity": ["Major", "Minor"]})
    neg = sample_negatives(pairs, ["a", "b", "c", "d"], 3, np.random.default_rng(0))
    got = set(zip(neg.drug_a, neg.drug_b))
    assert not got & {("a", "b"), ("a", "c")} and len(got) == 3


def test_splits_disjoint_and_counted():
    rows = [(f"d{i}", f"d{i+1}", s) for i, s in enumerate(["Major"] * 6 + ["Moderate"] * 6 + ["Minor"] * 4)]
    pairs = pd.DataFrame(rows, columns=["drug_a", "drug_b", "severity"])
    held, dev = build_splits(pairs, None, {"Major": 3, "Moderate": 3, "Minor": 2, "None": 3},
                             {"Major": 2, "Moderate": 2, "Minor": 1, "None": 2}, seed=7)
    assert held.severity.value_counts().to_dict() == {"Major": 3, "Moderate": 3, "None": 3, "Minor": 2}
    assert not set(zip(held.drug_a, held.drug_b)) & set(zip(dev.drug_a, dev.drug_b))
    # same seed -> identical split
    held2, _ = build_splits(pairs, None, {"Major": 3, "Moderate": 3, "Minor": 2, "None": 3},
                            {"Major": 2, "Moderate": 2, "Minor": 1, "None": 2}, seed=7)
    pd.testing.assert_frame_equal(held, held2)
