"""Per-user AI settings kept in the user's own browser (localStorage). Never stored server-side."""
import json

FIELDS = ("provider", "key", "base_url", "model")


def storage_key(email: str) -> str:
    return "budget_ai_settings:" + (email or "local").strip().lower()


def dumps(settings: dict) -> str:
    return json.dumps({k: str(settings.get(k) or "") for k in FIELDS})


def loads(raw) -> dict:
    """Parse stored text; bad/missing data gives {}."""
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except ValueError:
        return {}
    if not isinstance(d, dict):
        return {}
    return {k: d[k] for k in FIELDS if isinstance(d.get(k), str) and d[k]}


def js_get(skey: str) -> str:
    return f"localStorage.getItem({json.dumps(skey)}) || ''"


def js_set(skey: str, settings: dict) -> str:
    return f"localStorage.setItem({json.dumps(skey)}, {json.dumps(dumps(settings))}) || 'ok'"


def js_remove(skey: str) -> str:
    return f"localStorage.removeItem({json.dumps(skey)}) || 'ok'"
