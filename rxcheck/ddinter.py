"""Load DDInter interaction pairs as the reference standard.

DDInter (https://ddinter.scbdd.com/) publishes downloadable CSVs, one per ATC
group, with columns like:
    DDInterID_A, Drug_A, DDInterID_B, Drug_B, Level
where Level is Major / Moderate / Minor / Unknown.

Check DDInter's license/terms before redistributing. The repo ships a loader,
not the data: put the CSVs in data/raw/ddinter/ (see README).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .normalize import clean_name

LEVELS = {"major": "Major", "moderate": "Moderate", "minor": "Minor"}


def pair_key(a: str, b: str) -> tuple[str, str]:
    a, b = clean_name(a), clean_name(b)
    return (a, b) if a <= b else (b, a)


def load_ddinter(ddinter_dir: str | Path) -> pd.DataFrame:
    """Return one row per unordered drug pair: drug_a, drug_b, severity.
    Rows with Level=Unknown are dropped (no reference label). If a pair appears
    in several files with different levels, the most severe level is kept and the
    conflict is counted in `n_conflicts` for the write-up."""
    files = sorted(Path(ddinter_dir).glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"No DDInter CSVs in {ddinter_dir}. See README > Data.")
    frames = []
    for f in files:
        df = pd.read_csv(f)
        cols = {c.lower(): c for c in df.columns}
        need = ["drug_a", "drug_b", "level"]
        if not all(n in cols for n in need):
            raise ValueError(f"{f.name}: expected columns Drug_A, Drug_B, Level; got {list(df.columns)}")
        frames.append(df[[cols["drug_a"], cols["drug_b"], cols["level"]]].set_axis(need, axis=1))
    raw = pd.concat(frames, ignore_index=True)
    raw["severity"] = raw["level"].str.strip().str.lower().map(LEVELS)
    raw = raw.dropna(subset=["severity"])
    keys = raw.apply(lambda r: pair_key(r.drug_a, r.drug_b), axis=1)
    raw["a"], raw["b"] = zip(*keys)
    raw = raw[raw.a != raw.b]

    rank = {"Minor": 1, "Moderate": 2, "Major": 3}
    raw["rank"] = raw.severity.map(rank)
    g = raw.groupby(["a", "b"])
    out = g["rank"].max().map({v: k for k, v in rank.items()}).rename("severity").reset_index()
    out["n_conflicts"] = (g["severity"].nunique() > 1).astype(int).values
    return out.rename(columns={"a": "drug_a", "b": "drug_b"})
