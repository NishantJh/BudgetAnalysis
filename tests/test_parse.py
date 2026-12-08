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
