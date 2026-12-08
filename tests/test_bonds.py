import json

import pandas as pd

from budget.bonds import load_patterns, run, scan_lines


def test_scan_lines_categories():
    pats = load_patterns()
    lines = [
        "Issue of Sovereign Green Bonds 16,000 20,000",
        "Back-to-back loan to States in lieu of GST compensation 110,000 0",
        "Special securities issued to FCI 50,000",
        "Unrelated line 1 2",
    ]
    hits = scan_lines(lines, pats, "receipt", "p3")
    cats = [h["categories"] for h in hits]
    assert cats == [["sovereign_green_bonds"], ["gst_compensation"], ["special_securities"]]
    assert hits[1]["numbers"][-2:] == ["110,000", "0"]
    assert len(hits[0]["context"]) == 2


def test_run_xlsx(tmp_path):
    raw = tmp_path / "raw" / "2025"
    raw.mkdir(parents=True)
    pd.DataFrame([["Oil bonds interest", 10, 12], ["Other", 1, 2]]).to_excel(
        raw / "liab.xlsx", header=False, index=False)
    out = json.loads(run(2025, tmp_path).read_text())
    assert out["summary"]["oil_bonds"]["docs"] == ["liab"]
    assert out["summary"]["sgb"]["hits"] == 0
