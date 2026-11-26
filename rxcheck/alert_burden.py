"""Step 4: alert burden on synthetic polypharmacy patients (Synthea).

    rxcheck-burden --systems keyword,rxcheck --max-patients 50

Reads Synthea's medications.csv (columns START, STOP, PATIENT, CODE, DESCRIPTION),
takes each patient's active medications (STOP empty), keeps patients with >= 5
distinct ingredients, checks every pair, and reports alerts per patient. This
turns precision into a number a clinician feels: how many pop-ups per chart.
"""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from . import systems as S
from .config import load_config
from .resources import Resources


def active_med_lists(med_csv: str | Path, min_meds: int = 5) -> dict[str, list[str]]:
    df = pd.read_csv(med_csv, usecols=lambda c: c.upper() in {"STOP", "PATIENT", "DESCRIPTION"})
    df.columns = [c.upper() for c in df.columns]
    active = df[df["STOP"].isna()]
    lists = active.groupby("PATIENT")["DESCRIPTION"].apply(lambda s: sorted(set(s)))
    return {p: meds for p, meds in lists.items() if len(meds) >= min_meds}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/default.yaml")
    ap.add_argument("--systems", default="openrx_rules,rxcheck")
    ap.add_argument("--max-patients", type=int, default=50)
    ap.add_argument("--min-meds", type=int, default=5)
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    lists = active_med_lists(cfg["paths"]["synthea_medications"], args.min_meds)
    rng = np.random.default_rng(cfg["seed"])
    pts = sorted(lists)
    pts = [pts[i] for i in rng.permutation(len(pts))[: args.max_patients]]
    res = Resources(cfg["paths"]["cache_dir"], cfg["retrieval"]["use_drug_classes"])

    rows = []
    for name in args.systems.split(","):
        system = S.build(name.strip(), cfg, res)
        for pt in pts:
            # Collapse products to ingredient keys so "warfarin 5 MG" and "warfarin 2 MG" don't pair.
            meds = sorted({res.drug(m).key: m for m in lists[pt]}.values())
            alerts = majors = 0
            for a, b in itertools.combinations(meds, 2):
                sev = system.predict(a, b).severity
                alerts += sev != "None"
                majors += sev == "Major"
            rows.append({"system": system.name, "patient": pt, "n_meds": len(meds),
                         "n_pairs": len(meds) * (len(meds) - 1) // 2, "alerts": alerts, "major_alerts": majors})

    df = pd.DataFrame(rows)
    out = Path(cfg["paths"]["results_dir"]) / cfg["run_name"] / "alert_burden"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "per_patient.csv", index=False)
    summary = df.groupby("system").agg(patients=("patient", "count"), median_meds=("n_meds", "median"),
                                       alerts_per_patient=("alerts", "mean"),
                                       major_alerts_per_patient=("major_alerts", "mean")).round(2)
    summary.to_csv(out / "summary.csv")
    print(summary.to_string())


if __name__ == "__main__":
    main()
