"""Access control: email allowlist + owner check. Pure logic, no Streamlit imports."""


def _emails(raw) -> set[str]:
    if isinstance(raw, str):
        raw = raw.replace(";", ",").split(",")
    return {e.strip().lower() for e in (raw or []) if e and e.strip()}


def role(email: str | None, owner, allowed) -> str:
    """'owner' | 'user' | 'denied'. Owner is always allowed."""
    e = (email or "").strip().lower()
    if not e:
        return "denied"
    if e in _emails(owner):
        return "owner"
    return "user" if e in _emails(allowed) else "denied"
