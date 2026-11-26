"""Demo: paste a medication list, see flagged pairs with severity, mechanism and cited label text.

    streamlit run app/streamlit_app.py
"""
import itertools
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rxcheck import systems as S  # noqa: E402
from rxcheck.config import load_config  # noqa: E402
from rxcheck.resources import Resources  # noqa: E402

st.set_page_config(page_title="RxCheck", layout="wide")
st.title("RxCheck — drug interaction screening")
st.caption("Decision support for research and demonstration only. Not a substitute for clinical judgment. "
           "\"No interaction found\" means no evidence was found, not that the combination is safe.")

cfg = load_config("configs/default.yaml")


@st.cache_resource
def get_system(name: str):
    res = Resources(cfg["paths"]["cache_dir"], cfg["retrieval"]["use_drug_classes"])
    return S.build(name, cfg, res), res


example = "warfarin\nibuprofen\nsertraline\ntramadol\nsimvastatin\nclarithromycin\nlisinopril"
meds_text = st.text_area("Medication list (one per line)", example, height=200)
system_name = st.radio("System", S.NAMES, index=S.NAMES.index("rxcheck"), horizontal=True)

if st.button("Check interactions", type="primary"):
    meds = [m.strip() for m in meds_text.splitlines() if m.strip()]
    system, res = get_system(system_name)
    rows = []
    with st.spinner(f"Checking {len(meds) * (len(meds) - 1) // 2} pairs ..."):
        for a, b in itertools.combinations(meds, 2):
            p = system.predict(a, b)
            if p.severity != "None":
                rows.append({"Drug A": a, "Drug B": b, "Severity": p.severity, "Mechanism": p.mechanism,
                             "Action": p.action, "Evidence": p.evidence, "Cited label passages": ", ".join(p.citations)})
    order = {"Major": 0, "Moderate": 1, "Minor": 2}
    if rows:
        df = pd.DataFrame(rows).sort_values("Severity", key=lambda s: s.map(order))
        c1, c2, c3 = st.columns(3)
        c1.metric("Major", int((df.Severity == "Major").sum()))
        c2.metric("Moderate", int((df.Severity == "Moderate").sum()))
        c3.metric("Minor", int((df.Severity == "Minor").sum()))
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No interactions found in the available evidence.")
