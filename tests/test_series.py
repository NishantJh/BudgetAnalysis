from budget import series


def P(a, be, re, nxt):
    return {"items": {"x": {"actual": a, "be": be, "re": re, "be_next": nxt}}}


def test_build_priority():
    by = {2024: P(10, 20, 21, 30), 2025: P(11, 31, 32, 40)}
    s = series.build(by, "x")
    # FY2022 A from 2024; FY2023: file2025 actual=11 beats re 21; FY2024: re 32 beats be 31/30
    assert s[2022] == (10, "A") and s[2023] == (11, "A") and s[2024] == (32, "RE") and s[2025] == (40, "BE")


def test_ratio_cagr():
    by = {2024: P(10, 20, 21, 30), 2025: P(11, 31, 32, 40)}
    assert round(series.cagr(series.build(by, "x"), 3), 3) == round((40 / 10) ** (1 / 3) - 1, 3)
    assert series.ratio(by, "x", "x")[2025] == (1.0, "BE")


def test_quality_drops_inconsistent():
    from budget import quality
    p = {"year": 2017, "items": {"revenue_expenditure": {"be": 5.0}, "capital_expenditure": {"be": 2.0},
                                 "total_expenditure": {"be": 20.0}, "revenue_receipts": {"be": 10.0}}}
    c, notes = quality.clean(p)
    assert "be" not in c["items"]["revenue_expenditure"] and notes
    assert "be" in p["items"]["revenue_expenditure"]  # original untouched
