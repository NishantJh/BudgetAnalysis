from datetime import date
from budget import autofetch


def test_budget_year():
    assert autofetch.budget_year(date(2027, 2, 1)) == 2027
    assert autofetch.budget_year(date(2027, 1, 31)) == 2026
    assert autofetch.budget_year(date(2026, 12, 11)) == 2026


def test_get_falls_through(monkeypatch):
    monkeypatch.setattr(autofetch, "STRATEGIES",
                        (("a", lambda u: None), ("b", lambda u: b"x" * 5000)))
    assert autofetch.get("u") == (b"x" * 5000, "b")


def test_get_none(monkeypatch):
    monkeypatch.setattr(autofetch, "STRATEGIES", (("a", lambda u: None),))
    assert autofetch.get("u") is None
