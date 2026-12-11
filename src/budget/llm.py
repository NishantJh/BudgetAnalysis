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


def complete(provider: str, api_key: str, model: str, system: str, prompt: str,
             max_tokens: int = 8000, client=None, base_url: str = "") -> str:
    if provider == "anthropic":
        if client is None:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                     messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    if provider in ("openai", "compat"):
        if provider == "compat":
            if not base_url:
                raise ValueError("OpenAI-compatible provider needs a base URL (OPENAI_COMPAT_BASE_URL)")
            url = base_url.rstrip("/") + "/chat/completions"
        else:
            url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        if provider == "compat":
            headers["api-subscription-key"] = api_key  # Sarvam's native header; harmless elsewhere
        r = requests.post(url, headers=headers, timeout=300,
                          json={"model": model, "messages": [{"role": "system", "content": system},
                                                             {"role": "user", "content": prompt}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""
    if provider == "gemini":
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          headers={"x-goog-api-key": api_key}, timeout=300,
                          json={"systemInstruction": {"parts": [{"text": system}]},
                                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                                "generationConfig": {"maxOutputTokens": max_tokens}})
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    raise ValueError(f"unknown provider: {provider}")
