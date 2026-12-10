"""Build the Word report: Calibri 12, blue theme."""
import io

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from . import charts
from .metrics import SECTIONS, fy, rows

NAVY, MID = RGBColor(0x1F, 0x38, 0x64), RGBColor(0x2E, 0x75, 0xB6)
TITLES = [
    ("executive_summary", "Executive summary"), ("fiscal_math", "Fiscal math"),
    ("borrowing", "Borrowing and bond market"), ("receipts", "Receipts"),
    ("spending", "Spending"), ("income_tax", "Personal income tax changes"),
    ("schemes", "Major schemes and announcements"), ("sector_impact", "Sector impact (Nifty)"),
    ("market_view", "Market view"),
]
TABLE_FOR = {"fiscal_math": "fiscal", "borrowing": "borrowing", "receipts": "receipts", "spending": "spending"}


def _font(style, size, bold=False, color=None):
    style.font.name = "Calibri"
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color


def _shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_)
    tcPr.append(shd)


def _num(v):
    return "n/a" if v is None else f"{v:,.0f}" if v >= 0 else f"({-v:,.0f})"


def _pct(v):
    return "n/a" if v is None else f"{v*100:.1f}%"


def add_table(doc, parsed, year, keys):
    rs = rows(parsed, keys)
    if not rs:
        return
    hdr = ["Item (Rs crore)", f"Actual {fy(year-2)}", f"BE {fy(year-1)}", f"RE {fy(year-1)}",
           f"BE {fy(year)}", "vs prev BE", "vs prev RE"]
    t = doc.add_table(rows=1, cols=len(hdr))
    t.style, t.alignment = "Table Grid", WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(hdr):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(10); r.font.color.rgb = RGBColor(255, 255, 255)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        _shade(c, "1F3864")
    for n, r_ in enumerate(rs):
        cells = t.add_row().cells
        vals = [r_["label"], _num(r_["actual"]), _num(r_["prev_be"]), _num(r_["prev_re"]),
                _num(r_["cur_be"]), _pct(r_["vs_be"]), _pct(r_["vs_re"])]
        for i, v in enumerate(vals):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(v); run.font.size = Pt(10)
            if i:
                cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if n % 2:
                _shade(cells[i], "DDEBF7")
    p = doc.add_paragraph(); r = p.add_run("Actual column is shown for information.")
    r.italic = True; r.font.size = Pt(9)


def add_text(doc, text):
    for line in str(text).splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(("- ", "* ", "• ")):
            doc.add_paragraph(line[2:].strip(), style="List Bullet")
        else:
            doc.add_paragraph(line)


def add_image(doc, png):
    if png:
        doc.add_picture(io.BytesIO(png), width=Inches(6.2))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


def section_chart(key, parsed, year, by_year):
    if key == "fiscal_math":
        return [charts.compare_bars(parsed, year, SECTIONS["fiscal"], "Deficits")]
    if key == "borrowing":
        return [charts.trend_line(by_year, "fiscal_deficit", "Fiscal deficit, BE trend")]
    if key == "receipts":
        return [charts.mix_bar(parsed, year, ["tax_revenue_net", "non_tax_revenue", "capital_receipts", "disinvestment"], "Receipts mix")]
    if key == "spending":
        return [charts.compare_bars(parsed, year, ["revenue_expenditure", "capital_expenditure", "interest_payments"], "Spending")]
    return []


def build(year: int, parsed: dict, commentary: dict, by_year: dict | None = None,
          market: dict | None = None, warnings: list | None = None) -> Document:
    by_year = by_year or {year: parsed}
    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Inches(1)
    _font(doc.styles["Normal"], 12)
    for name, size in (("Title", 28), ("Heading 1", 18), ("Heading 2", 14)):
        _font(doc.styles[name], size, True, NAVY)
    _font(doc.styles["List Bullet"], 12)
    doc.add_paragraph("Union Budget Analysis", style="Title")
    sub = doc.add_paragraph(); r = sub.add_run(f"{fy(year)} · Market impact report"); r.font.size = Pt(14); r.font.color.rgb = MID
    doc.add_paragraph("Source: indiabudget.gov.in (Budget at a Glance, Budget Speech). Figures in Rs crore as published.")
    if market:
        doc.add_heading("Market levels (user-entered)", 2)
        t = doc.add_table(rows=0, cols=2); t.style = "Table Grid"
        for k, v in market.items():
            c = t.add_row().cells; c[0].text, c[1].text = str(k), str(v)
    secs = commentary.get("sections", {})
    for key, title in TITLES:
        doc.add_heading(title, 1)
        if key in TABLE_FOR:
            add_table(doc, parsed, year, SECTIONS[TABLE_FOR[key]])
        for png in section_chart(key, parsed, year, by_year):
            add_image(doc, png)
        add_text(doc, secs.get(key) or "Commentary not available for this section.")
    doc.add_heading("Notes", 1)
    if parsed.get("missing"):
        doc.add_paragraph("Not found in source: " + ", ".join(parsed["missing"]))
    doc.add_paragraph("Commentary is AI-generated from the parsed figures and the Budget Speech; verify before external use.")
    for w in warnings or []:
        doc.add_paragraph(f"Check number: {w}", style="List Bullet")
    return doc


def to_bytes(doc) -> bytes:
    b = io.BytesIO(); doc.save(b); return b.getvalue()
