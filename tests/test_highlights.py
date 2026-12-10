from budget import highlights

SP = """1. Intro paragraph that is long enough to matter for the speech here and more words follow okay.
2. I propose to launch the National Mission for Widgets with an outlay of Rs 5,000 crore over five years for farmers.
3. The fiscal deficit is estimated at 4.4 percent of GDP, with gross market borrowing of Rs 14 lakh crore planned.
4. Now I present my proposals on Direct Taxes. Speaker Sir this is a header paragraph okay.
5. I propose to reduce TCS rate on remittances from 5 percent to 2 percent for taxpayers abroad.
6. I shall now take up proposals related to Customs and Central Excise duties simplification here.
7. I propose to exempt basic customs duty on import of solar glass inputs from 7.5 percent to nil.
40. table junk row that should be dropped
"""


def test_extract():
    h = highlights.extract(SP)
    assert any("Widgets" in x["text"] for x in h["announcements"])
    assert any("TCS" in x["text"] for x in h["direct_tax"])
    assert any("customs duty" in x["text"] for x in h["indirect_tax"])
    assert any("fiscal deficit" in x["text"] for x in h["fiscal"])
    assert not any("junk" in x["text"] for v in h.values() for x in v)
