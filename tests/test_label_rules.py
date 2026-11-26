from rxcheck.label_rules import extract_hits, is_combination_product, is_negative, severity_from_hits
from rxcheck.resources import Resources
from rxcheck.systems.openrx_rules import OpenRxRules


def test_negative_and_combination_filters():
    assert is_negative("Lisinopril did not affect the pharmacokinetics of ibuprofen.")
    assert is_combination_product("Simvastatin and ezetimibe tablets contain two drugs.", "simvastatin", "ezetimibe")


def test_contraindication_requires_co_use_language():
    text = ("Clarithromycin is contraindicated in patients with hypersensitivity. "
            "Concomitant use with clarithromycin is contraindicated.")
    hits = extract_hits("contraindications", text, "simvastatin", ["clarithromycin"])
    assert len(hits) == 1 and hits[0].sentence.startswith("Concomitant")
    assert severity_from_hits(hits) == "Major"


def test_drug_interactions_mention_without_strong_language_is_moderate():
    hits = extract_hits("drug_interactions", "Fluconazole may increase INR.", "warfarin", ["fluconazole"])
    assert severity_from_hits(hits) == "Moderate"
    assert severity_from_hits([]) == "None"


def test_openrx_rules_end_to_end(workspace):
    sys = OpenRxRules(Resources(str(workspace / "data/cache"), offline=True))
    p = sys.predict("clarithromycin", "simvastatin")
    assert p.severity == "Major" and any(":CI" in c for c in p.citations)
    assert sys.predict("warfarin", "ibuprofen").severity == "Major"     # class match: NSAIDs + "serious bleeding"
    assert sys.predict("warfarin", "fluconazole").severity == "Moderate"
    assert sys.predict("lisinopril", "sertraline").severity == "None"
