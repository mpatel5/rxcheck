"""Prompts. Any change here -> bump llm.prompt_version in the config."""

SYSTEM = (
    "You are a clinical pharmacist screening a drug pair for a drug-drug interaction. "
    "Classify clinical severity using these definitions:\n"
    "- Major: the combination should be avoided or can cause serious harm (e.g. bleeding, "
    "serotonin syndrome, QT prolongation with arrhythmia, toxic levels of a narrow-therapeutic-index drug).\n"
    "- Moderate: may worsen the patient's condition or need dose adjustment or monitoring.\n"
    "- Minor: limited clinical effect; usually no change needed.\n"
    "- None: no clinically relevant interaction known.\n"
    "Reply with ONLY a JSON object, no prose."
)

LLM_ONLY = """Drug A: {a}
Drug B: {b}

Return JSON:
{{"severity": "Major|Moderate|Minor|None",
  "mechanism": "<one sentence, or empty if None>",
  "action": "<one sentence clinical recommendation, or empty if None>"}}"""

RAG = """Drug A: {a} (classes: {a_classes})
Drug B: {b} (classes: {b_classes})

Excerpts from the FDA labels (Boxed Warning, Contraindications, Drug Interactions, Warnings;
may be incomplete; a passage may refer to a drug class rather than the drug by name, and a
co-use statement in Boxed Warning or Contraindications is the strongest evidence):
{passages}

Decide the severity of the A-B interaction. Prefer the label excerpts. If they do not cover
this pair, you may use your own knowledge but must set "evidence" to "model_knowledge".
If neither supports an interaction, answer "None".

Return JSON:
{{"severity": "Major|Moderate|Minor|None",
  "mechanism": "<one sentence, or empty if None>",
  "action": "<one sentence clinical recommendation, or empty if None>",
  "evidence": "label|model_knowledge|none",
  "citations": ["<passage ids you relied on, e.g. P2>"]}}"""
