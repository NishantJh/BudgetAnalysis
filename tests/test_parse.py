import json
from pathlib import Path

from budget.fetch import fetch_year, fy_label, urls
from budget.parse import parse_lines, to_num

ROOT = Path(__file__).resolve().parents[1]
ITEMS = json.loads((ROOT / "configs/bag_items.json").read_text())["items"]


def test_to_num():
    assert to_num("1,23,456.7") == 123456.7
    assert to_num("(1,500)") == -1500


def test_parse_lines():
    lines = [
        "1 Revenue Receipts 2,000,000 2,500,000 2,600,000 2,900,000",
        "Fiscal Deficit 1,500,000 1,600,000 1,550,000 1,490,000",
        "Header with no numbers",
    ]
    out = parse_lines(lines, ITEMS)
    assert out["revenue_receipts"]["be"] == 2500000
    assert out["fiscal_deficit"] == {"actual": 1500000, "be": 1600000, "re": 1550000, "be_next": 1490000}
    assert "primary_deficit" not in out


def test_urls_and_cache(tmp_path):
    assert fy_label(2023) == "2023-24"
    cfg = json.loads((ROOT / "configs/sources.json").read_text())
    assert "/budget2023-24/" in urls(2023, 2025, cfg)["bag"]
    assert "/budget20" not in urls(2025, 2025, cfg)["bag"]

    class R:
        content = b"%PDF"
        def raise_for_status(self): pass

    class S:
        n = 0
        def get(self, u, timeout):
            S.n += 1
            return R()

    fetch_year(2025, 2025, tmp_path, only=["bag"], session=S())
    fetch_year(2025, 2025, tmp_path, only=["bag"], session=S())
    assert S.n == 1


def test_fy_label_2025():
    assert fy_label(2025) == "2025-26"  # budget of 1 Feb 2025 -> FY2025-26


def test_xlsx_preferred_and_pdf_fallback(tmp_path):
    import pandas as pd
    from budget.parse import parse_year
    cfg = json.loads((ROOT / "configs/sources.json").read_text())

    class R:
        content = b"%PDF"
        def raise_for_status(self): pass

    class S:
        def get(self, u, timeout):
            if u.endswith(".xlsx"):
                raise RuntimeError("404")
            return R()

    import budget.fetch as f
    orig = f.CFG
    cfg["xlsx"] = {"bag": "/doc/bag.xlsx"}
    c = tmp_path / "s.json"; c.write_text(json.dumps(cfg)); f.CFG = c
    try:
        out = f.fetch_year(2025, 2025, tmp_path / "raw", only=["bag"], session=S())
    finally:
        f.CFG = orig
    assert out["bag"].suffix == ".pdf"  # xlsx missing -> PDF fallback

    d = tmp_path / "raw2" / "2025"; d.mkdir(parents=True)
    pd.DataFrame([["Fiscal Deficit", 1, 2, 3, 4]]).to_excel(d / "bag.xlsx", header=False, index=False)
    p = parse_year(2025, tmp_path / "raw2", tmp_path / "out")
    r = json.loads(p.read_text())
    assert r["source"] == "xlsx" and r["items"]["fiscal_deficit"]["be"] == 2

def test_bilingual_wrapped_rows():
    lines = [
        "1. \u0930\u093e\u091c\u0938\u094d\u0935 1. Revenue Receipts 3036619 3420409 3342323 3533150",
        "2. Tax Revenue (Net to",
        "1 Centre) 1",
        "2500039 2837409 2674661 2866922",
        "7. 7. Borrowings and Other 1574431 1568936 1558492 1695768",
        "Liabilities 2",
        "10. 10. On Revenue 3600914 3944255 3869087 4125494",
        "Account",
    ]
    out = parse_lines(lines, ITEMS)
    assert out["revenue_receipts"]["be"] == 3420409
    assert out["tax_revenue_net"]["actual"] == 2500039
    assert out["borrowings_other_liabilities"]["be_next"] == 1695768
    assert out["revenue_expenditure"]["be"] == 3944255
