from budget.auth import role


def test_roles():
    assert role("Me@x.com", "me@x.com", ["a@x.com"]) == "owner"
    assert role("a@x.com", "me@x.com", "a@x.com, b@x.com") == "user"
    assert role("c@x.com", "me@x.com", ["a@x.com"]) == "denied"
    assert role(None, "me@x.com", ["a@x.com"]) == "denied"
    assert role("a@x.com", "", "") == "denied"
