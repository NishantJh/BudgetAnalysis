"""Research-note visual design: cover page, KPI tiles, callouts, section bars."""
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from . import highlights_page as hp
from .metrics import fy, rows

NAVY, BLUE, PALE, ORANGE_HEX = "1F3864", "2E75B6", "DDEBF7", "C55A11"
WHITE = RGBColor(255, 255, 255)
W = 6.9  # text width, inches


def shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), hex_)
    tcPr.append(s)


def cell_borders(cell, **edges):
    """edges: top/left/bottom/right = (size, hex) or None for no border."""
    tcPr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for e in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{e}")
        v = edges.get(e)
        if v:
            el.set(qn("w:val"), "single"); el.set(qn("w:sz"), str(v[0])); el.set(qn("w:color"), v[1])
        else:
            el.set(qn("w:val"), "nil")
        b.append(el)
    tcPr.append(b)


def _margins(cell, top=80, bottom=80, left=140, right=140):
    tcPr = cell._tc.get_or_add_tcPr()
    m = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{k}")
        el.set(qn("w:w"), str(v)); el.set(qn("w:type"), "dxa")
        m.append(el)
    tcPr.append(m)


def _fixed(table, widths):
    pr = table._tbl.tblPr
    cap = OxmlElement("w:tblCaption"); cap.set(qn("w:val"), "design"); pr.append(cap)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); pr.append(lay)
    for i, w in enumerate(widths):
        table.columns[i].width = Inches(w)
        for c in table.columns[i].cells:
            c.width = Inches(w)


def _para(cell, text, size, bold=False, color=None, italic=False, first=False, align=None, after=0, before=0):
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    p.paragraph_format.space_after, p.paragraph_format.space_before = Pt(after), Pt(before)
    p.paragraph_format.line_spacing = 1.0
    if align:
        p.alignment = align
    r = p.add_run(text)
    r.bold, r.italic, r.font.size = bold, italic, Pt(size)
    if color is not None:
        r.font.color.rgb = color
    return r


def _tile_vals(parsed):
    out = []
    for key, name in (("fiscal_deficit", "Fiscal deficit"), ("capital_expenditure", "Capital expenditure"),
                      ("tax_revenue_net", "Net tax revenue"), ("total_expenditure", "Total expenditure")):
        x = next(iter(rows(parsed, [key])), None)
        if x and x["cur_be"] is not None:
            g = x["vs_re"]
            sub = "" if g is None else f"{'▲' if g >= 0 else '▼'} {abs(g) * 100:.1f}% vs prev RE"
            out.append((name, f"Rs {x['cur_be'] / 1e5:,.2f} lakh cr", sub))
    return out


def kpi_strip(doc, tiles):
    tiles = tiles[:4]
    if not tiles:
        return None
    t = doc.add_table(rows=1, cols=len(tiles))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _fixed(t, [W / len(tiles)] * len(tiles))
    for c, (lab, val, sub) in zip(t.rows[0].cells, tiles):
        shade(c, PALE); _margins(c, 90, 90, 150, 100)
        cell_borders(c, top=(18, ORANGE_HEX), left=(12, "FFFFFF"), right=(12, "FFFFFF"))
        _para(c, lab.upper(), 7.5, True, RGBColor(0x59, 0x59, 0x59), first=True)
        _para(c, val, 13, True, RGBColor(0x1F, 0x38, 0x64), before=2)
        if sub:
            up = sub.startswith("▲")
            _para(c, sub, 8, True, RGBColor(0x37, 0x86, 0x3C) if up else RGBColor(0xC0, 0x39, 0x2B))
    gap = doc.add_paragraph(); gap.paragraph_format.space_after = Pt(4)
    return t


def callout(doc, title, text):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _fixed(t, [W])
    c = t.rows[0].cells[0]
    shade(c, "FDF0E6"); _margins(c, 110, 110, 200, 160)
    cell_borders(c, left=(36, ORANGE_HEX))
    _para(c, title.upper(), 8, True, RGBColor(0xC5, 0x5A, 0x11), first=True)
    _para(c, text, 10.5, False, RGBColor(0x26, 0x26, 0x26), before=2)
    gap = doc.add_paragraph(); gap.paragraph_format.space_after = Pt(4)
    return t


def cover(doc, year, parsed):
    lab = f"FY{(year + 1) % 100:02d}"
    t = doc.add_table(rows=3, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _fixed(t, [W])
    top, mid, bot = (r.cells[0] for r in t.rows)
    for c in (top, mid, bot):
        cell_borders(c)
    shade(top, NAVY); _margins(top, 500, 120, 360, 300)
    _para(top, "INDIA  |  MACRO & FISCAL RESEARCH", 9, True, RGBColor(0xF4, 0xB1, 0x83), first=True)
    _para(top, "Union Budget", 38, True, WHITE, before=40)
    _para(top, lab, 38, True, RGBColor(0xF4, 0xB1, 0x83))
    shade(mid, NAVY); _margins(mid, 80, 520, 360, 300)
    _para(mid, "Fiscal arithmetic, borrowing programme, tax changes and what they mean for markets", 14, False,
          RGBColor(0xDD, 0xEB, 0xF7), first=True)
    shade(bot, ORANGE_HEX); _margins(bot, 30, 30, 360, 300)
    _para(bot, "Budget Analysis  ·  Source: Union Budget documents, indiabudget.gov.in", 9, True, WHITE, first=True)
    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    _para_h(doc, "Budget at a glance")
    kpi_strip(doc, _tile_vals(parsed))
    _para_h(doc, "Inside this report")
    for line in ("Highlights and summary table", "Fiscal math and deficit quality", "Financing pattern, market borrowing and the bond market",
                 "Revenue breakup and realism of assumptions", "Financial-market announcements and sector impact",
                 "Spending, ministries, schemes and subsidies", "Other announcements and tax changes"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2); p.paragraph_format.left_indent = Inches(0.1)
        r = p.add_run("■  "); r.font.size, r.font.color.rgb = Pt(8), RGBColor(0xC5, 0x5A, 0x11)
        p.add_run(line).font.size = Pt(11)
    doc.add_page_break()


def _para_h(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(8), Pt(4)
    r = p.add_run(text.upper()); r.bold = True; r.font.size = Pt(10); r.font.color.rgb = RGBColor(0x2E, 0x75, 0xB6)


def section_kpis(doc, parsed, keys, names):
    tiles = []
    for k, n in zip(keys, names):
        x = next(iter(rows(parsed, [k])), None)
        if x and x["cur_be"] is not None:
            g = x["vs_re"]
            sub = "" if g is None else f"{'▲' if g >= 0 else '▼'} {abs(g) * 100:.1f}% vs prev RE"
            tiles.append((n, f"Rs {x['cur_be'] / 1e5:,.2f} lakh cr", sub))
    kpi_strip(doc, tiles)


def style_headings(doc):
    """H1 = navy, bold, thin orange rule. H2 = blue bold. H3 = orange bold. No solid bars."""
    st = doc.styles
    h1 = st["Heading 1"]
    h1.font.color.rgb = RGBColor(0x1F, 0x38, 0x64); h1.font.size = Pt(18); h1.font.bold = True
    pPr = h1.element.get_or_add_pPr()
    for old in pPr.findall(qn("w:pBdr")) + pPr.findall(qn("w:shd")):
        pPr.remove(old)
    pb = OxmlElement("w:pBdr")
    el = OxmlElement("w:bottom"); el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "8"); el.set(qn("w:space"), "3"); el.set(qn("w:color"), ORANGE_HEX)
    pb.append(el); pPr.append(pb)
    h1.paragraph_format.left_indent = Inches(0)
    h1.paragraph_format.space_before, h1.paragraph_format.space_after = Pt(24), Pt(8)
    h1.paragraph_format.keep_with_next = True
    h2 = st["Heading 2"]
    h2.font.size = Pt(13); h2.font.bold = True; h2.font.color.rgb = RGBColor(0x2E, 0x75, 0xB6)
    p2 = h2.element.get_or_add_pPr()
    for old in p2.findall(qn("w:pBdr")):
        p2.remove(old)
    h2.paragraph_format.space_before, h2.paragraph_format.space_after = Pt(14), Pt(4)
    h2.paragraph_format.keep_with_next = True
    h3 = st["Heading 3"]
    h3.font.size = Pt(11.5); h3.font.bold = True; h3.font.color.rgb = RGBColor(0xC5, 0x5A, 0x11)
    h3.paragraph_format.space_before, h3.paragraph_format.space_after = Pt(10), Pt(3)
    h3.paragraph_format.keep_with_next = True


def exhibit(doc, title):
    """'Exhibit n: title' caption above a table or chart."""
    n = getattr(doc, "_exh", 0) + 1
    doc._exh = n
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(12), Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(f"Exhibit {n}: ")
    r.bold, r.font.size, r.font.color.rgb = True, Pt(10.5), RGBColor(0xC5, 0x5A, 0x11)
    r = p.add_run(title)
    r.bold, r.font.size, r.font.color.rgb = True, Pt(10.5), RGBColor(0x1F, 0x38, 0x64)
    return n


def source(doc, text="Source: Union Budget documents."):
    """Small grey source / notes line under an exhibit."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(2), Pt(10)
    r = p.add_run(text)
    r.font.size, r.font.color.rgb = Pt(8.5), RGBColor(0x59, 0x59, 0x59)
    return p


def restyle_tables(doc, skip=()):
    """Light horizontal rules, navy header, banding, padding on every data table."""
    skip_ids = {id(t._tbl) for t in skip}
    for t in doc.tables:
        if id(t._tbl) in skip_ids or t._tbl.tblPr.find(qn("w:tblCaption")) is not None:
            continue
        pr = t._tbl.tblPr
        for old in pr.findall(qn("w:tblBorders")):
            pr.remove(old)
        b = OxmlElement("w:tblBorders")
        for e, sz, col in (("top", "12", NAVY), ("bottom", "12", NAVY), ("insideH", "4", "BDD7EE"),
                           ("left", "0", "FFFFFF"), ("right", "0", "FFFFFF"), ("insideV", "0", "FFFFFF")):
            el = OxmlElement(f"w:{e}")
            el.set(qn("w:val"), "single" if sz != "0" else "nil"); el.set(qn("w:sz"), sz); el.set(qn("w:space"), "0"); el.set(qn("w:color"), col)
            b.append(el)
        pr.append(b)
        for row in t.rows:
            for c in row.cells:
                tcPr = c._tc.get_or_add_tcPr()
                if tcPr.find(qn("w:tcMar")) is None:
                    m = OxmlElement("w:tcMar")
                    for k, v in (("top", 35), ("left", 70), ("bottom", 35), ("right", 70)):
                        el = OxmlElement(f"w:{k}"); el.set(qn("w:w"), str(v)); el.set(qn("w:type"), "dxa"); m.append(el)
                    tcPr.append(m)
        for c in t.rows[0].cells:
            shade(c, NAVY)
        for n, row in enumerate(t.rows[1:]):
            for c in row.cells:
                tcPr = c._tc.get_or_add_tcPr()
                sh = tcPr.find(qn("w:shd"))
                fill = sh.get(qn("w:fill")) if sh is not None else None
                if fill in (None, "auto", "DDEBF7", "EAF2FA"):
                    shade(c, "EAF2FA" if n % 2 else "FFFFFF")


def frame_pictures(doc):
    for p in doc.paragraphs:
        if p._p.xpath(".//pic:pic"):
            pPr = p._p.get_or_add_pPr()
            pb = OxmlElement("w:pBdr")
            for e in ("top", "left", "bottom", "right"):
                el = OxmlElement(f"w:{e}"); el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4")
                el.set(qn("w:space"), "4"); el.set(qn("w:color"), "BDD7EE"); pb.append(el)
            pPr.append(pb)
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(6), Pt(10)


_ORDER = {
    "pPr": "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
           "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
           "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment "
           "textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange".split(),
    "tcPr": "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark".split(),
    "tblPr": "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing tblInd "
             "tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription".split(),
    "pBdr": "top left bottom right between bar".split(),
    "tblBorders": "top left start bottom right end insideH insideV".split(),
    "tcBorders": "top left start bottom right end insideH insideV tl2br tr2bl".split(),
    "tcMar": "top left start bottom right end".split(),
    "rPr": "rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof snapToGrid vanish "
           "webHidden color spacing w kern position sz szCs highlight u effect bdr shd fitText vertAlign rtl cs em lang "
           "eastAsianLayout specVanish oMath".split(),
}


def normalize(doc):
    """Word ignores (or repairs) properties that are out of schema order, which dropped the
    shading and colours. Re-sort every property block and drop duplicate elements."""
    roots = [doc.element, doc.styles.element]
    for sec in doc.sections:
        roots += [sec.header._element, sec.footer._element]
    for root in roots:
        for tag, order in _ORDER.items():
            rank = {n: i for i, n in enumerate(order)}
            for el in root.iter(qn(f"w:{tag}")):
                kids = list(el)
                seen, keep = set(), []
                for k in reversed(kids):  # last one wins for duplicates
                    name = k.tag.split("}")[1]
                    if name in seen and name not in ("rPr", "sectPr"):
                        continue
                    seen.add(name)
                    keep.append(k)
                keep.reverse()
                keep.sort(key=lambda k: rank.get(k.tag.split("}")[1], 999))
                for k in kids:
                    el.remove(k)
                for k in keep:
                    el.append(k)


TEXT_W = 504.0  # page width less margins, in points (8.5in - 2 x 0.75in)


def polish(doc, skip=()):
    """Professional-report finish: single spacing, justified body text, tables >= 10pt and fitted to the page width,
    breathing room around tables."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    for name in ("Normal", "List Bullet", "Heading 1", "Heading 2", "Heading 3"):
        try:
            doc.styles[name].paragraph_format.line_spacing = 1.0
        except KeyError:
            pass
    doc.styles["Normal"].paragraph_format.space_after = Pt(6)
    doc.styles["List Bullet"].paragraph_format.space_after = Pt(3)
    for p in doc.paragraphs:
        p.paragraph_format.line_spacing = 1.0
        if p.style.name in ("Normal", "List Bullet") and p.text.strip() and p.alignment is None and not p._p.xpath(".//w:drawing"):
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    import re as _re
    TOTAL = _re.compile(r"^\s*(?:\d+\.\s*)?(total|grand total)\b", _re.I)
    for t in doc.tables:
        for ri, row in enumerate(t.rows):
            trPr = row._tr.get_or_add_trPr()
            if trPr.find(qn("w:cantSplit")) is None:
                trPr.append(OxmlElement("w:cantSplit"))
            if ri == 0 and trPr.find(qn("w:tblHeader")) is None and len(t.rows) > 3:
                trPr.append(OxmlElement("w:tblHeader"))
            if ri and row.cells and TOTAL.match(row.cells[0].text or ""):
                for c in row.cells:
                    for p in c.paragraphs:
                        for r in p.runs:
                            r.bold = True
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.line_spacing = 1.0
                    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
                    for r in p.runs:
                        if r.font.size is not None and r.font.size < Pt(10):
                            r.font.size = Pt(10)
        tbl = t._tbl
        pr = tbl.tblPr
        fixed = pr.find(qn("w:tblLayout")) is not None and pr.find(qn("w:tblLayout")).get(qn("w:type")) == "fixed"
        for old in pr.findall(qn("w:tblW")):
            pr.remove(old)
        w = OxmlElement("w:tblW")
        if fixed:
            grid = tbl.tblGrid.findall(qn("w:gridCol"))
            tot = sum(int(g.get(qn("w:w"))) for g in grid) or 1
            k = TEXT_W * 20 / tot
            for g in grid:
                g.set(qn("w:w"), str(int(int(g.get(qn("w:w"))) * k)))
            for tc in tbl.iter(qn("w:tc")):
                tcw = tc.find(qn("w:tcPr") + "/" + qn("w:tcW")) if tc.find(qn("w:tcPr")) is not None else None
                if tcw is not None and tcw.get(qn("w:w")):
                    tcw.set(qn("w:w"), str(int(int(tcw.get(qn("w:w"))) * k)))
            w.set(qn("w:w"), str(int(TEXT_W * 20))); w.set(qn("w:type"), "dxa")
        else:
            w.set(qn("w:w"), "5000"); w.set(qn("w:type"), "pct")
        pr.append(w)
    # gaps: a paragraph after every table, and breathing room before the text that follows
    body = doc.element.body
    for el in list(body.iterchildren(qn("w:tbl"))):
        nxt = el.getnext()
        if nxt is None or nxt.tag == qn("w:tbl") or nxt.tag == qn("w:sectPr"):
            sp = OxmlElement("w:p")
            el.addnext(sp)
            from docx.text.paragraph import Paragraph
            pp = Paragraph(sp, doc._body)
            pp.paragraph_format.space_after = Pt(4)
        elif nxt.tag == qn("w:p"):
            from docx.text.paragraph import Paragraph
            pp = Paragraph(nxt, doc._body)
            if pp.paragraph_format.space_before is None or pp.paragraph_format.space_before < Pt(6):
                pp.paragraph_format.space_before = Pt(6)
