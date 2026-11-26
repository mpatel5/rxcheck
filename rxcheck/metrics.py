"""Metrics for severity classification, with bootstrap confidence intervals.

Headline: sensitivity for Major interactions.
  - strict:  true Major predicted as Major
  - lenient: true Major flagged at any severity (not "None")
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import SEVERITIES


def _safe(num: float, den: float) -> float:
    return float(num / den) if den else float("nan")


def point_metrics(y_true: pd.Series, y_pred: pd.Series) -> dict[str, float]:
    t, p = np.asarray(y_true), np.asarray(y_pred)
    is_major, pred_major = t == "Major", p == "Major"
    pos, pred_pos = t != "None", p != "None"
    m = {
        "n": int(len(t)),
        "major_sens_strict": _safe((is_major & pred_major).sum(), is_major.sum()),
        "major_sens_lenient": _safe((is_major & pred_pos).sum(), is_major.sum()),
        "major_ppv": _safe((is_major & pred_major).sum(), pred_major.sum()),
        "any_sensitivity": _safe((pos & pred_pos).sum(), pos.sum()),
        "any_specificity": _safe((~pos & ~pred_pos).sum(), (~pos).sum()),
        "any_precision": _safe((pos & pred_pos).sum(), pred_pos.sum()),
        "exact_accuracy": float((t == p).mean()) if len(t) else float("nan"),
    }
    f1s = []
    for s in SEVERITIES:
        tp = ((t == s) & (p == s)).sum()
        prec, rec = _safe(tp, (p == s).sum()), _safe(tp, (t == s).sum())
        f1s.append(0.0 if not (prec + rec) or np.isnan(prec) or np.isnan(rec) else 2 * prec * rec / (prec + rec))
    m["macro_f1"] = float(np.mean(f1s))
    return m


def bootstrap(y_true: pd.Series, y_pred: pd.Series, iters: int = 2000, ci: float = 0.95,
              seed: int = 0) -> dict[str, dict[str, float]]:
    """Percentile bootstrap over pairs. Returns {metric: {point, lo, hi}}."""
    t, p = np.asarray(y_true), np.asarray(y_pred)
    point = point_metrics(t, p)
    rng = np.random.default_rng(seed)
    samples: dict[str, list[float]] = {k: [] for k in point if k != "n"}
    for _ in range(iters):
        idx = rng.integers(0, len(t), len(t))
        for k, v in point_metrics(t[idx], p[idx]).items():
            if k != "n":
                samples[k].append(v)
    a = (1 - ci) / 2
    out = {"n": {"point": point["n"], "lo": point["n"], "hi": point["n"]}}
    for k, vals in samples.items():
        v = np.array(vals, dtype=float)
        v = v[~np.isnan(v)]
        lo, hi = (np.quantile(v, [a, 1 - a]) if len(v) else (np.nan, np.nan))
        out[k] = {"point": point[k], "lo": float(lo), "hi": float(hi)}
    return out


def confusion(y_true: pd.Series, y_pred: pd.Series) -> pd.DataFrame:
    return pd.crosstab(pd.Categorical(y_true, SEVERITIES), pd.Categorical(y_pred, SEVERITIES),
                       rownames=["true"], colnames=["pred"], dropna=False)
