"""Research-note visual design: cover page, KPI tiles, callouts, section bars."""
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from . import highlights_page as hp
from .metrics import fy, rows

NAVY, BLUE, PALE, ORANGE_HEX = "1F3888", "2457C5", "DDEBF7", "C55A11"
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


SERIF, SANS = "Georgia", "Arial"
GREYTXT = RGBColor(0x59, 0x59, 0x59)
RNAVY, RBLUE, RORANGE = RGBColor(0x1F, 0x38, 0x88), RGBColor(0x24, 0x57, 0xC5), RGBColor(0xC5, 0x5A, 0x11)


def setfont(run, name):
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    rf = rPr.find(qn("w:rFonts"))
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), name)


def _para(cell, text, size, bold=False, color=None, italic=False, first=False, align=None, after=0, before=0, font=SANS):
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    p.paragraph_format.space_after, p.paragraph_format.space_before = Pt(after), Pt(before)
    p.paragraph_format.line_spacing = 1.0
    if align is not None:
        p.alignment = align
    r = p.add_run(text)
    r.bold, r.italic, r.font.size = bold, italic, Pt(size)
    setfont(r, font)
    if color is not None:
        r.font.color.rgb = color
    return r


def _tile_vals(parsed):
    out = []
    for key, name in (("fiscal_deficit", "Fiscal Deficit"), ("capital_expenditure", "Capital Expenditure"),
                      ("tax_revenue_net", "Net Tax Revenue"), ("total_expenditure", "Total Expenditure")):
        x = next(iter(rows(parsed, [key])), None)
        if x and x["cur_be"] is not None:
            g = x["vs_re"]
            sub = "" if g is None else f"{'▲' if g >= 0 else '▼'} {abs(g) * 100:.1f}% vs prev RE"
            out.append((name, f"Rs {x['cur_be'] / 1e5:,.2f} lakh cr", sub))
    return out


def rule(p, edge="bottom", sz=8, color=ORANGE_HEX, space=4):
    pPr = p._p.get_or_add_pPr()
    pb = OxmlElement("w:pBdr")
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "single"); el.set(qn("w:sz"), str(sz)); el.set(qn("w:space"), str(space)); el.set(qn("w:color"), color)
    pb.append(el); pPr.append(pb)


def kpi_strip(doc, tiles):
    """Navy label row, then value row and change row on a pale fill."""
    tiles = tiles[:4]
    if not tiles:
        return None
    n = len(tiles)
    t = doc.add_table(rows=3, cols=n)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _fixed(t, [W / n] * n)
    for i, (lab, val, sub) in enumerate(tiles):
        h, v, c = t.rows[0].cells[i], t.rows[1].cells[i], t.rows[2].cells[i]
        shade(h, NAVY); _margins(h, 50, 50, 100, 60)
        cell_borders(h, bottom=(12, ORANGE_HEX))
        _para(h, lab, 9, True, WHITE, first=True)
        for cc in (v, c):
            shade(cc, "EDF2FB"); _margins(cc, 50, 50, 100, 60); cell_borders(cc, bottom=(4, "D9E2F3") if cc is v else None)
        _para(v, val, 9.5, True, RNAVY, first=True)
        _para(c, sub, 9, False, GREYTXT, first=True)
    gap = doc.add_paragraph(); gap.paragraph_format.space_after = Pt(4)
    return t


def callout(doc, title, text):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _fixed(t, [W])
    c = t.rows[0].cells[0]
    shade(c, "FDF0E6"); _margins(c, 110, 110, 200, 160)
    cell_borders(c, left=(36, ORANGE_HEX))
    _para(c, title.upper(), 8, True, RORANGE, first=True)
    _para(c, text, 9, False, RGBColor(0x26, 0x26, 0x26), before=2, font=SERIF)
    gap = doc.add_paragraph(); gap.paragraph_format.space_after = Pt(4)
    return t


def cover(doc, year, parsed):
    lab = f"FY{(year + 1) % 100:02d}"
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(0), Pt(6)
    rule(p, "top", 36, NAVY, 1)
    r = p.add_run("INDIA  |  MACRO & FISCAL RESEARCH"); r.bold, r.font.size, r.font.color.rgb = True, Pt(9), RORANGE
    setfont(r, SANS)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(f"Union Budget {lab}"); r.bold, r.font.size, r.font.color.rgb = True, Pt(26), RNAVY
    setfont(r, SERIF)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("Fiscal arithmetic, borrowing programme, tax changes and what they mean for markets")
    r.italic, r.font.size, r.font.color.rgb = True, Pt(11), RBLUE
    setfont(r, SERIF)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("Budget Analysis  ·  Source: Union Budget documents, indiabudget.gov.in")
    r.font.size, r.font.color.rgb = Pt(8.5), GREYTXT
    setfont(r, SANS)
    rule(p, "bottom", 8, ORANGE_HEX, 6)
    _para_h(doc, "Budget at a Glance")
    kpi_strip(doc, _tile_vals(parsed))
    items = ("Highlights and summary table", "Fiscal math and deficit quality", "Financing pattern, market borrowing and the bond market",
             "Revenue breakup and realism of assumptions", "Financial-market announcements and sector impact",
             "Spending, ministries, schemes and subsidies", "Other announcements and tax changes")
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _fixed(t, [W])
    c = t.rows[0].cells[0]
    shade(c, "FDF0E6"); _margins(c, 110, 110, 200, 160)
    cell_borders(c, left=(36, ORANGE_HEX))
    _para(c, "INSIDE THIS REPORT", 8.5, True, RORANGE, first=True, after=3)
    for line in items:
        q = c.add_paragraph()
        q.paragraph_format.space_after = Pt(1.5); q.paragraph_format.line_spacing = 1.0
        r = q.add_run("▪  "); r.font.size, r.font.color.rgb = Pt(8), RORANGE
        r = q.add_run(line); r.font.size, r.font.color.rgb = Pt(8.5), RBLUE
        setfont(r, SANS)
    gap = doc.add_paragraph(); gap.paragraph_format.space_after = Pt(2)


def _para_h(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(8), Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text); r.bold = True; r.font.size = Pt(9.5); r.font.color.rgb = RNAVY
    setfont(r, SANS)


def section_kpis(doc, parsed, keys, names):
    tiles = []
    for k, n in zip(keys, names):
        x = next(iter(rows(parsed, [k])), None)
        if x and x["cur_be"] is not None:
            g = x["vs_re"]
            sub = "" if g is None else f"{'▲' if g >= 0 else '▼'} {abs(g) * 100:.1f}% vs prev RE"
            tiles.append((n, f"Rs {x['cur_be'] / 1e5:,.2f} lakh cr", sub))
    kpi_strip(doc, tiles)


def _stylefont(style, name, size, bold, color, italic=False):
    style.font.name = name
    rPr = style.element.get_or_add_rPr()
    rf = rPr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rPr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), name)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rf.get(qn(a)) is not None:
            del rf.attrib[qn(a)]
    style.font.size, style.font.bold, style.font.italic = Pt(size), bold, italic
    style.font.color.rgb = color


def style_headings(doc):
    """H1 = Georgia navy with a thin orange rule. H2 = Arial bold blue. H3 = Arial bold orange."""
    st = doc.styles
    h1 = st["Heading 1"]
    _stylefont(h1, SERIF, 14, True, RNAVY)
    pPr = h1.element.get_or_add_pPr()
    for old in pPr.findall(qn("w:pBdr")) + pPr.findall(qn("w:shd")):
        pPr.remove(old)
    pb = OxmlElement("w:pBdr")
    el = OxmlElement("w:bottom"); el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "8"); el.set(qn("w:space"), "3"); el.set(qn("w:color"), ORANGE_HEX)
    pb.append(el); pPr.append(pb)
    h1.paragraph_format.left_indent = Inches(0)
    h1.paragraph_format.space_before, h1.paragraph_format.space_after = Pt(16), Pt(8)
    h1.paragraph_format.keep_with_next = True
    h2 = st["Heading 2"]
    _stylefont(h2, SANS, 10.5, True, RBLUE)
    p2 = h2.element.get_or_add_pPr()
    for old in p2.findall(qn("w:pBdr")):
        p2.remove(old)
    h2.paragraph_format.space_before, h2.paragraph_format.space_after = Pt(12), Pt(4)
    h2.paragraph_format.keep_with_next = True
    h3 = st["Heading 3"]
    _stylefont(h3, SERIF, 10, True, RGBColor(0x26, 0x26, 0x26))
    h3.paragraph_format.space_before, h3.paragraph_format.space_after = Pt(8), Pt(3)
    h3.paragraph_format.keep_with_next = True


def caption(doc, title):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(8), Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    r.bold, r.font.size, r.font.color.rgb = True, Pt(9), RNAVY
    setfont(r, SANS)
    return p


def exhibit(doc, title):
    """'Exhibit n: title' caption above a table or chart."""
    n = getattr(doc, "_exh", 0) + 1
    doc._exh = n
    caption(doc, f"Exhibit {n}: {title}")
    return n


def source(doc, text="Source: Union Budget documents."):
    """Small italic grey source / notes line under an exhibit."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(2), Pt(8)
    r = p.add_run(text)
    r.italic, r.font.size, r.font.color.rgb = True, Pt(8), GREYTXT
    setfont(r, SANS)
    return p


def restyle_tables(doc, skip=()):
    """Navy header with an orange rule, hairline row separators, no banding, tight padding."""
    skip_ids = {id(t._tbl) for t in skip}
    for t in doc.tables:
        if id(t._tbl) in skip_ids or t._tbl.tblPr.find(qn("w:tblCaption")) is not None:
            continue
        pr = t._tbl.tblPr
        for old in pr.findall(qn("w:tblBorders")):
            pr.remove(old)
        b = OxmlElement("w:tblBorders")
        for e, sz, col in (("top", "0", "FFFFFF"), ("bottom", "8", NAVY), ("insideH", "4", "D9E2F3"),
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
                    for k, v in (("top", 45), ("left", 70), ("bottom", 45), ("right", 70)):
                        el = OxmlElement(f"w:{k}"); el.set(qn("w:w"), str(v)); el.set(qn("w:type"), "dxa"); m.append(el)
                    tcPr.append(m)
        for c in t.rows[0].cells:
            shade(c, NAVY)
            cell_borders(c, bottom=(12, ORANGE_HEX))
        for row in t.rows[1:]:
            for c in row.cells:
                tcPr = c._tc.get_or_add_tcPr()
                sh = tcPr.find(qn("w:shd"))
                if sh is not None and sh.get(qn("w:fill")) in ("DDEBF7", "EAF2FA"):
                    tcPr.remove(sh)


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
            first = (row.cells[0].text or "").strip() if row.cells else ""
            is_total = bool(ri and first and TOTAL.match(first))
            is_gdp = bool(ri and first.lower().startswith("as % of gdp"))
            if is_total:
                for c in row.cells:
                    shade(c, "EDF2FB")
                    for p in c.paragraphs:
                        for r in p.runs:
                            r.bold = True
                            if r.font.color is None or r.font.color.rgb is None:
                                r.font.color.rgb = RNAVY
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.line_spacing = 1.0
                    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
                    for r in p.runs:
                        setfont(r, SANS)
                        r.font.size = Pt(9.5)
                        if is_gdp:
                            r.italic = True
                            r.font.color.rgb = RGBColor(0x6B, 0x6B, 0x6B)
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
