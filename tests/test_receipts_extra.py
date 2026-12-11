from pathlib import Path

from budget import receipts_extra as R

FX = Path(__file__).parent / "fixtures"


def L(n):
    return (FX / n).read_text().splitlines()


def test_taxlines_cess():
    t = {x["label"]: x for x in R.parse_taxlines(L("rcpt_taxlines_2026.txt"))}
    g = t["GST Compensation Cess"]
    assert (g["actual"], g["be"], g["re"], g["be_next"]) == (150569.84, 167110.0, 88000.0, 0.0)
    assert t["Health Security se National Security Cess"]["be_next"] == 14000.0
    assert any("Surcharge" in k for k in t) and "Cess on Crude Oil" in t


def test_annex2_and_states():
    a = R.parse_annex2(L("rcpt_annex2_2026.txt"))
    assert a["years"][-1] == 2026 and a["rows"]["states_share"][-1] == 1526255
    s = R.parse_states(L("rcpt_annex4_2026.txt"))
    assert len(s["states"]) == 28 and s["total"]["gross"] == 1526254.58
    assert next(x for x in s["states"] if x["state"] == "Bihar")["share"] == 9.948


def test_unrealised_arrears():
    u = R.parse_unrealised(L("rcpt_annex5_2026.txt"))
    assert u["total"] == 3839728.53 and u["disputed"] == 1788847.64
    assert R.parse_arrears(L("rcpt_annex6_2026.txt"))["total"] == 416158.66


def test_annex14():
    r = R.parse_redemptions(L("annex14_2026.txt"))
    assert len(r["rows"]) == 12 and r["totals"]["total_repayments"] == 802990.21
    assert round(sum(x["amount"] for x in r["rows"]), 2) == 552990.21
    assert sum(1 for x in r["rows"] if x["special"]) == 1
    assert R.schedule_by_month(r["rows"])[0][0] == "Apr 2026"


def test_expprofile_extras():
    from budget import expprofile_extra as X
    v = X.parse_variations(L("ep_stmt2a_2026.txt"))
    assert v["total"]["change"] == -100503 and len(v["rows"]) == 13
    assert any(r["label"] == "Grants to Oil Marketing Companies" for r in v["rows"])
    v2 = X.parse_variations(L("ep_stmt2b_2026.txt"))
    assert v2["total"]["change"] == 382473 and v2["rows"][0]["change"] == 131344
    t = X.parse_transfers(L("ep_stmt18_2026.txt"))
    assert t["total"]["be_next"] == 1094513.94 and t["css"]["be_next"] == 520333.39
    e = X.parse_ebr((FX / "ep_stmt27_2026.txt").read_text())
    assert e["outstanding"]["be_next"] == 130878.6 and e["repayments_be_next"] == 6990
