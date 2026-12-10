from openpyxl import load_workbook

from budget.excel import build_workbook, export


def _p(y, v):
    return {"items": {"fiscal_deficit": {"actual": v - 1, "be": v, "re": v, "be_next": v + 10}}, "missing": ["gross_borrowing"]}


def test_workbook(tmp_path):
    parsed = {2024: _p(2024, 100.0), 2025: _p(2025, 120.0)}
    wb = build_workbook(parsed)
    assert wb.sheetnames == ["Cover", "Comparison", "BE vs Prev BE-RE", "FY2025-26", "FY2024-25"]
    ws = wb["Comparison"]
    assert ws["B5"].value == 110.0 and ws["D5"].value.startswith("=IF(")
    assert ws["A5"].font.name == "Calibri"
    assert ws["A4"].fill.fgColor.rgb.endswith("1F3864")
    assert ws.freeze_panes == "B5"


def test_export(tmp_path):
    import json
    for y in (2024, 2025):
        (tmp_path / f"{y}.json").write_text(json.dumps(_p(y, 5.0)))
    out = export([2024, 2025], tmp_path / "x.xlsx", tmp_path)
    assert load_workbook(out)["FY2024-25"]["B5"].value == 4


def test_vs_prev():
    ws = build_workbook({2024: _p(2024, 100.0), 2025: _p(2025, 120.0)})["BE vs Prev BE-RE"]
    # first year block: actual, prev BE, prev RE, current BE (be_next)
    assert ws["B6"].value == 99.0 and ws["C6"].value == 100.0 and ws["D6"].value == 100.0 and ws["E6"].value == 110.0
    assert "E6/C6" in ws["F6"].value and "E6/D6" in ws["G6"].value
    assert "FY2022-23" in ws["B5"].value
