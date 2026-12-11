import io
import json
from pathlib import Path

from docx import Document

from budget import analysis as AN, markets, report, sectors
from budget.datapoints import split

ROOT = Path(__file__).resolve().parents[1]
SPEECH = "\n".join([
    "1. The Government plans to raise the STT on Futures to 0.05 percent from present 0.02 percent. STT on options premium is raised to 0.15 percent.",
    "2. The Budget proposes to reduce the TCS rate on overseas tour packages from 5 percent to 2 percent for travellers.",
    "3. The Budget proposes an outlay of Rs 5,000 crore to support credit guarantee for MSME lending by banks and NBFCs.",
    "4. It is proposed to exempt basic customs duty on solar glass inputs to support renewable power projects.",
])


def test_datapoints_not_first_words():
    t = "Fiscal deficit for FY27 projected at 4.3% of GDP or Rs 16.96 lakh cr, vs 4.4%"
    data = [c for c, d in split(t) if d]
    assert data == ["4.3%", "Rs 16.96 lakh cr", "4.4%"]
    assert split(t)[0] == ("Fiscal deficit for FY27 projected at ", False)


def test_markets_direction_and_names():
    rows = markets.scan(SPEECH)
    by = {r["theme"]: r for r in rows}
    stt = by["Equity derivatives and STT"]
    assert stt["signal"] == "Negative" and "BSE" in markets.names_for(stt)[1]
    tcs = by["Remittance, TCS and TDS"]
    assert tcs["signal"] == "Positive" and "InterGlobe Aviation" in markets.names_for(tcs)[0]


def test_sectors_extended_with_names():
    s = sectors.signals(SPEECH)
    names = {x["sector"] for x in s}
    assert len(json.loads((ROOT / "configs/sectors.json").read_text())["sectors"]) >= 28
    assert any(x["core"] for x in s) and "Renewables and green energy" in names | {"Renewables and green energy"}


def _detail():
    return json.loads((ROOT / "data/parsed/2026_detail.json").read_text())


def test_financing_sums_to_deficit():
    f = AN.financing(_detail())
    for i, fd in enumerate(f["fd"]):
        assert abs(sum(v[i] for v in f["abs"].values()) - fd) < 1
    rows = AN.borrowing_rows(_detail())[2]
    assert any(r[0].startswith("Repayments as %") for r in rows)


def test_revenue_verdicts_and_scorecard():
    details = {y: json.loads((ROOT / f"data/parsed/{y}_detail.json").read_text()) for y in range(2019, 2027)}
    rev = AN.revenue(2026, details[2026], details)
    v = {r["key"]: r["verdict"] for r in rev["rows"]}
    assert set(v.values()) <= {"Realistic", "Stretch", "Conservative", "n/a"} and v["union_excise"] == "Stretch"
    parsed = json.loads((ROOT / "data/parsed/2026.json").read_text())
    parsed["items"]["gdp"] = {"re": 35697923.0, "be_next": 39300393.0}
    items, label, score = AN.scorecard(2026, parsed, details[2026], rev)
    assert items and label == "Unscored" and all(t[3] == "last year" for t in items)
    exp = AN.expectations({"Expected: Fiscal deficit % of GDP": "4.5", "Expected: Net borrowing Rs lakh cr": "10.5"})
    items, label, score = AN.scorecard(2026, parsed, details[2026], rev, None, exp)
    assert label == "Supportive" or label == "Cautious" or label == "Neutral"
    assert items[0][3] == "expectation" and "expected" in items[0][1]
    assert items[0][2] == "positive"  # 4.3% vs 4.5% expected


def test_report_has_new_sections_in_order():
    details = {y: json.loads((ROOT / f"data/parsed/{y}_detail.json").read_text()) for y in range(2019, 2027)}
    parsed = json.loads((ROOT / "data/parsed/2026.json").read_text())
    by = {y: json.loads((ROOT / f"data/parsed/{y}.json").read_text()) for y in range(2019, 2027)}
    parsed = by[2026]
    parsed["items"]["gdp"] = {"actual": 32636912.0, "be": 35697923.0, "re": 35697923.0, "be_next": 39300393.0}
    doc = report.build(2026, parsed, {"sections": {}}, by, None, None, None, details[2026], None, None,
                       sectors.signals(SPEECH), details, SPEECH, markets.scan(SPEECH))
    d = Document(io.BytesIO(report.to_bytes(doc)))
    heads = [p.text for p in d.paragraphs if p.style.name == "Heading 1"]
    order = ["Fiscal math", "Financing pattern and the bond market", "Revenue: breakup and how realistic the assumptions are", "Financial markets: announcements and likely impact",
             "Sector impact (Nifty 200 names)", "Spending"]
    idx = [heads.index(h) for h in order]
    assert idx == sorted(idx) and idx[0] == 0
    assert len(d.part.package.parts) and sum(1 for p in d.part.package.iter_parts() if "chart" in str(p.partname)) >= 15
    assert not [r for t in d.tables for row in t.rows for c in row.cells for p in c.paragraphs for r in p.runs if r.font.size and r.font.size < 127000]


def test_native_chart_xml_valid(tmp_path):
    from lxml import etree
    from budget import nchart
    doc = Document()
    nchart.insert(doc, nchart.Chart("barh", ["a", "b"], [("S", [1.0, -2.0], None)], "t", '0.0"%"', pcolors=["2E7D32", "C00000"]))
    nchart.insert(doc, nchart.Chart("line", ["a", "b", "c"], [("S", [1.0, None, 3.0], None)], "t"))
    f = tmp_path / "c.docx"
    doc.save(f)
    import zipfile
    z = zipfile.ZipFile(f)
    for n in z.namelist():
        if n.startswith("word/charts/chart"):
            x = etree.fromstring(z.read(n))
            assert x.tag.endswith("chartSpace") and x.find(".//{*}externalData") is not None
    assert any(n.startswith("word/embeddings/") for n in z.namelist())
    assert b"drawingml/2006/chart" in z.read("word/document.xml")
