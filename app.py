"""Streamlit UI: pick year, enter market levels, generate Word report + Excel."""
import os
import sys
import tempfile
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from budget import commentary, pipeline  # noqa: E402

st.set_page_config(page_title="Union Budget Analysis", layout="centered")
st.title("Union Budget Analysis")
st.caption("Budget year = FY start. 2025 means FY2025-26 (Budget of 1 Feb 2025).")

year = st.number_input("Budget year", 2015, 2035, 2025, step=1)
older = st.multiselect("Older years for comparison/trend", list(range(year - 1, year - 7, -1)), default=[year - 1, year - 2])
st.subheader("Market levels (optional)")
c1, c2, c3 = st.columns(3)
g10 = c1.text_input("10Y G-sec yield %")
usd = c2.text_input("USD/INR")
nifty = c3.text_input("Nifty 50")
st.caption("Budget-day reaction (optional)")
d1, d2, d3, d4 = st.columns(4)
sx = d1.text_input("Sensex change %")
nf = d2.text_input("Nifty change %")
yb = d3.text_input("10Y yield change bps")
fx = d4.text_input("USD/INR change %")
market = {k: v for k, v in {"10Y G-sec yield %": g10, "USD/INR": usd, "Nifty 50": nifty,
                            "Budget-day change: Sensex %": sx, "Budget-day change: Nifty %": nf,
                            "Budget-day change: 10Y yield bps": yb, "Budget-day change: USD/INR %": fx}.items() if v.strip()}

with st.expander("Settings"):
    try:
        key = st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        key = os.environ.get("ANTHROPIC_API_KEY", "")
    key = key or st.text_input("Anthropic API key", type="password")
    model = st.text_input("Claude model", commentary.DEFAULT_MODEL)
    st.caption("If the site cannot be reached, upload the PDFs for the selected year.")
    bag = st.file_uploader("Budget at a Glance PDF", type=["pdf", "xlsx"])
    speech = st.file_uploader("Budget Speech PDF", type=["pdf"])

if st.button("Generate report", type="primary"):
    uploads = {}
    if bag:
        uploads["bag"] = (bag.name, bag.getvalue())
    if speech:
        uploads["speech"] = (speech.name, speech.getvalue())
    if not key:
        st.warning("No API key: report will have tables and charts but no commentary.")
    with st.spinner("Fetching, parsing, writing..."):
        try:
            res = pipeline.run(year, older, key or None, market or None, model,
                               data=Path(tempfile.gettempdir()) / "budget_data", uploads=uploads or None)
        except Exception as e:
            st.error(f"Failed: {e}")
            st.stop()
    st.session_state["res"] = res

res = st.session_state.get("res")
if res:
    if res["parsed"].get("missing"):
        st.warning("Not found in source: " + ", ".join(res["parsed"]["missing"]))
    for w in res["commentary"]["warnings"]:
        st.info(f"Check number in commentary: {w}")
    st.download_button("Download Word report", res["docx"], f"budget_{year}.docx",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    st.download_button("Download Excel", res["xlsx"], f"budget_{year}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
