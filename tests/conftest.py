import json
from pathlib import Path

import pandas as pd
import pytest

from rxcheck.cache import DiskCache

LABELS = {
    "warfarin": (
        "7 DRUG INTERACTIONS 7.1 General Information Drugs may interact with warfarin through "
        "pharmacodynamic or pharmacokinetic mechanisms. 7.2 Drugs that Increase Bleeding Risk "
        "Concomitant use of nonsteroidal anti-inflammatory drugs (NSAIDs) such as ibuprofen increases "
        "the risk of serious bleeding. Monitor patients closely. 7.3 CYP450 Interactions Inhibitors of "
        "CYP2C9 such as fluconazole may increase INR."
    ),
    "simvastatin": (
        "7 DRUG INTERACTIONS 7.1 Strong CYP3A4 Inhibitors Clarithromycin and other strong CYP3A4 "
        "inhibitors are contraindicated with simvastatin due to risk of myopathy and rhabdomyolysis. "
        "7.2 Grapefruit juice should be avoided."
    ),
    "lisinopril": (
        "7 DRUG INTERACTIONS 7.1 Diuretics Patients on diuretics may experience hypotension. "
        "7.2 Potassium supplements may increase serum potassium."
    ),
}


EXTRA_SECTIONS = {
    "simvastatin": {"contraindications": [
        "Concomitant administration of strong CYP3A4 inhibitors (e.g., clarithromycin) is contraindicated. "
        "Simvastatin and ezetimibe tablets are not contraindicated in this setting."]},
    "lisinopril": {"warnings_and_cautions": [
        "In a study, lisinopril did not affect the pharmacokinetics of ibuprofen. "
        "Hyperkalemia may occur with concomitant potassium supplements."]},
}


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A tmp project: DDInter fixture CSV, drugs.json, pre-filled openFDA cache, config."""
    raw = tmp_path / "data/raw/ddinter"
    raw.mkdir(parents=True)
    pd.DataFrame(
        [
            ["DDInter1", "Warfarin", "DDInter2", "Ibuprofen", "Major"],
            ["DDInter3", "Simvastatin", "DDInter4", "Clarithromycin", "Major"],
            ["DDInter1", "Warfarin", "DDInter5", "Fluconazole", "Moderate"],
            ["DDInter6", "Lisinopril", "DDInter2", "Ibuprofen", "Moderate"],
            ["DDInter6", "Lisinopril", "DDInter7", "Potassium chloride", "Minor"],
            ["DDInter3", "Simvastatin", "DDInter6", "Lisinopril", "Unknown"],
            ["DDInter2", "Ibuprofen", "DDInter1", "Warfarin", "Moderate"],  # conflict, reversed order
        ],
        columns=["DDInterID_A", "Drug_A", "DDInterID_B", "Drug_B", "Level"],
    ).to_csv(raw / "ddinter_B.csv", index=False)

    cache = tmp_path / "data/cache"
    fda = DiskCache(cache, "openfda")
    for drug, text in LABELS.items():
        rec = {"set_id": f"set-{drug}", "drug_interactions": [text]}
        rec.update(EXTRA_SECTIONS.get(drug, {}))
        fda.set(f"label:{drug}", {"results": [rec]})
    for drug in ["ibuprofen", "clarithromycin", "fluconazole", "potassium chloride", "sertraline"]:
        fda.set(f"label:{drug}", {"results": []})

    classes = {"ibuprofen": ["nonsteroidal anti-inflammatory drugs"],
               "clarithromycin": ["strong cyp3a4 inhibitors", "macrolides"],
               "fluconazole": ["cyp2c9 inhibitors"]}
    drugs = {d: {"ingredients": [d], "rxcuis": [], "classes": classes.get(d, []),
                 "has_label": d in LABELS, "n_passages": 1}
             for d in ["warfarin", "ibuprofen", "simvastatin", "clarithromycin", "fluconazole",
                       "lisinopril", "potassium chloride", "sertraline"]}
    (cache / "drugs.json").write_text(json.dumps(drugs))

    (tmp_path / "configs").mkdir()
    (tmp_path / "configs/test.yaml").write_text(f"""
run_name: test
seed: 1
paths:
  ddinter_dir: {raw}
  cache_dir: {cache}
  splits_dir: {tmp_path / 'data/splits'}
  results_dir: {tmp_path / 'results'}
  synthea_medications: {tmp_path / 'meds.csv'}
splits:
  heldout_per_class: {{Major: 1, Moderate: 1, Minor: 0, None: 1}}
  dev_per_class: {{Major: 1, Moderate: 0, Minor: 0, None: 1}}
  require_label: false
retrieval: {{top_k: 3, use_drug_classes: true}}
llm: {{provider: anthropic, model: fake-model, temperature: 0, max_tokens: 100, prompt_version: t}}
eval: {{bootstrap_iterations: 50, ci: 0.95}}
""")
    return tmp_path
