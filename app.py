"""
app.py — Streamlit web UI for acord-filler.
Deploy free at share.streamlit.io (see README).
"""

import io
import random
import sys
from datetime import date
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))
from acord_filler.main import build_data, fill_pdf

TEMPLATE = Path(__file__).parent / "acord-template.pdf"

st.set_page_config(page_title="ACORD 125 Filler", page_icon="📄")
st.title("📄 ACORD 125 Filler")
st.caption("Generates a filled ACORD 125 PDF with random but realistic US data.")

US_STATES = [
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
    "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
    "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
    "VA","WA","WV","WI","WY",
]

with st.sidebar:
    st.header("Options")
    seed = st.number_input("Random seed (0 = random each time)", min_value=0, value=0, step=1)
    state = st.selectbox("State (all addresses)", ["Random"] + US_STATES)

if not TEMPLATE.exists():
    st.error(f"Template not found: `{TEMPLATE}`. Add `acord-template.pdf` to the project root.")
    st.stop()

if st.button("Generate PDF", type="primary"):
    if seed:
        random.seed(int(seed))
        from faker import Faker
        Faker.seed(int(seed))

    fields, num_loc, agency, applicant, fein, locs = build_data(None if state == "Random" else state)

    with st.expander("Generated data", expanded=True):
        st.markdown(f"**Agency:** {agency['name']}")
        st.markdown(f"**Applicant:** {applicant}")
        st.markdown(f"**FEIN:** `{fein}`")
        st.markdown(f"**Locations ({num_loc}):**")
        for i, loc in enumerate(locs, 1):
            st.markdown(f"- **Loc {i}:** {loc['street']}, {loc['city']}, {loc['state']} {loc['zip']}")

    out = Path(f"/tmp/acord-filled-{date.today()}.pdf")
    fill_pdf(TEMPLATE, out, fields)

    st.download_button(
        label="⬇️ Download filled PDF",
        data=out.read_bytes(),
        file_name=out.name,
        mime="application/pdf",
    )
