import math

import pandas as pd

from rxcheck.metrics import bootstrap, confusion, point_metrics


def test_point_metrics_hand_computed():
    t = pd.Series(["Major", "Major", "Moderate", "None", "None", "Minor"])
    p = pd.Series(["Major", "Moderate", "Moderate", "None", "Major", "None"])
    m = point_metrics(t, p)
    assert m["major_sens_strict"] == 0.5          # 1 of 2 Majors called Major
    assert m["major_sens_lenient"] == 1.0         # both Majors flagged
    assert m["major_ppv"] == 0.5                  # 2 Major calls, 1 right
    assert m["any_sensitivity"] == 0.75           # 3 of 4 true interactions flagged
    assert m["any_specificity"] == 0.5            # 1 of 2 Nones kept None
    assert math.isclose(m["exact_accuracy"], 3 / 6)


def test_bootstrap_ci_contains_point():
    t = pd.Series(["Major"] * 20 + ["None"] * 20)
    p = pd.Series(["Major"] * 15 + ["None"] * 5 + ["None"] * 18 + ["Major"] * 2)
    b = bootstrap(t, p, iters=300, seed=0)
    s = b["major_sens_strict"]
    assert s["point"] == 0.75 and s["lo"] <= 0.75 <= s["hi"]


def test_confusion_has_all_classes():
    c = confusion(pd.Series(["Major"]), pd.Series(["None"]))
    assert list(c.index) == ["Major", "Moderate", "Minor", "None"]
    assert c.loc["Major", "None"] == 1


def test_load_split_keeps_none_label(tmp_path):
    """A plain read_csv turns the "None" class into NaN, which the metrics then
    score as a true interaction. Guard the loader against that regression."""
    from rxcheck.evaluate import load_split

    p = tmp_path / "dev.csv"
    p.write_text("drug_a,drug_b,severity\nwarfarin,fluconazole,Major\naspirin,loratadine,None\n")
    df = load_split(p)
    assert list(df["severity"]) == ["Major", "None"]
    assert (df["severity"] == "None").sum() == 1
