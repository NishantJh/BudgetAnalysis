import pytest
from unittest import mock

from budget import llm


def test_detect_order():
    assert llm.detect(lambda n: {"OPENAI_API_KEY": "o", "GEMINI_API_KEY": "g"}.get(n, "")) == ("openai", "o")
    assert llm.detect(lambda n: "") == ("anthropic", "")
    assert llm.detect(lambda n: {"ANTHROPIC_API_KEY": "a", "OPENAI_API_KEY": "o"}.get(n, ""))[0] == "anthropic"


def _resp(j):
    r = mock.Mock(); r.json.return_value = j; r.status_code = 200
    return r


def test_openai():
    with mock.patch("budget.llm.requests.post", return_value=_resp({"choices": [{"message": {"content": "hi"}}]})):
        assert llm.complete("openai", "k", "m", "s", "p") == "hi"


def test_gemini():
    j = {"candidates": [{"content": {"parts": [{"text": "a"}, {"text": "b"}]}}]}
    with mock.patch("budget.llm.requests.post", return_value=_resp(j)) as post:
        assert llm.complete("gemini", "k", "gemini-x", "s", "p") == "ab"
        assert "gemini-x:generateContent" in post.call_args[0][0]


def test_compat():
    with mock.patch("budget.llm.requests.post", return_value=_resp({"choices": [{"message": {"content": "ok"}}]})) as post:
        assert llm.complete("compat", "k", "m", "s", "p", base_url="https://x.ai/v2/") == "ok"
        assert post.call_args[0][0] == "https://x.ai/v2/chat/completions"
    with pytest.raises(ValueError):
        llm.complete("compat", "k", "m", "s", "p")


def test_compat_sends_max_tokens_and_shows_error_body():
    with mock.patch("budget.llm.requests.post", return_value=_resp({"choices": [{"message": {"content": "ok"}}]})) as post:
        llm.complete("compat", "k", "m", "s", "p", base_url="https://x.ai/v2")
        assert post.call_args.kwargs["json"]["max_tokens"] == 16000
    bad = mock.Mock(status_code=400, url="https://x.ai/v2/chat/completions", text='{"error":{"message":"bad max_tokens"}}')
    with mock.patch("budget.llm.requests.post", return_value=bad):
        with pytest.raises(RuntimeError, match="bad max_tokens"):
            llm.complete("compat", "k", "m", "s", "p", base_url="https://x.ai/v2")


def test_list_models():
    ok = mock.Mock(status_code=200); ok.json.return_value = {"data": [{"id": "b"}, {"id": "a"}]}
    with mock.patch("budget.llm.requests.get", return_value=ok) as g:
        assert llm.list_models("compat", "k", "https://x.ai/v2/") == ["a", "b"]
        assert g.call_args[0][0] == "https://x.ai/v2/models"
    gm = mock.Mock(status_code=200)
    gm.json.return_value = {"models": [{"name": "models/g1", "supportedGenerationMethods": ["generateContent"]},
                                       {"name": "models/e1", "supportedGenerationMethods": ["embedContent"]}]}
    with mock.patch("budget.llm.requests.get", return_value=gm):
        assert llm.list_models("gemini", "k") == ["g1"]
    with mock.patch("budget.llm.requests.get", side_effect=OSError):
        assert llm.list_models("openai", "k") == []


def test_compat_blank_model():
    with pytest.raises(ValueError, match="OPENAI_COMPAT_MODEL"):
        llm.complete("compat", "k", "", "s", "p", base_url="https://x.ai/v2")


def test_compat_retries_lower_on_max_tokens_400():
    bad = mock.Mock(status_code=400, url="u", text="max_tokens too large")
    ok = _resp({"choices": [{"message": {"content": "ok"}}]})
    with mock.patch("budget.llm.requests.post", side_effect=[bad, ok]) as post:
        assert llm.complete("compat", "k", "m", "s", "p", base_url="https://x.ai/v2") == "ok"
        assert post.call_args.kwargs["json"]["max_tokens"] == 4096
