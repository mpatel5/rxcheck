"""Step 2: build and FREEZE the dev and held-out pair sets.

    rxcheck-split --config configs/default.yaml

The held-out file is written once. Rerunning refuses to overwrite it unless
--force is given, so prompt tuning can never leak into the reported numbers.

Negatives ("None"): pairs of drugs that both appear in DDInter but have no
DDInter record together. Absence from DDInter is not proof of no interaction;
this is stated as a limitation and checked during pharmacist adjudication.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .config import load_config
from .ddinter import load_ddinter


def sample_negatives(pairs: pd.DataFrame, drugs: list[str], n: int, rng: np.random.Generator,
                     exclude: set[tuple[str, str]] = frozenset()) -> pd.DataFrame:
    known = set(zip(pairs.drug_a, pairs.drug_b)) | set(exclude)
    drugs = sorted(set(drugs))
    out: set[tuple[str, str]] = set()
    tries = 0
    while len(out) < n and tries < n * 200:
        a, b = rng.choice(len(drugs), size=2, replace=False)
        k = tuple(sorted((drugs[a], drugs[b])))
        if k not in known and k not in out:
            out.add(k)
        tries += 1
    return pd.DataFrame(sorted(out), columns=["drug_a", "drug_b"]).assign(severity="None")


def build_splits(pairs: pd.DataFrame, allowed: set[str] | None, heldout_n: dict, dev_n: dict,
                 seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    if allowed is not None:
        pairs = pairs[pairs.drug_a.isin(allowed) & pairs.drug_b.isin(allowed)]
    universe = sorted(set(pairs.drug_a) | set(pairs.drug_b))

    held, dev = [], []
    for sev in ["Major", "Moderate", "Minor"]:
        pool = pairs[pairs.severity == sev]
        idx = rng.permutation(len(pool))
        nh, nd = heldout_n.get(sev, 0), dev_n.get(sev, 0)
        if nh + nd > len(pool):
            raise ValueError(f"Only {len(pool)} {sev} pairs available, need {nh + nd}. Fetch more drugs.")
        held.append(pool.iloc[idx[:nh]])
        dev.append(pool.iloc[idx[nh:nh + nd]])

    neg = sample_negatives(pairs, universe, heldout_n.get("None", 0) + dev_n.get("None", 0), rng)
    nh = heldout_n.get("None", 0)
    held.append(neg.iloc[:nh])
    dev.append(neg.iloc[nh:])

    def finish(parts, prefix):
        df = pd.concat(parts, ignore_index=True)[["drug_a", "drug_b", "severity"]]
        df = df.sample(frac=1, random_state=seed).reset_index(drop=True)
        df.insert(0, "pair_id", [f"{prefix}{i:04d}" for i in range(len(df))])
        return df

    held_df, dev_df = finish(held, "H"), finish(dev, "D")
    overlap = set(zip(held_df.drug_a, held_df.drug_b)) & set(zip(dev_df.drug_a, dev_df.drug_b))
    assert not overlap, f"dev/held-out overlap: {list(overlap)[:3]}"
    return held_df, dev_df


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/default.yaml")
    ap.add_argument("--force", action="store_true", help="Overwrite a frozen held-out set")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    out = Path(cfg["paths"]["splits_dir"])
    out.mkdir(parents=True, exist_ok=True)
    if (out / "heldout.csv").exists() and not args.force:
        raise SystemExit(f"{out/'heldout.csv'} is frozen. Use --force only if you have not tuned on it.")

    pairs = load_ddinter(cfg["paths"]["ddinter_dir"])
    allowed = None
    if cfg["splits"].get("require_label", True):
        drugs = json.loads((Path(cfg["paths"]["cache_dir"]) / "drugs.json").read_text())
        allowed = {k for k, v in drugs.items() if v.get("has_label")}

    held, dev = build_splits(pairs, allowed, cfg["splits"]["heldout_per_class"],
                             cfg["splits"]["dev_per_class"], cfg["seed"])
    held.to_csv(out / "heldout.csv", index=False)
    dev.to_csv(out / "dev.csv", index=False)
    meta = {"seed": cfg["seed"], "heldout_counts": held.severity.value_counts().to_dict(),
            "dev_counts": dev.severity.value_counts().to_dict(),
            "n_ddinter_pairs": int(len(pairs)), "n_conflicting_pairs": int(pairs.n_conflicts.sum())}
    (out / "splits_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
