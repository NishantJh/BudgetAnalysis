# Deploy on Streamlit Community Cloud
1. Merge PRs to `main`. Sign in at https://share.streamlit.io with GitHub.
2. Create app: repo `NishantJh/BudgetAnalysis`, branch `main`, file `app.py`.
3. Advanced settings: Python 3.12. Secrets: paste one of `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, or the `OPENAI_COMPAT_*` trio for any OpenAI-compatible provider, e.g. Sarvam (see `.streamlit/secrets.toml.example`).
4. Deploy. No system packages needed (`packages.txt` not required; no LibreOffice).
Notes:
- indiabudget.gov.in may return 403 from cloud IPs. Use the app's Settings > upload Budget at a Glance + Speech PDFs.
- Bundled parsed data in `data/parsed` is used when present, so cached years need no download.
- Free apps sleep after inactivity; first load wakes them.

## Access control
App is closed by default. Set in Secrets: `OWNER_EMAIL`, `ALLOWED_EMAILS` (list) and an `[auth]` block (Google OIDC) as in `.streamlit/secrets.toml.example`.
- Owner: uses the key stored in Secrets.
- Allowed users: sign in with Google, enter their own API key in Settings. Key lives in the browser session only; never saved or logged. Secrets keys are not exposed to them.
- Add/remove a user: edit `ALLOWED_EMAILS`, save Secrets.
- Local dev: `BUDGET_LOCAL=1 streamlit run app.py` skips login.
