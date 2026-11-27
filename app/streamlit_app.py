"""Martech OS dashboard — one page per layer arrives in Step 6. Placeholder for now.

Run with `make setup-app && make app`.
"""

import streamlit as st

from martech_os.layers import LAYERS

st.set_page_config(page_title="Martech OS", layout="wide")
st.title("Martech OS")
st.caption("An AI marketing stack in five layers — with measurement built in.")
st.info("The dashboard arrives in Step 6. Run `make demo` to build the pipeline.")
st.dataframe(
    [
        {"Layer": f"L{layer.number}", "Name": layer.name, "Job": layer.job, "Step": layer.roadmap_step}
        for layer in LAYERS
    ],
    hide_index=True,
)
