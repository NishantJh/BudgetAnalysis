"""Report sections: fiscal math, financing and bond market, banks, revenue realism, market announcements, sectors."""
import json
from pathlib import Path

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from . import analysis as AN
from . import analyst, charts, design
from . import series as S
from .datapoints import ORANGE, rich, signal_color
from .markets import names_for
from .metrics import fy

CFG = Path(__file__).resolve().parents[2] / "configs"


def _img(doc, png):
    from .report import add_image
    add_image(doc, png)


def _shade(cell, hex_):
    from .report import _shade as sh
    sh(cell, hex_)


def para(doc, text, size=None, italic=False, after=6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(after)
    rich(p, text, size=size, italic=italic)
    return p


def bullet(doc, text, lead=None, size=None):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(2)
    if lead:
        r = p.add_run(lead + " ")
        r.bold = True
    rich(p, text, size=size)
    return p


def note(doc, text):
    r = doc.add_paragraph().add_run(text)
    r.italic, r.font.size = True, Pt(9)


def tbl(doc, heads, rows, widths=None, size=10, sig_cols=(), left_cols=(0,), bold_rows=()):
    t = doc.add_table(rows=1, cols=len(heads))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(heads):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold, r.font.size, r.font.color.rgb = True, Pt(size), RGBColor(255, 255, 255)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        _shade(c, "1F3864")
    for n, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            p = cells[i].paragraphs[0]
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i in left_cols else WD_ALIGN_PARAGRAPH.RIGHT
            if i in sig_cols:
                col = signal_color(v)
                r = p.add_run(str(v))
                r.bold, r.font.size = True, Pt(size)
                if col is not None:
                    r.font.color.rgb = col
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif i in left_cols and i > 0:
                rich(p, v, size=size)
            else:
                r = p.add_run(str(v))
                r.font.size, r.bold = Pt(size), n in bold_rows
    if widths:
        k = 504.0 / sum(widths)
        widths = [w * k for w in widths]
        t.autofit = False
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        t._tbl.tblPr.append(lay)
        for col, w in zip(t.columns, widths):
            col.width = Pt(w)
        for r in t.rows:
            for c, w in zip(r.cells, widths):
                c.width = Pt(w)
    return t


def _n(v):
    return "n/a" if v is None else f"{v:,.0f}" if v >= 0 else f"({-v:,.0f})"


def _p(v, d=1):
    return "n/a" if v is None else f"{v * 100:.{d}f}%"


def _lc(v):
    return f"Rs {v / 1e5:,.2f} lakh cr"


def _label(y, k):
    return fy(y) + (" " + k if k in ("RE", "BE") else "")


# ------------------------------------------------------------------ fiscal math
def _lcn(v):
    return "n/a" if v is None else f"{v / 1e5:,.2f}" if v >= 0 else f"({-v / 1e5:,.2f})"


def fiscal(doc, year, parsed, by_year, detail, secs, extras=None):
    from .metrics import SECTIONS
    from .report import RATIOS, add_table
    it = parsed["items"]
    g = it.get("gdp", {})
    C, P = fy(year), fy(year - 1)
    doc.add_heading("Fiscal math", 1)
    fd, rd_, pd_ = (it.get(k, {}) for k in ("fiscal_deficit", "revenue_deficit", "primary_deficit"))
    has_gdp = any("gdp" in p["items"] for p in by_year.values())
    ser = S.ratio(by_year, "fiscal_deficit", "gdp") if has_gdp else {}
    if ser and year in ser and year - 1 in ser:
        pk = max(ser, key=lambda y: ser[y][0])
        cur, prv = ser[year][0] * 100, ser[year - 1][0] * 100
        yrs_n = max(year - 1 - pk, 1)
        avg = (ser[pk][0] * 100 - prv) / yrs_n
        step = prv - cur
        pace = "a slower pace than the recent average" if step < avg * 0.6 else "about the recent pace" if step < avg * 1.4 else "a faster pace than the recent average"
        para(doc, f"Consolidation has now run for {yrs_n + 1} years. The deficit ratio has come down from {ser[pk][0] * 100:.1f}% of GDP in {fy(pk)} to {cur:.1f}% in {C}, "
                  f"an average cut of {avg:.1f} pp a year. {C} adds {step:.1f} pp, {pace}. " +
                  ("The easy gains are behind the Budget; from here the adjustment has to come from spending quality and revenue buoyancy." if step < avg * 0.6 else "The adjustment is still on track."))
    add_table(doc, parsed, year, SECTIONS["fiscal"], gdp_rows=bool(g))
    if has_gdp and ser:
        ys = sorted(ser)[-14:]
        rs, ps = S.ratio(by_year, "revenue_deficit", "gdp"), S.ratio(by_year, "primary_deficit", "gdp")
        _img(doc, charts.pct_lines([fy(y) + (" BE" if ser[y][1] == "BE" else "") for y in ys],
                                   {"Fiscal deficit": [ser[y][0] * 100 for y in ys],
                                    "Revenue deficit": [rs[y][0] * 100 if y in rs else None for y in ys],
                                    "Primary deficit": [ps[y][0] * 100 if y in ps else None for y in ys]}, "Deficits as % of GDP"))
    doc.add_heading("Quality of the deficit", 2)
    rows_ = []

    def ratio(num, den, col):
        a, b = it.get(num, {}).get(col), (it.get(den, {}) if den != "gdp" else g).get(col)
        return None if a is None or not b else a / b
    for lab, num, den in (("Revenue deficit / fiscal deficit", "revenue_deficit", "fiscal_deficit"),
                          ("Capex / fiscal deficit", "capital_expenditure", "fiscal_deficit"),
                          ("Capex / total expenditure", "capital_expenditure", "total_expenditure"),
                          ("Interest / revenue receipts", "interest_payments", "revenue_receipts"),
                          ("Interest / total expenditure", "interest_payments", "total_expenditure"),
                          ("Net tax revenue / GDP", "tax_revenue_net", "gdp"),
                          ("Primary deficit / GDP", "primary_deficit", "gdp")):
        vals = [ratio(num, den, c) for c in ("actual", "be", "re", "be_next")]
        if any(v is not None for v in vals):
            chg = None if vals[2] is None or vals[3] is None else (vals[3] - vals[2]) * 100
            rows_.append([lab] + [_p(v) for v in vals] + ["n/a" if chg is None else f"{chg:+.1f} pp"])
    tbl(doc, ["Ratio", f"Actual-{fy(year-2)}", f"BE-{P}", f"RE-{P}", f"BE-{C}", f"BE-{C} vs RE-{P}"], rows_, widths=[150, 58, 58, 58, 58, 78])
    cx = it.get("capital_expenditure", {})
    if fd.get("be_next") and rd_.get("be_next") and fd.get("re") and rd_.get("re") and cx.get("be_next"):
        a, b = rd_["be_next"] / fd["be_next"] * 100, rd_["re"] / fd["re"] * 100
        txt = (f"{a:.0f}% of {C} borrowing still pays for revenue spending, {'up from' if a > b else 'down from'} {b:.0f}% in {P}, "
               f"while capex absorbs {cx['be_next'] / fd['be_next'] * 100:.0f}% of the deficit.")
        ip, nom = it.get("interest_payments", {}), AN.ngdp(year)[0]
        if ip.get("be_next") and ip.get("re") and nom:
            gi = ip["be_next"] / ip["re"] - 1
            txt += f" Interest is budgeted to grow {gi * 100:.1f}% against nominal GDP growth of {nom * 100:.1f}%, " + ("so the interest bill keeps outrunning the economy and crowds out other spending." if gi > nom else "so the interest burden eases a little.")
        para(doc, txt)
    _img(doc, charts.long_series(by_year, [], "Fiscal structure ratios (%)", RATIOS[:2] + RATIOS[3:]))
    tx = it.get("tax_revenue_net", {})
    if tx.get("be_next") and g.get("be_next") and fd.get("be_next"):
        doc.add_heading("How fragile is the deficit number?", 2)
        rows_ = []
        for pct in (1, 2, 3):
            gap = tx["be_next"] * pct / 100
            rows_.append([f"Net tax revenue {pct}% short", _n(gap), f"{(fd['be_next'] + gap) / g['be_next'] * 100:.2f}%", f"{gap / g['be_next'] * 100:.2f} pp"])
        gap = g["be_next"] * 0.01
        rows_.append(["Nominal GDP 1% lower", "0", f"{fd['be_next'] / (g['be_next'] - gap) * 100:.2f}%", f"{(fd['be_next'] / (g['be_next'] - gap) - fd['be_next'] / g['be_next']) * 100:.2f} pp"])
        tbl(doc, ["Scenario, with no offsetting cut", "Extra borrowing (Rs crore)", f"{C} deficit (% of GDP)", "Change"], rows_, widths=[190, 110, 100, 70])
        note(doc, "Mechanical sensitivity on Budget numbers; spending is assumed not to be cut to compensate.")
    if secs.get("fiscal_math"):
        from .report import add_text
        add_text(doc, secs["fiscal_math"])


# ------------------------------------------------------------------ financing, bond market, treasury
def financing(doc, year, parsed, detail, rev, extras, secs, bonds=None, market=None):
    from .report_detail import bonds_section
    C, P = fy(year), fy(year - 1)
    fin, brow = AN.financing(detail), AN.borrowing_rows(detail)
    if not fin and not brow:
        return None
    doc.add_heading("Financing pattern and the bond market", 1)
    if fin:
        yrs, kinds = fin["years"], fin["kinds"] or [""] * len(fin["years"])
        labs = [_label(y, k) for y, k in zip(yrs, kinds)]
        doc.add_heading("How the fiscal deficit is financed", 2)
        pct = fin["pct"]
        nm = pct["Net G-sec (dated)"]
        para(doc, f"Dated securities carry {nm[-1]:.0f}% of the {C} deficit, against {nm[-2]:.0f}% in RE-{P} and a range of {min(nm):.0f}-{max(nm):.0f}% over {len(yrs)} years. "
                  f"Small savings cover {pct['Small savings (net)'][-1]:.0f}% and T-bills {pct['T-bills / short-term'][-1]:.0f}%. " +
                  ("Cash balances, external loans and other liabilities fill the rest." if abs(pct['Other (cash balance, external, etc.)'][-1]) >= 1 else "Almost nothing is left for cash balances or other sources."))
        _img(doc, charts.stacked_pct(labs, pct, "Financing of the fiscal deficit (% of deficit)"))
        rows_ = [[k] + [_lcn(v) for v in vs] for k, vs in fin["abs"].items()] + [["Fiscal deficit"] + [_lcn(v) for v in fin["fd"]]]
        tbl(doc, ["Rs lakh crore"] + labs, rows_, widths=[125] + [38] * len(yrs), bold_rows=(len(rows_) - 1,))
        note(doc, "Source: Receipt Budget, Annex 1. 'Other' is the residual after net G-secs, small savings and short-term borrowings.")
    if brow:
        yrs, kinds, rws = brow
        labs = [_label(y, k) for y, k in zip(yrs, kinds or [""] * len(yrs))]
        doc.add_heading("Market borrowing in full", 2)

        def fmt(v, f, name):
            if v is None:
                return "n/a"
            return f"{v * 100:.1f}%" if f == "p" else _lcn(v)
        tbl(doc, ["Rs lakh crore"] + labs, [[a.replace(" (Rs crore)", "")] + [fmt(v, f, a) for v in b] for a, b, f in rws],
            widths=[125] + [38] * len(yrs), bold_rows=(0, 4))
        note(doc, "Source: Receipt Budget, Annex 1; GDP as in the Budget at a Glance. Net = gross less repayments. Switching is bond swaps that add nothing to net supply.")
        r = {a: b for a, b, _ in rws}
        gr, rp, nt = r["Gross market borrowings (Rs crore)"], r.get("Less: repayments"), r.get("Net market borrowings (Rs crore)")
        _img(doc, charts.grouped(labs, {"Gross": gr, "Repayments": rp or [], "Net": nt or []}, "Gross, repayments and net G-sec borrowing (Rs lakh crore)"))
        nf, ng = r.get("Net G-sec as % of fiscal deficit"), r.get("Net as % of GDP")
        if nf and ng:
            _img(doc, charts.pct_lines(labs, {"Net G-sec as % of fiscal deficit": [v * 100 if v else None for v in nf]}, "Reliance on the G-sec market", ylabel="% of fiscal deficit"))
            _img(doc, charts.pct_lines(labs, {"Gross borrowing": [v * 100 if v else None for v in r.get("Gross as % of GDP", [None] * len(labs))],
                                              "Net borrowing": [v * 100 if v else None for v in ng]}, "G-sec supply as % of GDP"))
    expect = AN.expectations(market)
    items, label, score = AN.scorecard(year, parsed, detail, rev, extras, expect)
    doc.add_heading("How the bond market is likely to read it", 2)
    yld = next((v for k, v in (market or {}).items() if "10y yield" in k.lower() and "budget-day" in k.lower()), None)
    pos = [a for a, _, c, _ in items if c == "positive"]
    neg = [a for a, _, c, _ in items if c == "negative"]
    if expect:
        lead = {"Supportive": "Against consensus the Budget is a mild positive for G-secs.", "Cautious": "Against consensus the Budget is a mild negative for G-secs.",
                "Neutral": "The Budget is broadly in line with what the market expected."}[label]
        txt = lead + " Yields move on the gap between this plan and what was priced in, so the surprise lines matter more than the year-on-year changes below."
    else:
        txt = ("No consensus numbers were supplied, so the table compares the Budget with last year's plan, not with what the market expected. "
               "Read the signals as direction of travel rather than a call on yields.")
    if neg:
        txt += f" The pressure points are {', '.join(a.lower() for a in neg[:3])}."
    if pos:
        txt += f" The offsets are {', '.join(a.lower() for a in pos[:2])}."
    if yld:
        txt += f" The market's own verdict on the day: the 10-year yield moved {yld} bps."
    para(doc, txt)
    show = [list(t) for t in items]
    tbl(doc, ["Factor", "Reading", "Read against", "Signal"], [[a, b, "Consensus" if d == "expectation" else "Last year", c.capitalize()] for a, b, c, d in items],
        widths=[105, 235, 55, 55], sig_cols=(3,), left_cols=(0, 1, 2))
    wk = AN.weekly_supply(detail)
    if wk:
        bullet(doc, f"Spread evenly, gross dated-securities supply is about Rs {wk:,.0f} crore a week. The tenor mix of the issuance calendar, and the share of 10-year-plus paper in particular, matters more for the term premium than the total.")
    bullet(doc, "State development loans, RBI open-market operations, liquidity conditions and index-linked foreign demand sit outside the Budget but decide how much of this supply the market digests at current yields.")
    bullet(doc, "Slippage in tax revenue or disinvestment would surface as extra borrowing or T-bills during the year (see Revenue).")
    if secs.get("borrowing"):
        from .report import add_text
        add_text(doc, secs["borrowing"])
    treasury(doc, year, parsed, detail, label)
    bonds_section(doc, bonds, year)
    return label, score


def treasury(doc, year, parsed, detail, label):
    cfg = json.loads((CFG / "banks.json").read_text())
    C, P = fy(year), fy(year - 1)
    yrs, kinds, r = AN.trend_rows(detail)
    gt = gdp_table()
    nt, rp = (r.get("net_market_borrowings") or [None])[-1], (r.get("repayments") or [None])[-1]
    tb, tbp = (r.get("short_term_borrowings") or [None, None])[-1], (r.get("short_term_borrowings") or [None, None])[-2]
    doc.add_heading("Treasury portfolios and market liquidity", 2)
    if nt and rp:
        gdp = gt.get(year)
        txt = (f"Redemptions of Rs {rp / 1e5:.2f} lakh cr return cash to holders within the year, so much of gross supply is rollover rather than fresh demand. "
               f"The real test for portfolios is the net Rs {nt / 1e5:.2f} lakh cr" + (f", or {nt / gdp * 100:.1f}% of GDP." if gdp else "."))
        if tb is not None and tbp is not None:
            txt += (f" T-bills add Rs {tb:,.0f} crore at the front end after Rs {tbp:,.0f} crore in {P}, " + ("which tightens short-term liquidity at the margin." if tb > tbp + 20000 else "so money-market supply stays light."))
        para(doc, txt)
    rows_ = [[f"{d:g} years"] + [f"{d * s / 100:.2f}%" for s in cfg["shocks_bps"]] for d in cfg["durations"]]
    tbl(doc, ["Portfolio duration"] + [f"+{s} bps" for s in cfg["shocks_bps"]], rows_, widths=[130, 90, 90, 90], left_cols=(0,))
    note(doc, "Mark-to-market loss as a share of the AFS and trading book = modified duration x rise in yields. Illustrative arithmetic, not Budget data; a matching fall in yields gives the same gain. Held-to-maturity holdings are not marked.")
    _img(doc, charts.grouped([f"+{s} bps" for s in cfg["shocks_bps"]], {f"Duration {d:g} years": [d * s / 100 * 1e5 for s in cfg["shocks_bps"]] for d in cfg["durations"]},
                             "Hit to portfolio value from a rise in yields (% of book)", ylabel="% of book", fmt='0.00"%"'))


from .detail import gdp_table  # noqa: E402


# ------------------------------------------------------------------ revenue
def revenue(doc, year, parsed, detail, rev, secs, by_year=None):
    if not rev:
        return
    C, P = fy(year), fy(year - 1)
    over = f"BE-{C} over RE-{P}"
    it = parsed["items"]
    doc.add_heading("Revenue: breakup and how realistic the assumptions are", 1)
    rr = it.get("revenue_receipts", {})
    ng = rev["ngdp"]
    tg = AN.tax_gdp(parsed)
    if rr.get("be_next") and rr.get("re"):
        txt = f"Revenue receipts are budgeted to grow {(rr['be_next'] / rr['re'] - 1) * 100:.1f}% ({over}) against nominal GDP growth of {ng * 100:.1f}%."
        if len(tg) == 2:
            txt += f" Net tax revenue slips to {tg['be_next']:.1f}% of GDP from {tg['re']:.1f}%, " + ("so the Budget leans on growth, not on a higher tax-to-GDP ratio." if tg["be_next"] <= tg["re"] else "so the Budget does assume a higher tax-to-GDP ratio.")
        para(doc, txt)
    rows = rev["rows"]
    tax = [x for x in rows if x["key"] in AN.KEYS]
    gross = next((x for x in rows if x["key"] == "gross_tax_revenue"), None)
    ab = detail.get("abstract") or {}
    if tax:
        cols = [f"Actual-{fy(year-2)}", f"BE-{P}", f"RE-{P}", f"BE-{C}"]
        _img(doc, charts.stacked(cols, {x["label"]: x["vals"] for x in tax}, "Gross tax revenue by source (Rs lakh crore)"))
        doc.add_heading("Tax revenue breakup", 2)
        gtot = gross["vals"][3] if gross else None
        out = []
        for x in tax + [y for y in rows if y["key"] in ("gross_tax_revenue", "net_tax_revenue")]:
            v = x["vals"]
            out.append([x["label"], _lcn(v[2]), _lcn(v[3]), _p(v[3] / gtot) if gtot and x["key"] in AN.KEYS else "", _p(x["g_be"]),
                        "n/a" if x["bu"] is None else f"{x['bu']:.2f}", f"{x['hit'] * 100:.0f}% ({x['hit_n']} yrs)" if x["hit"] else "n/a", x["verdict"]])
        tbl(doc, ["Rs lakh crore", f"RE-{P}", f"BE-{C}", "Share of gross tax", f"Growth, {over}", "Buoyancy", "Actual as % of BE, median", "Verdict"], out,
            widths=[100, 42, 42, 44, 70, 48, 72, 62], sig_cols=(7,), bold_rows=(len(out) - 1, len(out) - 2))
        note(doc, f"Buoyancy = growth in the tax head divided by nominal GDP growth ({ng * 100:.1f}%). 'Actual as % of BE' is the median over the number of years shown in brackets, from the Receipt Budget abstracts. "
                  "The verdict compares the budgeted growth with nominal GDP and with the head's own record.")
        pts = [x for x in tax + [y for y in rows if y["key"] == "net_tax_revenue"] if x["g_be"] is not None]
        cmap = {"Stretch": "C00000", "Realistic": "2E7D32", "Conservative": "B26B00", "n/a": "7F7F7F"}
        _img(doc, charts.growth_vs_gdp([x["label"] for x in pts], [x["g_be"] for x in pts], [cmap[x["verdict"]] for x in pts], ng, f"Budgeted growth, {over}"))
        hits = [x for x in pts if x["hit"]]
        if hits:
            n_ = min(x["hit_n"] for x in hits)
            _img(doc, charts.hit_bars([x["label"] for x in hits], [x["hit"] for x in hits], "Track record: actual collections as % of Budget Estimate",
                                      f"Median of the last {n_}-{max(x['hit_n'] for x in hits)} years for which both the estimate and the actual are available."))
        doc.add_heading("Head by head", 2)
        for x in pts:
            p = doc.add_paragraph(style="List Bullet")
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            r = p.add_run(f"{x['label']}: {x['verdict']}. ")
            r.bold = True
            col = signal_color(x["verdict"])
            if col is not None:
                r.font.color.rgb = col
            rich(p, x["why"] + " " + _comment(x, ng))
        if gross and ab.get("states_share"):
            sh = ab["states_share"]
            nt_ = next((y for y in rows if y["key"] == "net_tax_revenue"), None)
            bullet(doc, f"States receive {sh[3] / gross['vals'][3] * 100:.1f}% of gross tax revenue in {C} (RE-{P}: {sh[2] / gross['vals'][2] * 100:.1f}%), which is why the Centre's net tax growth of {_p(nt_['g_be'] if nt_ else None)} differs from gross growth of {_p(gross['g_be'])}.")
    nt = [x for x in rows if x["key"] in ("dividends_profits", "interest_receipts", "non_tax_revenue", "disinvestment_misc_capital")]
    if nt:
        doc.add_heading("Non-tax and capital receipts", 2)
        out = [[x["label"], _lcn(x["vals"][2]), _lcn(x["vals"][3]), _p(x["g_be"]), f"{x['hit'] * 100:.0f}% ({x['hit_n']} yrs)" if x["hit"] else "n/a", x["verdict"]] for x in nt]
        tbl(doc, ["Rs lakh crore", f"RE-{P}", f"BE-{C}", f"Growth, {over}", "Actual as % of BE, median", "Verdict"], out, widths=[150, 50, 50, 70, 80, 64], sig_cols=(5,))
    st = [x for x in rows if x["verdict"] == "Stretch" and x["key"] in AN.KEYS + ["dividends_profits", "disinvestment_misc_capital"]]
    if st:
        short = 0
        for x in st:
            base = x["vals"][2] * (1 + (x["hist_g"] if x["hist_g"] is not None else ng))
            short += max(x["vals"][3] - base, 0)
        gd, fdn = it.get("gdp", {}).get("be_next"), it.get("fiscal_deficit", {}).get("be_next")
        para(doc, f"The stretch calls are {', '.join(x['label'].lower() for x in st)}. If they grow only at their recent median pace, receipts fall short by about Rs {short:,.0f} crore" +
             (f" ({short / gd * 100:.2f}% of GDP), which would take the {C} deficit to about {(fdn + short) / gd * 100:.2f}% of GDP unless spending is cut." if gd and fdn else "."))
    else:
        para(doc, "No head looks stretched against its own record and nominal GDP growth, so these numbers carry little slippage risk.")
    if by_year:
        _img(doc, charts.long_series(by_year, ["tax_revenue_net", "non_tax_revenue", "revenue_receipts"], "Receipts as % of GDP"))
    if secs.get("receipts"):
        from .report import add_text
        add_text(doc, secs["receipts"])


def _comment(x, ng):
    k = x["key"]
    if x["verdict"] == "Stretch":
        return "The Budget asks for more than recent growth and the pace of the economy support; monthly collections are the thing to watch."
    if x["verdict"] == "Conservative":
        return "The target leaves room to be beaten if activity holds."
    if k == "gst":
        return "Rate rationalisation and the end of the compensation cess shape the base."
    return "That is in line with the pace of the economy."


# ------------------------------------------------------------------ market announcements and sectors
def announcements(doc, year, rows, label=None, score=0):
    doc.add_heading("Financial markets: announcements and likely impact", 1)
    if not rows:
        para(doc, "The Speech text had no proposals that touch capital markets or financial intermediaries directly.")
        return
    easing = [r["theme"] for r in rows if r["signal"] == "Positive"]
    tight = [r["theme"] for r in rows if r["signal"] == "Negative"]
    uniq = lambda xs: list(dict.fromkeys(xs))
    easing, tight = uniq(easing), uniq(tight)
    txt = "Most of what the Speech says on markets eases the cost of investing"
    txt += f": relief on {', '.join(easing[:3])}." if easing else "."
    if tight:
        txt += f" The costlier side is {', '.join(tight[:2])}."
    txt += " Debt-market implications of the borrowing plan are covered in the financing section above."
    para(doc, txt)
    out = []
    for r in sorted(rows, key=lambda r: (r["segment"], r["theme"])):
        up, dn = names_for(r)
        out.append([r["theme"] + "\n" + r["text"], r["segment"], r["signal"], up, dn])
    tbl(doc, ["Announcement", "Segment", "Likely impact", "Likely to benefit", "Likely to be hurt"], out, widths=[190, 55, 50, 105, 104], sig_cols=(2,), left_cols=(0, 3, 4))
    note(doc, "Names are indicative large caps from the Nifty 200 universe. Direction is taken from the wording of each proposal and should be checked against the Finance Bill.")


def sector_table(doc, sect):
    doc.add_heading("Sector impact (Nifty 200 names)", 1)
    if not sect:
        para(doc, "Sector signals need the Budget Speech text.")
        return
    ordered = sorted(sect, key=lambda s: (-abs(s["net"]), -s["mentions"]))
    ups = [s["sector"] for s in ordered if s["signal"] == "Positive"][:3]
    dns = [s["sector"] for s in ordered if s["signal"] == "Negative"][:2]
    txt = ""
    if ups:
        txt += f"The Budget's wording is most supportive for {', '.join(ups)}."
    if dns:
        txt += f" The clearest negatives are {', '.join(dns)}."
    para(doc, (txt.strip() or "The Budget gives no clear direction to most sectors.") + " The table lists the Speech evidence behind each call and the large caps most exposed on either side.")
    out = []
    for s in ordered:
        if s["signal"] == "Neutral" and s["mentions"] < 2:
            continue
        core, watch = ", ".join(s["core"][:5]), ", ".join(s["watch"][:3])
        ev = analyst.third_person(s["top"][0]["text"], 190) if s["top"] else ""
        if s["signal"] == "Negative":
            ben, hurt = watch or "None obvious", core
        elif s["signal"] == "Positive":
            ben, hurt = core, watch or "None obvious"
        else:
            ben, hurt = ", ".join(s["core"][:3]), watch or ", ".join(s["core"][3:5])
        out.append([f"{s['sector']}\n{ev}", s["signal"], ben, hurt])
    tbl(doc, ["Sector and Budget evidence", "Signal", "Likely to benefit", "Likely to be hurt or watch"], out, widths=[200, 50, 127, 127], sig_cols=(1,), left_cols=(0, 2, 3))
    quiet = [s["sector"] for s in sect if s["signal"] == "Neutral" and s["mentions"] < 2]
    if quiet:
        note(doc, "No clear Budget trigger: " + ", ".join(quiet) + ".")
    note(doc, "Signals weigh supportive wording (outlay, incentive, duty cut) against adverse wording (levy, duty rise) in the Speech paragraphs that name a sector. They are a starting point, not a verdict. Names are indicative Nifty 200 large caps; check current index membership.")
