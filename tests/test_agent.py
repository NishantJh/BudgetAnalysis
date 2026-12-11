import json
from types import SimpleNamespace as NS
from unittest import mock

from budget import agent, commentary


def test_toolbox_datasets(tmp_path):
    (tmp_path / "parsed").mkdir()
    (tmp_path / "parsed" / "2025.json").write_text(json.dumps({"items": {"a": 1}, "gdp": 2}))
    tb = agent.Toolbox([tmp_path])
    assert "2025.json" in tb.run("list_datasets", {})
    assert json.loads(tb.run("get_dataset", {"name": "2025.json", "key": "gdp"})) == 2
    assert "not stored" in tb.run("get_dataset", {"name": "2019_exp.json"})
    assert tb.missing == ["2019_exp.json"] and tb.used == ["2025.json"]
    assert tb.run("get_dataset", {"name": "../x"}) == "bad name"
    assert "unavailable" in tb.run("web_search", {"query": "q"})


def test_search_tavily_collects_sources():
    tb = agent.Toolbox([], provider="compat", search_keys={"tavily": "t"})
    r = mock.Mock(); r.json.return_value = {"results": [{"title": "T", "url": "http://u", "content": "c"}]}
    with mock.patch("budget.agent.requests.post", return_value=r):
        assert "http://u" in tb.run("web_search", {"query": "q"})
    assert tb.sources == [{"title": "T", "url": "http://u"}]


def _resp(m, fr="stop"):
    r = mock.Mock(); r.status_code = 200; r.json.return_value = {"choices": [{"message": m, "finish_reason": fr}]}
    return r


def test_openai_tool_loop(tmp_path):
    (tmp_path / "parsed").mkdir(); (tmp_path / "parsed" / "2024.json").write_text("{}")
    tb = agent.Toolbox([tmp_path], provider="openai")
    call = {"role": "assistant", "content": None,
            "tool_calls": [{"id": "1", "function": {"name": "get_dataset", "arguments": json.dumps({"name": "2024.json"})}}]}
    with mock.patch("budget.agent.requests.post", side_effect=[_resp(call), _resp({"content": "done"})]) as p:
        assert agent.complete("openai", "k", "m", "s", "p", tb) == "done"
    assert p.call_args[1]["json"]["messages"][-1]["role"] == "tool" and tb.used == ["2024.json"]


def test_generate_falls_back_when_tools_fail():
    tb = agent.Toolbox([], provider="openai")
    with mock.patch("budget.agent.complete", side_effect=RuntimeError("no tools")), \
         mock.patch("budget.llm.complete", return_value='{"executive_summary": "x"}'):
        out = commentary.generate(2025, {"items": {}, "missing": []}, "k", provider="openai", tools=tb)
    assert out["sections"] == {"executive_summary": "x"} and "Tool use unavailable" in out["warnings"][0]


def test_anthropic_loop():
    tb = agent.Toolbox([], provider="anthropic")
    use = NS(type="tool_use", id="i", name="list_datasets", input={})
    m1 = NS(content=[use], stop_reason="tool_use")
    m2 = NS(content=[NS(type="text", text="ok")], stop_reason="end_turn")
    cl = mock.Mock(); cl.messages.create.side_effect = [m1, m2]
    assert agent.complete("anthropic", "k", "m", "s", "p", tb, client=cl) == "ok"
    assert any(t.get("type") == "web_search_20250305" for t in cl.messages.create.call_args_list[0][1]["tools"])
