"""Provider-neutral text completion. Anthropic via SDK; OpenAI, any OpenAI-compatible endpoint, and Gemini via REST (no extra deps)."""
import os

import requests

PROVIDERS = {
    "anthropic": {"env": "ANTHROPIC_API_KEY", "model": "claude-fable-5-2", "label": "Anthropic (Claude)"},
    "openai": {"env": "OPENAI_API_KEY", "model": "gpt-4o", "label": "OpenAI"},
    "compat": {"env": "OPENAI_COMPAT_API_KEY", "model": "", "label": "OpenAI-compatible (custom URL)"},
    "gemini": {"env": "GEMINI_API_KEY", "model": "gemini-2.5-pro", "label": "Google Gemini"},
}
DEFAULT_PROVIDER = "anthropic"
# Presets for the generic provider: base URL (chat/completions is appended) and a sample model.
COMPAT_PRESETS = {"Sarvam Token Factory": ("https://api.sarvam.ai/v2", "sarvam-105b"),
                  "OpenRouter": ("https://openrouter.ai/api/v1", ""),
                  "Together": ("https://api.together.xyz/v1", ""),
                  "Groq": ("https://api.groq.com/openai/v1", "")}


def default_model(provider: str) -> str:
    return PROVIDERS[provider]["model"]


def detect(get) -> tuple[str, str]:
    """First provider (Anthropic first) whose key `get(env_name)` returns. -> (provider, key) or (default, '')."""
    for p, c in PROVIDERS.items():
        k = get(c["env"])
        if k:
            return p, k
    return DEFAULT_PROVIDER, ""


def env_get(name: str) -> str:
    return os.environ.get(name, "")


def _check(r) -> None:
    """raise_for_status, but keep the provider's error body so the cause is visible."""
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} from {r.url.split('?')[0]}: {(r.text or '')[:500]}")


def list_models(provider: str, api_key: str, base_url: str = "") -> list[str]:
    """Model ids the key can use. [] on any failure (caller falls back to free text)."""
    try:
        if provider == "anthropic":
            r = requests.get("https://api.anthropic.com/v1/models?limit=100", timeout=20,
                             headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"})
        elif provider == "openai":
            r = requests.get("https://api.openai.com/v1/models", timeout=20,
                             headers={"Authorization": f"Bearer {api_key}"})
        elif provider == "compat":
            if not base_url:
                return []
            r = requests.get(base_url.rstrip("/") + "/models", timeout=20,
                             headers={"Authorization": f"Bearer {api_key}", "api-subscription-key": api_key})
        elif provider == "gemini":
            r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", timeout=20,
                             headers={"x-goog-api-key": api_key})
        else:
            return []
        if r.status_code >= 400:
            return []
        j = r.json()
        if provider == "gemini":
            return sorted(m["name"].removeprefix("models/") for m in j.get("models", [])
                          if "generateContent" in m.get("supportedGenerationMethods", []))
        return sorted(m["id"] for m in j.get("data", []) if m.get("id"))
    except Exception:
        return []


def complete(provider: str, api_key: str, model: str, system: str, prompt: str,
             max_tokens: int | None = None, client=None, base_url: str = "") -> str:
    if provider == "anthropic":
        max_tokens = max_tokens or 8000
        if client is None:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                     messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    if provider in ("openai", "compat"):
        if provider == "compat":
            if not model:
                raise ValueError("No model set. Set OPENAI_COMPAT_MODEL in Secrets (e.g. sarvam-105b) or pick one in Settings.")
            if not base_url:
                raise ValueError("OpenAI-compatible provider needs a base URL (OPENAI_COMPAT_BASE_URL)")
            url = base_url.rstrip("/") + "/chat/completions"
        else:
            url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        if provider == "compat":
            headers["api-subscription-key"] = api_key  # Sarvam's native header; harmless elsewhere
        body = {"model": model, "messages": [{"role": "system", "content": system},
                                             {"role": "user", "content": prompt}]}
        if provider == "compat":
            # Some hosts (Sarvam) reject or mis-size an unset/too-large limit; plan caps start at 4096.
            # Reasoning models burn tokens thinking, so start high; plan caps (e.g. 4096) get a retry below.
            body["max_tokens"] = max_tokens or int(os.environ.get("OPENAI_COMPAT_MAX_TOKENS") or 16000)
        r = requests.post(url, headers=headers, timeout=300, json=body)
        if (provider == "compat" and r.status_code == 400 and "max_tokens" in (r.text or "")
                and body["max_tokens"] > 4096):
            body["max_tokens"] = 4096
            r = requests.post(url, headers=headers, timeout=300, json=body)
        _check(r)
        ch = r.json()["choices"][0]
        if not (ch["message"].get("content") or "") and ch.get("finish_reason") == "length":
            raise RuntimeError("Model hit the token limit before writing any text (reasoning models spend tokens "
                               "thinking). Raise Max tokens (Settings / OPENAI_COMPAT_MAX_TOKENS; your plan may cap it) or pick a non-reasoning model.")
        return ch["message"].get("content") or ""
    if provider == "gemini":
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          headers={"x-goog-api-key": api_key}, timeout=300,
                          json={"systemInstruction": {"parts": [{"text": system}]},
                                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                                "generationConfig": {"maxOutputTokens": max_tokens or 8000}})
        _check(r)
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    raise ValueError(f"unknown provider: {provider}")
