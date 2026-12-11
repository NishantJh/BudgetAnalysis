import io
import json
from types import SimpleNamespace

from docx import Document

from budget import commentary, metrics, pipeline, report

ITEMS = {k: {"actual": 900.0, "be": 1000.0, "re": 1100.0, "be_next": 1200.0} for k in
         ["fiscal_deficit", "revenue_deficit", "primary_deficit", "tax_revenue_net", "non_tax_revenue",
          "revenue_receipts", "capital_receipts", "total_receipts", "revenue_expenditure",
          "capital_expenditure", "interest_payments", "total_expenditure", "borrowings_other_liabilities"]}
PARSED = {"items": ITEMS, "missing": ["disinvestment"], "year": 2025}


class FakeClient:
    def __init__(self):
        self.last = None
        self.messages = self

    def create(self, **kw):
        self.last = kw
        body = json.dumps({"executive_summary": "- FD 1,200 up 20.0%", "income_tax": "No change 99999",
                           "bogus": "x"})
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="```json\n" + body + "\n```")])


def test_metrics():
    r = metrics.rows(PARSED, ["fiscal_deficit"])[0]
    assert round(r["vs_be"], 3) == 0.2 and round(r["vs_re"], 3) == round(1200 / 1100 - 1, 3)
    assert metrics.ratios(PARSED)["capex_share_of_expenditure_cur_be"] == 1.0


def test_commentary_fake():
    c = FakeClient()
    out = commentary.generate(2025, PARSED, "k", market={"Nifty": 25000}, client=c)
    assert set(out["sections"]) == {"executive_summary", "income_tax"}
    assert any("99999" in w for w in out["warnings"]) and not any("1,200" in w for w in out["warnings"])
    assert "Nifty" in c.last["messages"][0]["content"]


def test_report_docx():
    com = {"sections": {"executive_summary": "- one\n- two", "market_view": "View"}, "warnings": []}
    doc = report.build(2025, PARSED, com, {2024: PARSED, 2025: PARSED}, {"Nifty": 25000})
    d = Document(io.BytesIO(report.to_bytes(doc)))
    assert d.styles["Normal"].font.name == "Georgia" and d.styles["Normal"].font.size.pt == 10
    heads = [p.text for p in d.paragraphs if p.style.name == "Heading 1"]
    assert "Executive summary" in heads and "Market view" in heads
    assert len(d.tables) >= 5 and len(d.inline_shapes) >= 3


def test_pipeline_no_key(tmp_path):
    (tmp_path / "parsed").mkdir()
    for y in (2024, 2025):
        (tmp_path / "parsed" / f"{y}.json").write_text(json.dumps(PARSED))
    out = pipeline.run(2025, [2024], None, data=tmp_path)
    assert out["docx"][:2] == b"PK" and out["xlsx"][:2] == b"PK"


def test_app_loads():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(__import__("pathlib").Path(__file__).parents[1] / "app.py")).run(timeout=30)
    assert not at.exception


def test_commentary_bullets():
    from docx import Document
    from budget import report, report_market as rm
    assert rm.sentences("Capex is up vs. RE. Interest rises 10.2%. It matters.") == ["Capex is up vs. RE.", "Interest rises 10.2%.", "It matters."]
    d = Document()
    report.add_text(d, "Deficit narrows. Capex rises.\nQ: Credible?\nA: Yes. Mostly.")
    assert all(p.style.name == "List Bullet" for p in d.paragraphs) and len(d.paragraphs) == 5
