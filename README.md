# BudgetAnalysis
Union Budget -> Word report + Excel. See [PLAN.md](PLAN.md), [docs/design.md](docs/design.md).

Run locally: `pip install -r requirements.txt && streamlit run app.py`
Commentary needs one key: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GEMINI_API_KEY` (env/secrets or typed in Settings; provider auto-detected, pick in Settings).

Deploy (Streamlit Community Cloud): share.streamlit.io > New app > repo NishantJh/BudgetAnalysis, branch main, file `app.py`. Advanced > Secrets: one of the keys above.
