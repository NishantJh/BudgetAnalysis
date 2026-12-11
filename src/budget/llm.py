"""Provider-neutral text completion. Anthropic via SDK; OpenAI and Gemini via REST (no extra deps)."""
import os

import requests

PROVIDERS = {
    "anthropic": {"env": "ANTHROPIC_API_KEY", "model": "claude-fable-5-2", "label": "Anthropic (Claude)"},
    "openai": {"env": "OPENAI_API_KEY", "model": "gpt-4o", "label": "OpenAI"},
    "gemini": {"env": "GEMINI_API_KEY", "model": "gemini-2.5-pro", "label": "Google Gemini"},
}
DEFAULT_PROVIDER = "anthropic"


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
             max_tokens: int = 8000, client=None) -> str:
    if provider == "anthropic":
        if client is None:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                     messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    if provider == "openai":
        r = requests.post("https://api.openai.com/v1/chat/completions",
                          headers={"Authorization": f"Bearer {api_key}"}, timeout=300,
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
