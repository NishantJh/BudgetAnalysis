from pathlib import Path

from budget import expprofile as E
from budget import receipts as R

FX = Path(__file__).parent / "fixtures"


def L(n):
    return (FX / n).read_text().splitlines()


def test_trends():
    t = R.parse_trends(L("rcpt_trends_2026.txt"))
    assert t["years"][0] == 2017 and t["years"][-1] == 2026 and t["kinds"][-1] == "BE"
    r = t["rows"]
    assert r["gross_market_borrowings"][-1] == 1970000 and r["fiscal_deficit"][-2] == 1558492
    assert r["repayments"][-1] == 796790 and r["switching"][-1] == 250000


def test_abstract():
    a = R.parse_abstract(L("rcpt_abstract_2026.txt"))
    assert a["gst"][3] == 1019020 and a["corporation_tax"][0] == 986766.59 and a["net_tax_revenue"][3] == 2866921.87


def test_ministries_and_schemes():
    d = E.parse_demands(L("stmt3_2026_part1.txt"))
    assert d[0]["demand"] == 1 and "Agriculture" in d[0]["name"] and d[0]["be_next"] == 130561.38
    s = E.parse_schemes(L("stmt4b_2026.txt"))
    kisan = next(x for x in s if "PM-Kisan" in x["name"])
    assert kisan["be_next"] == 63500.0
    css = E.parse_schemes(L("stmt4a_2026.txt"))
    assert any("Samagra Shiksha" in x["name"] and x["be_next"] == 42100.02 for x in css)


def test_subsidies():
    s = E.parse_subsidies(L("stmt7_subsidies_2026.txt"))
    assert s["majors"]["Food"]["be_next"] == 227629.0 and s["majors"]["Fertiliser"]["be"] == 167887.2
