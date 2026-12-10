from budget import series


def P(a, be, re, nxt):
    return {"items": {"x": {"actual": a, "be": be, "re": re, "be_next": nxt}}}


def test_build_priority():
    by = {2024: P(100, 110, 112, 120), 2025: P(115, 125, 127, 140)}
    s = series.build(by, "x")
    assert s[2022] == (100, "A") and s[2023] == (115, "A") and s[2024] == (127, "RE") and s[2025] == (140, "BE")


def test_outlier_dropped():
    by = {2024: P(100, 110, 112, 120), 2025: P(50, 125, 127, 140)}  # actual 50 is a parse slip
    assert series.build(by, "x")[2023] == (112, "RE")


def test_ratio_cagr():
    by = {2024: P(100, 110, 112, 120), 2025: P(115, 125, 127, 140)}
    assert round(series.cagr(series.build(by, "x"), 3), 4) == round((140 / 100) ** (1 / 3) - 1, 4)
    assert series.ratio(by, "x", "x")[2025] == (1.0, "BE")


def test_quality_drops_inconsistent():
    from budget import quality
    p = {"year": 2017, "items": {"revenue_expenditure": {"be": 5.0}, "capital_expenditure": {"be": 2.0},
                                 "total_expenditure": {"be": 20.0}, "revenue_receipts": {"be": 10.0}}}
    c, notes = quality.clean(p)
    assert "be" not in c["items"]["revenue_expenditure"] and notes
    assert "be" in p["items"]["revenue_expenditure"]  # original untouched
