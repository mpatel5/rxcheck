"""Step 3: run systems on a split and score them.

    rxcheck-eval --split dev --systems keyword,llm_only,rxcheck      # iterate here
    rxcheck-eval --split heldout --systems keyword,llm_only,rxcheck  # report these numbers

Writes results/<run_name>/<split>/:
  <system>_predictions.csv   one row per pair, with mechanism/action/citations
  metrics.json               point estimates + bootstrap CIs per system
  summary.md                 the table that goes in the write-up
  disagreements.csv          pairs where RxCheck != reference (for pharmacist adjudication)
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd

from . import systems as S
from .config import load_config
from .metrics import bootstrap, confusion
from .resources import Resources

ROWS = [
    ("major_sens_strict", "Major sensitivity (strict)"),
    ("major_sens_lenient", "Major sensitivity (any flag)"),
    ("major_ppv", "Major PPV"),
    ("any_sensitivity", "Any-interaction sensitivity"),
    ("any_specificity", "Specificity (true None)"),
    ("macro_f1", "Macro-F1 (4 classes)"),
]


def run_system(system: S.System, pairs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r in pairs.itertuples():
        t0 = time.time()
        pred = system.predict(r.drug_a, r.drug_b)
        rows.append({"pair_id": r.pair_id, "drug_a": r.drug_a, "drug_b": r.drug_b,
                     "true": r.severity, **{f"pred_{k}" if k == "severity" else k: v
                                            for k, v in pred.row().items()},
                     "seconds": round(time.time() - t0, 3)})
    return pd.DataFrame(rows)


def error_count(preds: pd.DataFrame) -> int:
    """Number of pairs where the system raised instead of answering.

    The systems catch exceptions and fall back to a "None" prediction, so a
    total outage is otherwise indistinguishable from a system that confidently
    finds no interactions.
    """
    if "error" not in preds:
        return 0
    return int(preds["error"].astype("string").fillna("").str.strip().ne("").sum())


def fmt(m: dict) -> str:
    return f"{m['point']:.2f} [{m['lo']:.2f}, {m['hi']:.2f}]"


def summarize(metrics: dict, cfg: dict, split: str, errors: dict[str, int] | None = None) -> str:
    names = list(metrics)
    lines = [f"Run `{cfg['run_name']}` · split `{split}` · n = {metrics[names[0]]['n']['point']} pairs · "
             f"model `{cfg['llm']['model']}` · prompt `{cfg['llm']['prompt_version']}` · seed {cfg['seed']} · "
             f"{int(cfg['eval']['ci']*100)}% bootstrap CI",
             "", "| Metric | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    for key, label in ROWS:
        lines.append(f"| {label} | " + " | ".join(fmt(metrics[n][key]) for n in names) + " |")
    if errors is not None:
        total = int(metrics[names[0]]["n"]["point"])
        lines.append("| Failed calls | " + " | ".join(f"{errors.get(n, 0)}/{total}" for n in names) + " |")
        broken = [n for n in names if errors.get(n, 0) > total * 0.05]
        if broken:
            lines += ["", f"**WARNING: {', '.join(broken)} failed on more than 5% of pairs. "
                          f"Those columns score failures as \"None\" and are not valid results.**"]
    return "\n".join(lines) + "\n"


def load_split(path: Path) -> pd.DataFrame:
    """Read a split CSV, keeping the severity label "None" as a string.

    "None" is one of pandas' default NA strings, so a plain read_csv turns the
    non-interacting class into NaN. The metrics count anything that is not the
    string "None" as a positive, so that silently reclassifies every negative
    pair as a true interaction: specificity becomes undefined and any-interaction
    sensitivity is divided by an inflated denominator.
    """
    return pd.read_csv(path, keep_default_na=False)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/default.yaml")
    ap.add_argument("--split", default="dev", choices=["dev", "heldout"])
    ap.add_argument("--systems", default=",".join(S.NAMES))
    ap.add_argument("--limit", type=int, default=None, help="First N pairs only (smoke tests)")
    ap.add_argument("--offline", action="store_true", help="Use cached data only")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    pairs = load_split(Path(cfg["paths"]["splits_dir"]) / f"{args.split}.csv")
    if args.limit:
        pairs = pairs.head(args.limit)
    out = Path(cfg["paths"]["results_dir"]) / cfg["run_name"] / args.split
    out.mkdir(parents=True, exist_ok=True)

    res = Resources(cfg["paths"]["cache_dir"], cfg["retrieval"]["use_drug_classes"], offline=args.offline)
    metrics, confusions, errors = {}, {}, {}
    for name in args.systems.split(","):
        system = S.build(name.strip(), cfg, res)
        print(f"running {system.name} on {len(pairs)} pairs ...")
        preds = run_system(system, pairs)
        preds.to_csv(out / f"{system.name}_predictions.csv", index=False)
        errors[system.name] = error_count(preds)
        metrics[system.name] = bootstrap(preds["true"], preds["pred_severity"],
                                         cfg["eval"]["bootstrap_iterations"], cfg["eval"]["ci"], cfg["seed"])
        confusions[system.name] = confusion(preds["true"], preds["pred_severity"]).to_dict()
        if system.name == "rxcheck":
            preds[preds["true"] != preds["pred_severity"]].to_csv(out / "disagreements.csv", index=False)

    (out / "metrics.json").write_text(json.dumps({"config": {k: v for k, v in cfg.items() if k != "_path"},
                                                  "metrics": metrics, "confusion": confusions}, indent=2))
    summary = summarize(metrics, cfg, args.split, errors)
    (out / "summary.md").write_text(summary)
    print(summary)


if __name__ == "__main__":
    main()
