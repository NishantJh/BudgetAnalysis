# BudgetAnalysis
Union Budget -> Word report + Excel. See [PLAN.md](PLAN.md), [docs/design.md](docs/design.md).

Run locally: `pip install -r requirements.txt && streamlit run app.py`
Needs `ANTHROPIC_API_KEY` (env/secrets or typed in Settings) for commentary.

Deploy (Streamlit Community Cloud): share.streamlit.io > New app > repo NishantJh/BudgetAnalysis, branch main, file `app.py`. Advanced > Secrets: `ANTHROPIC_API_KEY = "sk-..."`.
