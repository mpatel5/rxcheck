"""Step 1: normalize DDInter drugs and pull their openFDA interaction sections.

    rxcheck-fetch --config configs/default.yaml --top-n 400

Writes data/cache/drugs.json: {clean_name: {ingredients, rxcuis, classes, has_label, n_passages}}.
Everything is cached on disk, so reruns are free and offline-reproducible.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd

from .config import load_config
from .ddinter import load_ddinter
from .normalize import RxNorm, clean_name
from .openfda import OpenFDA


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/default.yaml")
    ap.add_argument("--top-n", type=int, default=400,
                    help="Only the N drugs with the most DDInter pairs (keeps API calls bounded)")
    ap.add_argument("--sleep", type=float, default=0.3, help="Seconds between drugs (rate limits)")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    cache = cfg["paths"]["cache_dir"]
    pairs = load_ddinter(cfg["paths"]["ddinter_dir"])
    counts = pd.concat([pairs.drug_a, pairs.drug_b]).value_counts()
    names = list(counts.index[: args.top_n])

    rx, fda = RxNorm(cache), OpenFDA(cache)
    out_path = Path(cache) / "drugs.json"
    drugs = json.loads(out_path.read_text()) if out_path.exists() else {}

    for i, name in enumerate(names, 1):
        key = clean_name(name)
        if key in drugs:
            continue
        try:
            d = rx.normalize(name, with_classes=cfg["retrieval"]["use_drug_classes"])
            passages = [p for ing in (d.ingredients or [key]) for p in fda.passages(ing)]
            drugs[key] = {
                "ingredients": d.ingredients or [key],
                "rxcuis": d.rxcuis,
                "classes": d.classes,
                "has_label": bool(passages),
                "n_passages": len(passages),
            }
        except Exception as e:  # keep going; record the failure
            drugs[key] = {"ingredients": [key], "rxcuis": [], "classes": [], "has_label": False,
                          "n_passages": 0, "error": str(e)[:200]}
        if i % 25 == 0:
            out_path.write_text(json.dumps(drugs, indent=1))
            print(f"{i}/{len(names)} drugs, {sum(v['has_label'] for v in drugs.values())} with labels")
        time.sleep(args.sleep)

    out_path.write_text(json.dumps(drugs, indent=1))
    n_lab = sum(v["has_label"] for v in drugs.values())
    print(f"Done: {len(drugs)} drugs, {n_lab} with an openFDA drug_interactions section -> {out_path}")


if __name__ == "__main__":
    main()
