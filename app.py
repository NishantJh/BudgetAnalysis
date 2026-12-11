"""Streamlit UI: pick year, enter market levels, generate Word report + Excel."""
import os
import sys
import tempfile
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from budget import auth, commentary, llm, persist, pipeline  # noqa: E402

st.set_page_config(page_title="Union Budget Analysis", layout="centered")


def _secret(name, default=""):
    try:
        return st.secrets[name]
    except Exception:
        return os.environ.get(name, default)


def _gate() -> str:
    """Login + allowlist. Returns 'owner' or 'user'; stops the app otherwise. Fails closed."""
    if os.environ.get("BUDGET_LOCAL") == "1":  # local dev only
        return "owner"
    owner, allowed = _secret("OWNER_EMAIL"), _secret("ALLOWED_EMAILS")
    if not owner:
        st.error("App not configured: set OWNER_EMAIL and ALLOWED_EMAILS in Secrets (see DEPLOY.md).")
        st.stop()
    if not getattr(st.user, "is_logged_in", False):
        st.title("Union Budget Analysis")
        st.write("Sign in with an authorised account.")
        st.button("Sign in", on_click=st.login, type="primary")
        st.stop()
    r = auth.role(getattr(st.user, "email", None), owner, allowed)
    if r == "denied":
        st.error("This account is not authorised. Ask the owner to add your email.")
        st.button("Sign out", on_click=st.logout)
        st.stop()
    return r


ROLE = _gate()
if getattr(st.user, "is_logged_in", False):
    st.sidebar.write(f"{st.user.email} ({ROLE})")
    st.sidebar.button("Sign out", on_click=st.logout)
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
    # Only the owner may use keys stored in Secrets/env. Others enter their own (session only, never saved).
    def _get(name):
        return _secret(name) if ROLE == "owner" else ""
    det, key = llm.detect(_get)
    names = list(llm.PROVIDERS)
    provider = st.selectbox("AI provider", names, index=names.index(det),
                            format_func=lambda p: llm.PROVIDERS[p]["label"])
    key = _get(llm.PROVIDERS[provider]["env"]) or st.text_input(
        f"{llm.PROVIDERS[provider]['label']} API key (your own; kept for this session only)", type="password")
    base_url = ""
    dm = llm.default_model(provider)
    if provider == "compat":
        preset = st.selectbox("Preset", ["(custom)"] + list(llm.COMPAT_PRESETS))
        pu, pm = llm.COMPAT_PRESETS.get(preset, ("", ""))
        base_url = st.text_input("Base URL", _get("OPENAI_COMPAT_BASE_URL") or pu, key=f"url_{preset}")
        dm = _get("OPENAI_COMPAT_MODEL") or pm
    mk = f"models_{provider}_{base_url}"
    if key and st.button("Fetch available models"):
        st.session_state[mk] = llm.list_models(provider, key, base_url)
        if not st.session_state[mk]:
            st.warning("Could not fetch models; type the name instead.")
    found = st.session_state.get(mk) or []
    if found:
        model = st.selectbox("Model", found, index=found.index(dm) if dm in found else 0, key=f"sel_{mk}")
    else:
        model = st.text_input("Model", dm, key=f"model_{provider}_{dm}")
    model = model or dm
    mt = None
    if provider == "compat":
        mt = int(st.number_input("Max tokens (lower if your plan caps it)", 1000, 128000,
                                 int(_get("OPENAI_COMPAT_MAX_TOKENS") or 16000), step=1000))
    st.caption("If the site cannot be reached, upload the PDFs for the selected year.")
    bag = st.file_uploader("Budget at a Glance PDF", type=["pdf", "xlsx"])
    speech = st.file_uploader("Budget Speech PDF", type=["pdf"])
    rcpt = st.file_uploader("Receipt Budget PDF (allrec.pdf, optional)", type=["pdf"])
    ann14 = st.file_uploader("Receipt Budget Annexure 14 PDF (optional)", type=["pdf"])
    expp = st.file_uploader("Expenditure Profile PDF (optional)", type=["pdf"])

if submitted:
    uploads = {}
    if bag:
        uploads["bag"] = (bag.name, bag.getvalue())
    if speech:
        uploads["speech"] = (speech.name, speech.getvalue())
    for k, f in (("receipt", rcpt), ("annex14", ann14), ("expenditure_profile", expp)):
        if f:
            uploads[k] = (f.name, f.getvalue())
    if not key:
        st.warning("No API key: report will have tables and charts but no commentary.")
    with st.spinner("Fetching, parsing, writing..."):
        try:
            res = pipeline.run(year, older, key or None, market or None, model, provider=provider, base_url=base_url, max_tokens=mt,
                               data=Path(tempfile.gettempdir()) / "budget_data", uploads=uploads or None,
                               store=persist.make(_secret("GITHUB_TOKEN") if ROLE == "owner" else ""))
        except Exception as e:
            st.session_state.pop("res", None)
            st.error(f"Failed: {type(e).__name__}: {e}")
            st.stop()
    st.session_state["res"] = res
    st.session_state["res_year"] = year

res = st.session_state.get("res")
if res:
    ry = st.session_state.get("res_year", year)
    st.success("Report ready.")
    st.download_button("Download Word report", res["docx"], f"budget_{ry}.docx",
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document", key="dl_docx")
    st.download_button("Download Excel", res["xlsx"], f"budget_{ry}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_xlsx")
    try:
        dg = res.get("diagnostics", {})
        j = lambda k: ", ".join(str(x) for x in dg.get(k, [])) or "none"
        with st.expander("Run notes (not in the report)"):
            st.write("Items not found in source:", j("missing"))
            st.write("Numbers to verify in commentary:", j("number_checks"))
            st.write("Data checks:", j("quality"))
            st.write("Sections without commentary:", j("sections_without_commentary"))
    except Exception as e:
        st.caption(f"Run notes unavailable: {e}")
