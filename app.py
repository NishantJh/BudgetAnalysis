"""Streamlit UI: pick year, enter market levels, generate Word report + Excel."""
import os
import sys
import tempfile
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from budget import commentary, llm, pipeline  # noqa: E402

st.set_page_config(page_title="Union Budget Analysis", layout="centered")
st.title("Union Budget Analysis")
st.caption("Budget year = FY start. 2025 means FY26 (Budget of 1 Feb 2025).")

with st.form("inputs"):
    st.subheader("Report inputs")
    year = st.number_input("Budget year", 2015, 2035, 2025, step=1)
    older = st.multiselect("Older years for trend charts", list(range(year - 1, year - 13, -1)), default=list(range(year - 1, year - 7, -1)))
    st.markdown("**Market levels at the Budget (optional)**")
    c1, c2, c3 = st.columns(3)
    g10 = c1.text_input("10Y G-sec yield %")
    usd = c2.text_input("USD/INR")
    nifty = c3.text_input("Nifty 50")
    st.markdown("**Budget-day reaction (optional)**")
    d1, d2, d3, d4 = st.columns(4)
    sx = d1.text_input("Sensex change %")
    nf = d2.text_input("Nifty change %")
    yb = d3.text_input("10Y yield change bps")
    fx = d4.text_input("USD/INR change %")
    st.markdown("**Market expectations before the Budget (optional, used to judge the bond-market read)**")
    e1, e2, e3 = st.columns(3)
    efd = e1.text_input("Expected fiscal deficit, % of GDP")
    egr = e2.text_input("Expected gross borrowing, Rs lakh cr")
    enb = e3.text_input("Expected net borrowing, Rs lakh cr")
    submitted = st.form_submit_button("Generate report", type="primary")
market = {k: v for k, v in {"10Y G-sec yield %": g10, "USD/INR": usd, "Nifty 50": nifty,
                            "Budget-day change: Sensex %": sx, "Budget-day change: Nifty %": nf,
                            "Budget-day change: 10Y yield bps": yb, "Budget-day change: USD/INR %": fx,
                            "Expected: Fiscal deficit % of GDP": efd, "Expected: Gross borrowing Rs lakh cr": egr,
                            "Expected: Net borrowing Rs lakh cr": enb}.items() if v.strip()}

with st.expander("Settings"):
    def _get(name):
        try:
            return st.secrets[name]
        except Exception:
            return os.environ.get(name, "")
    det, key = llm.detect(_get)
    names = list(llm.PROVIDERS)
    provider = st.selectbox("AI provider", names, index=names.index(det),
                            format_func=lambda p: llm.PROVIDERS[p]["label"])
    key = _get(llm.PROVIDERS[provider]["env"]) or st.text_input(f"{llm.PROVIDERS[provider]['label']} API key", type="password")
    base_url = ""
    dm = llm.default_model(provider)
    if provider == "compat":
        preset = st.selectbox("Preset", ["(custom)"] + list(llm.COMPAT_PRESETS))
        pu, pm = llm.COMPAT_PRESETS.get(preset, ("", ""))
        base_url = st.text_input("Base URL", _get("OPENAI_COMPAT_BASE_URL") or pu, key=f"url_{preset}")
        dm = _get("OPENAI_COMPAT_MODEL") or pm
    model = st.text_input("Model", dm, key=f"model_{provider}_{dm}")
    st.caption("If the site cannot be reached, upload the PDFs for the selected year.")
    bag = st.file_uploader("Budget at a Glance PDF", type=["pdf", "xlsx"])
    speech = st.file_uploader("Budget Speech PDF", type=["pdf"])

if submitted:
    uploads = {}
    if bag:
        uploads["bag"] = (bag.name, bag.getvalue())
    if speech:
        uploads["speech"] = (speech.name, speech.getvalue())
    if not key:
        st.warning("No API key: report will have tables and charts but no commentary.")
    with st.spinner("Fetching, parsing, writing..."):
        try:
            res = pipeline.run(year, older, key or None, market or None, model, provider=provider, base_url=base_url,
                               data=Path(tempfile.gettempdir()) / "budget_data", uploads=uploads or None)
        except Exception as e:
            st.error(f"Failed: {e}")
            st.stop()
    st.session_state["res"] = res

res = st.session_state.get("res")
if res:
    dg = res.get("diagnostics", {})
    with st.expander("Run notes (not in the report)"):
        st.write("Items not found in source:", ", ".join(dg.get("missing", [])) or "none")
        st.write("Numbers to verify in commentary:", ", ".join(dg.get("number_checks", [])) or "none")
        st.write("Data checks:", "; ".join(dg.get("quality", [])) or "none")
        st.write("Sections without commentary:", ", ".join(dg.get("sections_without_commentary", [])) or "none")
    st.download_button("Download Word report", res["docx"], f"budget_{year}.docx",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    st.download_button("Download Excel", res["xlsx"], f"budget_{year}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
