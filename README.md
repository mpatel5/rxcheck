# RxCheck

**An evaluated drug–drug interaction checker.** Given a medication list, RxCheck flags interacting pairs, rates severity (Major / Moderate / Minor), explains the mechanism and recommended action, and cites the FDA label passage it relied on.

Built for [AI for Medicine: A Global Student Hackathon on the Future of Care](https://ai-for-medicine.devpost.com/) (Dec 2026).

> Decision support for research and demonstration only. Not a substitute for clinical judgment. "No interaction found" means no evidence was found, not that a combination is safe.

## Results

Held-out set, n = 525 pairs (150 Major / 150 Moderate / 75 Minor / 150 None),
`claude-sonnet-5-5`, prompt `p2`, seed 20261204, 95% percentile bootstrap CIs.
Reproduce with `rxcheck-eval --split heldout`; raw output in
[`results/v0/heldout/`](results/v0/heldout/).

| Metric | keyword | openrx_rules | llm_only | rxcheck |
|---|---|---|---|---|
| Major sensitivity (strict) | 0.03 [0.01, 0.06] | 0.07 [0.04, 0.12] | **0.44** [0.36, 0.52] | 0.31 [0.24, 0.38] |
| Major sensitivity (any flag) | 0.07 [0.03, 0.12] | 0.14 [0.09, 0.20] | **0.97** [0.94, 0.99] | 0.93 [0.89, 0.97] |
| Major PPV | 0.50 [0.17, 0.83] | 0.55 [0.32, 0.77] | 0.75 [0.66, 0.84] | **0.84** [0.73, 0.93] |
| Any-interaction sensitivity | 0.05 [0.03, 0.08] | 0.11 [0.08, 0.14] | **0.95** [0.92, 0.97] | 0.88 [0.85, 0.91] |
| Specificity (true None) | **0.99** [0.97, 1.00] | 0.96 [0.92, 0.99] | 0.39 [0.31, 0.47] | 0.60 [0.52, 0.68] |
| Macro-F1 (4 classes) | 0.14 [0.12, 0.16] | 0.16 [0.14, 0.19] | 0.45 [0.41, 0.49] | **0.46** [0.41, 0.50] |
| Failed calls | 0/525 | 0/525 | 9/525 | 13/525 |

### Alert burden

50 Synthea patients on 5+ active medications, median 6 medications (15 possible
pairs per patient). Reproduce with `rxcheck-burden`.

| System | Alerts per patient | Major alerts per patient |
|---|---|---|
| openrx_rules | 1.88 | 0.58 |
| rxcheck | **11.46** | 0.68 |

RxCheck flags 11.46 of the 15 pairs in a median chart, roughly three quarters
of every drug pair a patient is on, while surfacing no more Major
interactions than the rules baseline (0.68 vs 0.58). The extra ten alerts per
patient are Moderate and Minor. This is the specificity number in clinical
terms, and it is the mechanism by which decision support gets switched off.

### What the numbers show

1. **Label text alone cannot do pairwise DDI detection.** Across the 28
   interacting pairs in the dev slice, the partner drug is named in either
   label exactly once. DDInter's pairs are largely class-mediated (an
   anticoagulant with an NSAID, two immunosuppressants) and labels describe
   them at class level, so name matching caps out near 5% sensitivity.
   Expanding to MED-RT classes roughly doubles that and little more, because
   RxClass class names and label prose use different vocabulary.

2. **Retrieval trades recall for precision, and the trade is measurable.**
   Grounding raises specificity from 0.39 to 0.60 with non-overlapping
   confidence intervals: of 150 non-interacting pairs, `llm_only` clears 58
   and `rxcheck` clears 90. Major PPV rises from 0.75 to 0.84. The cost is
   sensitivity, 0.95 to 0.88. Macro-F1 is a tie because the two effects
   cancel, which is a reason not to lead with macro-F1 for a safety tool.

3. **Severity is systematically under-rated.** Both LLM systems flag almost
   every Major interaction as *something* (0.97 and 0.93 lenient sensitivity)
   but only call 44% and 31% of them Major. `rxcheck` labels 92 of 150 true
   Major pairs "Moderate". For an alerting system that is the difference
   between a hard stop and a dismissible notice, so detection rate overstates
   how useful either system would be in practice.

4. **Neither family is deployable alone.** Label matching almost never fires;
   the LLM fires constantly. Even at 0.60, specificity means two of every five
   safe pairs still raise an alert, which the alert-burden table turns into
   about twelve alerts on a routine six-drug chart.

### Known limitations of this run

- All 22 failed calls are the same `max_tokens: 600` truncation: the model
  writes a long mechanism, the reply is cut mid-string, and `parse_json`
  finds no closing brace. A failed parse currently becomes a `None`
  prediction, which scores as a confident negative. Raising the cap and
  moving to structured outputs is queued for v1.
- DDInter is the reference standard. Absence from DDInter is treated as "no
  interaction", which is not the same as a verified negative.
- Adjudication of disagreements is by a single unblinded reviewer.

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
