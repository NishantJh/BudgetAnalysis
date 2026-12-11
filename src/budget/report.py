"""Build the Word report: Calibri 12, blue theme."""
import io

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from . import charts
from . import series as S
from .metrics import SECTIONS, auto_summary, fy, label, rows

NAVY, MID = RGBColor(0x1F, 0x38, 0x64), RGBColor(0x2E, 0x75, 0xB6)
TITLES = [
    ("executive_summary", "Executive summary"), ("fiscal_math", "Fiscal math"),
    ("borrowing", "Borrowing and bond market"), ("receipts", "Receipts"),
    ("spending", "Spending"), ("income_tax", "Personal income tax changes"),
    ("schemes", "Major schemes and announcements"), ("sector_impact", "Sector impact (Nifty)"),
    ("market_view", "Market view"),
    ("faq", "Questions readers ask"), ("what_to_watch", "What to watch next"),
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


HIST_KEYS = ["fiscal_deficit", "revenue_deficit", "primary_deficit", "tax_revenue_net", "total_expenditure", "capital_expenditure", "interest_payments"]
RATIOS = [("Capex share of expenditure", "capital_expenditure", "total_expenditure"),
          ("Interest share of revenue receipts", "interest_payments", "revenue_receipts"),
          ("Tax share of total receipts", "tax_revenue_net", "total_receipts"),
          ("Fiscal deficit share of expenditure", "fiscal_deficit", "total_expenditure")]


def add_history_table(doc, by_year, keys=HIST_KEYS, last=12):
    ser = {k: S.build(by_year, k) for k in keys}
    yrs = sorted({y for s_ in ser.values() for y in s_})[-last:]
    if len(yrs) < 3:
        return
    t = doc.add_table(rows=1, cols=len(yrs) + 1)
    t.style = "Table Grid"
    for i, h in enumerate(["Rs lakh crore"] + [fy(y)[2:] for y in yrs]):
        c = t.rows[0].cells[i]; c.text = ""
        r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(8); r.font.color.rgb = RGBColor(255, 255, 255)
        _shade(c, "1F3864")
    for n, k in enumerate(keys):
        cells = t.add_row().cells
        cells[0].text = ""
        cells[0].paragraphs[0].add_run(label(k)).font.size = Pt(8)
        for i, y in enumerate(yrs, 1):
            v = ser[k].get(y)
            cells[i].text = ""
            txt = "" if v is None else f"{v[0]/1e5:,.2f}" + ("" if v[1] == "A" else f" {v[1]}")
            run = cells[i].paragraphs[0].add_run(txt); run.font.size = Pt(8)
            cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if n % 2:
                _shade(cells[i], "DDEBF7")
    p = doc.add_paragraph(); r = p.add_run("Blank = not in downloaded years. No suffix = actual; RE = revised estimate; BE = budget estimate.")
    r.italic = True; r.font.size = Pt(9)


def add_highlights(doc, hl, seen=frozenset()):
    if not hl:
        return
    doc.add_heading("Budget highlights (from the Budget Speech)", 1)
    for key, title in (("announcements", "Key announcements and schemes"), ("fiscal", "Fiscal and borrowing statements"),
                       ("direct_tax", "Direct tax proposals"), ("indirect_tax", "Indirect tax (customs, GST, excise) proposals")):
        items = [i for i in hl.get(key) or [] if key not in ("direct_tax", "indirect_tax") or i["para"] not in seen]
        if not items:
            continue
        doc.add_heading(title, 2)
        for it in items:
            p = doc.add_paragraph(style="List Bullet")
            r = p.add_run(f"Para {it['para']}: "); r.bold = True; r.font.color.rgb = MID
            p.add_run(it["text"])
    doc.add_paragraph("Extracted from the Speech text by keyword rules, not interpreted. Paragraph numbers refer to the Speech.")


def section_chart(key, parsed, year, by_year):
    if key == "fiscal_math":
        return [charts.compare_bars(parsed, year, SECTIONS["fiscal"], "Deficits")]
    if key == "borrowing":
        return [charts.long_series(by_year, ["fiscal_deficit", "borrowings_other_liabilities"], "Deficit and borrowing")]
    if key == "receipts":
        return [charts.mix_bar(parsed, year, ["tax_revenue_net", "non_tax_revenue", "capital_receipts", "disinvestment"], "Receipts mix")]
    if key == "spending":
        return [charts.compare_bars(parsed, year, ["revenue_expenditure", "capital_expenditure", "interest_payments"], "Spending")]
    return []


GDP_PAIRS = [("Fiscal deficit (% of GDP)", "fiscal_deficit", "gdp"), ("Revenue deficit (% of GDP)", "revenue_deficit", "gdp"),
             ("Primary deficit (% of GDP)", "primary_deficit", "gdp"), ("Net tax revenue (% of GDP)", "tax_revenue_net", "gdp"),
             ("Capital expenditure (% of GDP)", "capital_expenditure", "gdp"), ("Interest payments (% of GDP)", "interest_payments", "gdp")]


def GDP_RATIOS(by_year):
    return GDP_PAIRS if any("gdp" in p["items"] for p in by_year.values()) else []


def build(year: int, parsed: dict, commentary: dict, by_year: dict | None = None,
          market: dict | None = None, warnings: list | None = None, highlights: dict | None = None,
          detail: dict | None = None, bonds: dict | None = None, extras: dict | None = None,
          sectors_: list | None = None) -> Document:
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
    rd.at_a_glance(doc, year, parsed, detail or {}, extras)
    commentary_only = {"income_tax", "schemes", "sector_impact", "market_view", "faq", "what_to_watch"}
    skipped = [t for k, t in TITLES if k in commentary_only and not secs.get(k)]
    for key, title in TITLES:
        if key in commentary_only and not secs.get(key):
            if key == "market_view":
                rd.market_reaction(doc, year, market)
            continue
        if key == "fiscal_math":
            seen = {i["para"] for k in ("capital_markets", "personal_tax", "cheaper", "costlier") for i in (extras or {}).get(k, [])}
            add_highlights(doc, highlights, seen)
            rd.reader_sections(doc, extras, sectors_)
        doc.add_heading(title, 1)
        if key in TABLE_FOR:
            add_table(doc, parsed, year, SECTIONS[TABLE_FOR[key]])
        for png in section_chart(key, parsed, year, by_year):
            add_image(doc, png)
        if key == "executive_summary" and not secs.get(key):
            add_text(doc, auto_summary(parsed, year))
            doc.add_paragraph("Key numbers computed from the data. Claude commentary was not generated for this run.").runs[0].italic = True
        else:
            add_text(doc, secs.get(key) or "Not available.")
        if key == "market_view":
            rd.market_reaction(doc, year, market)
        if key == "fiscal_math":
            add_image(doc, charts.long_series(by_year, HIST_KEYS[:4], "Deficits over time", GDP_RATIOS(by_year)))
        if key == "receipts":
            add_image(doc, charts.long_series(by_year, ["tax_revenue_net", "non_tax_revenue", "revenue_receipts", "total_receipts"], "Receipts over time"))
        if key == "spending":
            add_image(doc, charts.long_series(by_year, ["revenue_expenditure", "capital_expenditure", "interest_payments", "total_expenditure"],
                                              "Spending over time", RATIOS[:2]))
            add_image(doc, charts.long_series(by_year, [], "Fiscal metrics as % of GDP", GDP_PAIRS if GDP_RATIOS(by_year) else []))
            add_history_table(doc, by_year)
        if key == "receipts":
            add_image(doc, charts.long_series(by_year, [], "Structure ratios", RATIOS[2:]))
            rd.tax_mix(doc, year, detail or {})
        if key == "borrowing":
            rd.borrowing(doc, year, detail or {})
            rd.bonds_section(doc, bonds, year)
        if key == "spending":
            rd.spending_mix(doc, year, detail or {})
            rd.ministries(doc, year, detail or {})
            rd.schemes(doc, year, detail or {})
            rd.subsidies(doc, year, detail or {})
    doc.add_heading("Notes", 1)
    if skipped:
        doc.add_paragraph("Sections left out because Claude commentary was not generated (needs an API key): " + "; ".join(skipped) + ".")
    if parsed.get("missing"):
        doc.add_paragraph("Not found in source: " + ", ".join(parsed["missing"]))
    doc.add_paragraph("Commentary is AI-generated from the parsed figures and the Budget Speech; verify before external use.")
    for w in warnings or []:
        doc.add_paragraph(f"Check number: {w}", style="List Bullet")
    return doc


from . import report_detail as rd  # noqa: E402  (late import: report_detail imports helpers above)


def to_bytes(doc) -> bytes:
    b = io.BytesIO(); doc.save(b); return b.getvalue()
