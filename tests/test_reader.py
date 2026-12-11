from budget import highlights, sectors

SP = """1. Intro paragraph that is long enough to matter for the speech here and more words follow okay.
2. I propose to launch a nuclear power mission with an outlay of Rs 5,000 crore to boost renewable power and solar capacity.
3. The fiscal deficit is estimated at 4.4 percent of GDP and the debt-to-GDP ratio is 55.6 percent of GDP in BE.
4. Now I present my proposals on Direct Taxes. Speaker Sir this is a header paragraph okay.
5. I propose to raise the STT on Futures to 0.05 percent from 0.02 percent for derivative traders.
6. I propose that taxpayers with income up to Rs 12 lakh get a rebate under the new tax regime this year.
7. I shall now take up proposals related to Customs and Central Excise duties simplification here.
8. I propose to exempt basic customs duty on import of solar glass inputs from 7.5 percent to nil.
9. I propose to increase the basic customs duty on imported flat panel displays from 10 percent to 20 percent.
"""


def test_extras():
    e = highlights.reader_extras(SP)
    assert any("STT" in x["text"] for x in e["capital_markets"])
    assert any("rebate" in x["text"] for x in e["personal_tax"])
    assert any("solar glass" in x["text"] for x in e["cheaper"])
    assert any("flat panel" in x["text"] for x in e["costlier"])
    assert highlights.debt_gdp(SP) == {"fiscal_deficit_pct_gdp": 4.4, "debt_gdp_pct": 55.6}


def test_sectors():
    s = sectors.signals(SP)
    assert any(x["sector"].startswith(("Power", "Renewables")) for x in s)
