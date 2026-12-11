"""Export parsed Budget data to a formatted .xlsx (blue theme, Calibri)."""
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
COLS = [("actual", "Actual"), ("be", "BE"), ("re", "RE"), ("be_next", "BE (next)")]
NAVY, MID, LIGHT = "1F3864", "2E75B6", "DDEBF7"
HDR = Font(name="Calibri", size=12, bold=True, color="FFFFFF")
BODY = Font(name="Calibri", size=12)
THIN = Side(style="thin", color="9DC3E6")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
NUMFMT = '#,##0;(#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'


def _fy(y):
    return f"FY{(y + 1) % 100:02d}"


def label(key: str) -> str:
    return key.replace("_", " ").title()


def _header(ws, row, titles, fill=NAVY):
    for i, t in enumerate(titles, 1):
        c = ws.cell(row=row, column=i, value=t)
        c.font, c.border = HDR, BOX
        c.fill = PatternFill("solid", fgColor=fill)
        c.alignment = Alignment(horizontal="center" if i > 1 else "left", vertical="center", wrap_text=True)


def _title(ws, text, sub):
    ws["A1"] = text
    ws["A1"].font = Font(name="Calibri", size=16, bold=True, color=NAVY)
    ws["A2"] = sub
    ws["A2"].font = Font(name="Calibri", size=12, italic=True, color=MID)
    ws.sheet_view.showGridLines = False


def _body(ws, r, c, v, fmt=None, bold=False, band=False):
    cell = ws.cell(row=r, column=c, value=v)
    cell.font = Font(name="Calibri", size=12, bold=bold)
    cell.border = BOX
    if fmt:
        cell.number_format = fmt
        cell.alignment = Alignment(horizontal="right")
    if band:
        cell.fill = PatternFill("solid", fgColor=LIGHT)
    return cell


def _widths(ws, first=44, rest=16, n=8):
    ws.column_dimensions["A"].width = first
    for i in range(2, n + 1):
        ws.column_dimensions[get_column_letter(i)].width = rest


def add_year_sheet(wb, year: int, data: dict, unit: str):
    ws = wb.create_sheet(_fy(year))
    _title(ws, f"Budget at a Glance, {_fy(year)}", unit)
    _header(ws, 4, ["Item"] + [t for _, t in COLS])
    for r, (key, vals) in enumerate(data["items"].items(), 5):
        band = r % 2 == 0
        _body(ws, r, 1, label(key), band=band)
        for c, (k, _) in enumerate(COLS, 2):
            _body(ws, r, c, vals.get(k), NUMFMT, band=band)
    if data.get("missing"):
        ws.cell(row=6 + len(data["items"]), column=1,
                value="Not found in source: " + ", ".join(label(m) for m in data["missing"])).font = Font(name="Calibri", size=11, italic=True)
    ws.freeze_panes = "B5"
    _widths(ws, n=5)


def add_comparison(wb, parsed: dict, col: str, unit: str):
    """Items x years for one column (e.g. BE), with YoY % growth as live formulas."""
    years = sorted(parsed)
    ws = wb.create_sheet("Comparison", 1)
    title = dict(COLS)[col]
    _title(ws, f"Multi-year comparison ({title})", unit)
    n = len(years)
    _header(ws, 4, ["Item"] + [_fy(y) for y in years] + [f"YoY {y}" for y in years[1:]])
    keys = list(dict.fromkeys(k for y in years for k in parsed[y]["items"]))
    for r, key in enumerate(keys, 5):
        band = r % 2 == 0
        _body(ws, r, 1, label(key), band=band)
        for c, y in enumerate(years, 2):
            _body(ws, r, c, parsed[y]["items"].get(key, {}).get(col), NUMFMT, band=band)
        for j in range(1, n):
            prev, cur = get_column_letter(1 + j), get_column_letter(2 + j)
            _body(ws, r, 1 + n + j, f'=IF(OR({prev}{r}="",{prev}{r}=0,{cur}{r}=""),"",{cur}{r}/{prev}{r}-1)', PCT, band=band)
    ws.freeze_panes = "B5"
    _widths(ws, n=2 * n)


def add_vs_prev(wb, parsed: dict, unit: str):
    """For each year Y's file: Current BE (be_next) vs Prev BE (be) and Prev RE (re).
    Info column: Actual of Y-2 (actual). One BAG file holds all four columns."""
    years = sorted(parsed)
    ws = wb.create_sheet("BE vs Prev BE-RE", 2)
    _title(ws, "Current BE vs previous year's BE and RE", unit)
    keys = list(dict.fromkeys(k for y in years for k in parsed[y]["items"]))
    _header(ws, 5, ["Item"])
    for i, y in enumerate(years):
        c0 = 2 + i * 6
        ws.merge_cells(start_row=4, start_column=c0, end_row=4, end_column=c0 + 5)
        t = ws.cell(row=4, column=c0, value=f"{_fy(y)} vs {_fy(y - 1)}")
        t.font, t.fill = HDR, PatternFill("solid", fgColor=MID)
        t.alignment = Alignment(horizontal="center")
        for j, h in enumerate([f"Actual {_fy(y - 2)} (info)", "Prev BE", "Prev RE", "Current BE", "vs Prev BE %", "vs Prev RE %"]):
            c = ws.cell(row=5, column=c0 + j, value=h)
            c.font, c.border = HDR, BOX
            c.fill = PatternFill("solid", fgColor=NAVY)
            c.alignment = Alignment(horizontal="center", wrap_text=True)
        for r, key in enumerate(keys, 6):
            band = r % 2 == 0
            v = parsed[y]["items"].get(key, {})
            _body(ws, r, 1, label(key), band=band)
            for j, k in enumerate(("actual", "be", "re", "be_next")):
                _body(ws, r, c0 + j, v.get(k), NUMFMT, band=band)
            cur = f"{get_column_letter(c0 + 3)}{r}"
            for j, base in ((4, c0 + 1), (5, c0 + 2)):
                b = f"{get_column_letter(base)}{r}"
                _body(ws, r, c0 + j, f'=IF(OR({b}="",{b}=0,{cur}=""),"",{cur}/{b}-1)', PCT, band=band)
    ws.freeze_panes = "B6"
    _widths(ws, n=1 + 6 * len(years))


def add_gdp_share(wb, parsed: dict):
    """Each year's BAG items as % of nominal GDP (live formulas) with pp change vs prev RE and prev BE."""
    years = [y for y in sorted(parsed) if parsed[y]["items"].get("gdp", {}).get("be_next")]
    if not years:
        return
    ws = wb.create_sheet("% of GDP", 3)
    _title(ws, "Budget items as % of nominal GDP", "Percent of GDP; pp = percentage points. Year-to-year comparisons use this sheet.")
    keys = [k for k in dict.fromkeys(k for y in years for k in parsed[y]["items"]) if k != "gdp"]
    for i, y in enumerate(years):
        c0 = 2 + i * 6
        ws.merge_cells(start_row=4, start_column=c0, end_row=4, end_column=c0 + 5)
        t = ws.cell(row=4, column=c0, value=f"{_fy(y)} vs {_fy(y - 1)}")
        t.font, t.fill = HDR, PatternFill("solid", fgColor=MID)
        t.alignment = Alignment(horizontal="center")
        for j, h in enumerate([f"Actual {_fy(y - 2)}", "Prev BE", "Prev RE", "Current BE", "vs Prev BE (pp)", "vs Prev RE (pp)"]):
            c = ws.cell(row=5, column=c0 + j, value=h)
            c.font, c.border = HDR, BOX
            c.fill = PatternFill("solid", fgColor=NAVY)
            c.alignment = Alignment(horizontal="center", wrap_text=True)
        g = parsed[y]["items"]["gdp"]
        for r, key in enumerate(keys, 6):
            band = r % 2 == 0
            v = parsed[y]["items"].get(key, {})
            _body(ws, r, 1, label(key), band=band)
            for j, k in enumerate(("actual", "be", "re", "be_next")):
                x = None if v.get(k) is None or not g.get(k) else v[k] / g[k] * 100
                _body(ws, r, c0 + j, x, "0.00", band=band)
            cur = f"{get_column_letter(c0 + 3)}{r}"
            for j, base in ((4, c0 + 1), (5, c0 + 2)):
                b = f"{get_column_letter(base)}{r}"
                _body(ws, r, c0 + j, f'=IF(OR({b}="",{cur}=""),"",{cur}-{b})', "+0.00;-0.00;0.00", band=band)
    ws.freeze_panes = "B6"
    _widths(ws, n=1 + 6 * len(years))


def build_workbook(parsed: dict, col: str = "be_next", unit: str = "Rs crore (as published)") -> Workbook:
    """parsed: {year: {"items": {...}, "missing": [...]}}"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Cover"
    _title(ws, "Union Budget Analysis", "Source: indiabudget.gov.in, Budget at a Glance")
    ws["A4"] = "Years covered"
    ws["B4"] = ", ".join(_fy(y) for y in sorted(parsed))
    ws["A5"] = "Figures"
    ws["B5"] = unit
    for a in ("A4", "A5"):
        ws[a].font = Font(name="Calibri", size=12, bold=True, color=NAVY)
    for b in ("B4", "B5"):
        ws[b].font = BODY
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 60
    add_comparison(wb, parsed, col, unit)
    add_vs_prev(wb, parsed, unit)
    add_gdp_share(wb, parsed)
    for y in sorted(parsed, reverse=True):
        add_year_sheet(wb, y, parsed[y], unit)
    return wb


def export(years: list[int], out: Path | None = None, parsed_dir: Path | None = None, col: str = "be_next") -> Path:
    d = parsed_dir or ROOT / "data" / "parsed"
    parsed = {y: json.loads((d / f"{y}.json").read_text()) for y in years}
    out = out or ROOT / "data" / "out" / f"budget_{min(years)}-{max(years)}.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    build_workbook(parsed, col).save(out)
    return out


if __name__ == "__main__":
    print(export([int(a) for a in sys.argv[1:]]))
