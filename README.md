# RxCheck

**An evaluated drug–drug interaction checker.** Given a medication list, RxCheck flags interacting pairs, rates severity (Major / Moderate / Minor), explains the mechanism and recommended action, and cites the FDA label passage it relied on.

Built for [AI for Medicine: A Global Student Hackathon on the Future of Care](https://ai-for-medicine.devpost.com/) (Dec 2026).

> Decision support for research and demonstration only. Not a substitute for clinical judgment. "No interaction found" means no evidence was found, not that a combination is safe.

## Results

_Status: held-out evaluation designed and frozen (seed 20261204); results in progress. The table is filled in from `results/<run>/heldout/summary.md` after the held-out run._

| Metric | keyword | openrx_rules | llm_only | rxcheck |
|---|---|---|---|---|
| Major sensitivity (strict) | | | | |
| Major PPV | | | | |
| Specificity (true None) | | | | |
| Alerts per polypharmacy patient | | | | |

## What it compares

| System | How it decides |
|---|---|
| `keyword` (baseline A1) | Flags a pair when one drug's FDA label names the other anywhere in the interaction-relevant sections. Strong wording → Major, else Moderate. |
| `openrx_rules` (baseline A2) | Sentence-level label extraction adapted from OpenRx: scans Boxed Warning, Contraindications, Drug Interactions and Warnings; matches by ingredient and MED-RT drug class; drops negative statements and combination-product mentions; severity from the section matched and strong clinical language. |
| `llm_only` (baseline B) | LLM classifies the pair from drug names alone. |
| `rxcheck` | Retrieves the relevant label passages across those sections (name match + MED-RT class match + BM25, boosted for Boxed Warning / Contraindications), then the LLM classifies severity and cites passages. |

## Evaluation

- **Reference standard:** DDInter severity labels, independent of the FDA label text the systems read.
- **Held-out set:** stratified by severity plus sampled non-interacting pairs; frozen with a fixed seed before any prompt tuning (`rxcheck-split` refuses to overwrite it). Tuning uses `dev` only.
- **Metrics:** Major sensitivity (strict and any-flag), Major PPV, any-interaction sensitivity/specificity, macro-F1; 95% percentile bootstrap CIs.
- **Alert burden:** alerts per patient on Synthea synthetic patients with ≥5 active medications.
- **Adjudication:** RxCheck–DDInter disagreements reviewed by a pharmacist (single, unblinded reviewer — disclosed as a limitation).

## Quick start

```bash
pip install -e ".[app,dev]"
export RXCHECK_MODEL=...            # model id for llm_only and rxcheck
export ANTHROPIC_API_KEY=...        # provider key for that model
export OPENFDA_API_KEY=...          # optional, raises openFDA rate limits
pytest                              # fixture-based tests, no network
```

### Data

1. **DDInter:** download the CSVs from <https://ddinter.scbdd.com/download/> into `data/raw/ddinter/`. Check DDInter's terms before redistributing; this repo does not ship the data.
2. **Synthea (alert burden):** generate patients with [Synthea](https://github.com/synthetichealth/synthea) (`./run_synthea -p 1000`) and copy `output/csv/medications.csv` to `data/raw/synthea/`.
3. openFDA and RxNav are queried live and cached in `data/cache/`.

### Pipeline

```bash
rxcheck-fetch --top-n 400                                  # 1. normalize drugs, pull label sections
rxcheck-split                                              # 2. freeze dev + held-out sets
rxcheck-eval --split dev --limit 20                        # 3a. iterate on dev
rxcheck-eval --split heldout                               # 3b. the reported numbers
rxcheck-burden --systems openrx_rules,rxcheck --max-patients 50 # 4. alerts per patient
streamlit run app/streamlit_app.py                         # demo
```

Every result file records the run name, model, prompt version and seed from `configs/default.yaml`. LLM, openFDA and RxNav responses are cached, so `rxcheck-eval --offline` reproduces a run without network calls.

## Who benefits, and who could be harmed

_To write: pharmacists and prescribers screening polypharmacy patients; harm from missed Major interactions shown as safe, and from alert fatigue._

## Limitations

- DDInter absence ≠ no interaction: some "None" pairs may truly interact (checked during adjudication).
- Only drugs with an openFDA label that has a Drug Interactions section are evaluated.
- Out of scope: dosing, drug–disease and drug–food interactions, pediatrics.

## Attribution

Data: [openFDA](https://open.fda.gov/) drug labels · [DDInter](https://ddinter.scbdd.com/) · [RxNorm / RxNav / RxClass](https://lhncbc.nlm.nih.gov/RxNav/) (NLM) · [Synthea](https://synthetichealth.github.io/synthea/). Label-extraction rules, section list and drug-class filter adapted from OpenRx, a clinical pharmacology platform built by the author's team, used with the team's permission. Libraries: pandas, NumPy, rank-bm25, Streamlit, pytest.

**AI tools disclosure:** Claude (Anthropic) helped scaffold the repository structure, data loaders, evaluation harness and tests. All methods were reviewed and are explained by the author.
