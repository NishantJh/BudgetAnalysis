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
from .detail import gdp_table
from .markets import names_for
from .metrics import fy

CFG = Path(__file__).resolve().parents[2] / "configs"


def _img(doc, png):
    from .report import add_image
    add_image(doc, png)


def _shade(cell, hex_):
    from .report import _shade as sh
    sh(cell, hex_)


def para(doc, text, size=11, italic=False, after=4):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(after)
    rich(p, text, size=size, italic=italic)
    return p


def bullet(doc, text, lead=None, size=11):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(2)
    if lead:
        r = p.add_run(lead + " ")
        r.bold, r.font.size = True, Pt(size)
    rich(p, text, size=size)
    return p


def note(doc, text):
    r = doc.add_paragraph().add_run(text)
    r.italic, r.font.size = True, Pt(9)


def tbl(doc, heads, rows, widths=None, size=8.5, sig_cols=(), left_cols=(0,), bold_rows=()):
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
def fiscal(doc, year, parsed, by_year, detail, secs, extras=None):
    from .metrics import SECTIONS
    from .report import GDP_RATIOS, KPIS, RATIOS, add_table
    it = parsed["items"]
    g = it.get("gdp", {})
    C, P = fy(year), fy(year - 1)
    doc.add_heading("Fiscal math", 1)
    design.section_kpis(doc, parsed, *KPIS["fiscal_math"])
    fd, rd_, pd_ = (it.get(k, {}) for k in ("fiscal_deficit", "revenue_deficit", "primary_deficit"))
    ser = S.ratio(by_year, "fiscal_deficit", "gdp") if any("gdp" in p["items"] for p in by_year.values()) else {}
    if fd.get("be_next") and g.get("be_next") and fd.get("re") and g.get("re"):
        c, p = fd["be_next"] / g["be_next"] * 100, fd["re"] / g["re"] * 100
        txt = f"The Budget pegs the {C} fiscal deficit at {c:.1f}% of GDP or {_lc(fd['be_next'])}, against {p:.1f}% in {P} RE."
        if ser:
            pk = max(ser, key=lambda y: ser[y][0])
            txt += f" The ratio has come down {(ser[pk][0] * 100 - c):.1f} pp from the {fy(pk)} peak of {ser[pk][0] * 100:.1f}%."
        para(doc, txt)
    add_table(doc, parsed, year, SECTIONS["fiscal"])
    _img(doc, charts.compare_bars(parsed, year, SECTIONS["fiscal"], "Deficits"))
    if ser:
        doc.add_heading("Deficit path", 2)
        ys = sorted(ser)[-14:]
        rs, ps = S.ratio(by_year, "revenue_deficit", "gdp"), S.ratio(by_year, "primary_deficit", "gdp")
        _img(doc, charts.pct_lines([fy(y) for y in ys], {"Fiscal deficit": [ser[y][0] * 100 for y in ys],
                                                          "Revenue deficit": [rs[y][0] * 100 if y in rs else None for y in ys],
                                                          "Primary deficit": [ps[y][0] * 100 if y in ps else None for y in ys]},
                                   "Deficits as % of GDP"))
    doc.add_heading("Quality of the deficit", 2)
    rows_ = []
    def add(lab, num, den, col):
        a, b = it.get(num, {}).get(col), (it.get(den, {}) if den != "gdp" else g).get(col)
        return None if a is None or not b else a / b
    for lab, num, den in (("Revenue deficit / fiscal deficit", "revenue_deficit", "fiscal_deficit"),
                          ("Capital expenditure / fiscal deficit", "capital_expenditure", "fiscal_deficit"),
                          ("Capital expenditure / total expenditure", "capital_expenditure", "total_expenditure"),
                          ("Interest payments / revenue receipts", "interest_payments", "revenue_receipts"),
                          ("Interest payments / total expenditure", "interest_payments", "total_expenditure"),
                          ("Net tax revenue / GDP", "tax_revenue_net", "gdp"),
                          ("Primary deficit / GDP", "primary_deficit", "gdp")):
        vals = [add(lab, num, den, c) for c in ("actual", "be", "re", "be_next")]
        if any(v is not None for v in vals):
            chg = None if vals[2] is None or vals[3] is None else (vals[3] - vals[2]) * 100
            rows_.append([lab] + [_p(v) for v in vals] + ["n/a" if chg is None else f"{chg:+.1f} pp"])
    tbl(doc, ["Ratio", f"{fy(year-2)} Actual", f"{P} BE", f"{P} RE", f"{C} BE", f"{C} vs {P} RE"], rows_, widths=[170, 55, 55, 55, 55, 70])
    ex, cx, tot = it.get("revenue_deficit", {}), it.get("capital_expenditure", {}), fd
    if all(x.get("be_next") for x in (ex, tot)) and cx.get("be_next"):
        bullet(doc, f"{ex['be_next'] / tot['be_next'] * 100:.0f}% of the {C} borrowing funds revenue spending, and capex equals {cx['be_next'] / tot['be_next'] * 100:.0f}% of the fiscal deficit. A smaller revenue-deficit share means more of the borrowing creates assets.", "Read:")
    ip, nom = it.get("interest_payments", {}), AN.ngdp(year)[0]
    if ip.get("be_next") and ip.get("re") and nom:
        gi = ip["be_next"] / ip["re"] - 1
        bullet(doc, f"Interest payments are budgeted to rise {gi * 100:.1f}% against nominal GDP growth of {nom * 100:.1f}%. " + ("Interest outgrows the economy, which squeezes non-interest spending." if gi > nom else "Interest grows slower than the economy, so the burden eases."), "Read:")
    _img(doc, charts.long_series(by_year, [], "Structure ratios", RATIOS[:2] + RATIOS[3:]))
    tx = it.get("tax_revenue_net", {})
    if tx.get("be_next") and g.get("be_next"):
        doc.add_heading("How fragile is the deficit number?", 2)
        rows_ = []
        for pct in (1, 2, 3):
            gap = tx["be_next"] * pct / 100
            rows_.append([f"Net tax revenue {pct}% short", _n(gap), f"{(fd['be_next'] + gap) / g['be_next'] * 100:.2f}%", f"{gap / g['be_next'] * 100:.2f} pp"])
        gap = g["be_next"] * 0.01
        rows_.append(["Nominal GDP 1% lower (deficit unchanged)", "0", f"{fd['be_next'] / (g['be_next'] - gap) * 100:.2f}%", f"{(fd['be_next'] / (g['be_next'] - gap) - fd['be_next'] / g['be_next']) * 100:.2f} pp"])
        tbl(doc, ["Scenario, no offsetting cut", "Extra borrowing, Rs cr", f"{C} deficit, % of GDP", "Change"], rows_, widths=[210, 90, 90, 60])
        note(doc, "Mechanical sensitivity on Budget numbers; assumes spending is not cut to compensate.")
    if secs.get("fiscal_math"):
        from .report import add_text
        add_text(doc, secs["fiscal_math"])
    bd = (extras or {}).get("fiscal_pct") or {}
    if bd.get("debt_gdp_pct"):
        note(doc, f"Debt-to-GDP stated in the Speech: {bd['debt_gdp_pct']}%.")


# ------------------------------------------------------------------ financing and bond market
def financing(doc, year, parsed, detail, rev, extras, secs, bonds=None):
    from .report_detail import bonds_section
    C, P = fy(year), fy(year - 1)
    fin, brow = AN.financing(detail), AN.borrowing_rows(detail)
    if not fin and not brow:
        return
    doc.add_heading("Financing pattern and the bond market", 1)
    if fin:
        yrs, kinds = fin["years"], fin["kinds"] or [""] * len(fin["years"])
        labs = [_label(y, k) for y, k in zip(yrs, kinds)]
        doc.add_heading("How the fiscal deficit is financed", 2)
        pct = fin["pct"]
        nm = pct["Net G-sec (dated)"]
        para(doc, f"Net dated securities fund {nm[-1]:.0f}% of the {C} fiscal deficit, compared with {nm[-2]:.0f}% in {P} RE and a {min(nm):.0f}-{max(nm):.0f}% range over the past {len(yrs)} years. "
                  f"Small savings fund {pct['Small savings (net)'][-1]:.0f}% and T-bills {pct['T-bills / short-term'][-1]:.0f}%; the remainder ({pct['Other (cash balance, external, etc.)'][-1]:.0f}%) is cash balance, external loans and other liabilities.")
        _img(doc, charts.stacked_pct(labs, pct, "Financing of the fiscal deficit (% of deficit)"))
        rows_ = [[k] + [_n(v) for v in vs] for k, vs in fin["abs"].items()] + [["Fiscal deficit"] + [_n(v) for v in fin["fd"]]]
        tbl(doc, ["Rs crore"] + labs, rows_, size=7, bold_rows=(len(rows_) - 1,))
        note(doc, "Source: Receipt Budget, Annex 1. 'Other' is the residual after net G-secs, small savings and short-term borrowings.")
    if brow:
        yrs, kinds, rws = brow
        labs = [_label(y, k) for y, k in zip(yrs, kinds or [""] * len(yrs))]
        doc.add_heading("Market borrowing: the full table", 2)
        fmt = lambda v, f: ("n/a" if v is None else _n(v)) if f == "n" else _p(v)
        tbl(doc, ["Item"] + labs, [[a] + [fmt(v, f) for v in b] for a, b, f in rws], size=7, widths=[118] + [40] * len(yrs),
            bold_rows=(0, 4))
        note(doc, "Source: Receipt Budget, Annex 1; GDP as in the Budget at a Glance. Net = gross less repayments. Switching is bond swaps that do not add to net supply.")
        r = {a: b for a, b, _ in rws}
        gr, rp, nt = r["Gross market borrowings (Rs crore)"], r.get("Less: repayments"), r.get("Net market borrowings (Rs crore)")
        _img(doc, charts.grouped(labs, {"Gross": gr, "Repayments": rp or [], "Net": nt or []}, "Gross, repayments and net G-sec borrowing"))
        nf, ng = r.get("Net G-sec as % of fiscal deficit"), r.get("Net as % of GDP")
        if nf and ng:
            _img(doc, charts.pct_lines(labs, {"Net G-sec, % of fiscal deficit": [v * 100 if v else None for v in nf]}, "Reliance on the G-sec market", ylabel="% of fiscal deficit"))
            _img(doc, charts.pct_lines(labs, {"Net G-sec borrowing, % of GDP": [v * 100 if v else None for v in ng], "Gross, % of GDP": [v * 100 if v else None for v in r.get("Gross as % of GDP", [None] * len(labs))]}, "G-sec supply as % of GDP"))
    items, label, score = AN.scorecard(year, parsed, detail, rev, extras)
    doc.add_heading("How the bond market is likely to read it", 2)
    wk = AN.weekly_supply(detail)
    tone = {"Supportive": "The numbers lean supportive for G-secs.", "Cautious": "The numbers lean cautious for G-secs.", "Neutral": "The numbers are balanced for G-secs."}[label]
    para(doc, f"{tone} Of {len(items)} tests, {sum(1 for *_, s in items if s == 'positive')} read positive and {sum(1 for *_, s in items if s == 'negative')} negative.")
    tbl(doc, ["Test", "Reading", "Bond signal"], [[a, b, {"positive": "Positive", "negative": "Negative", "neutral": "Neutral"}[c]] for a, b, c in items],
        widths=[110, 300, 55], sig_cols=(2,), left_cols=(0, 1))
    _img(doc, charts.diverging([a for a, _, _ in items], [{"positive": 1, "negative": -1, "neutral": 0}[c] for _, _, c in items], "Bond-market scorecard (+1 supportive, -1 adverse)", "Signal"))
    if wk:
        bullet(doc, f"Spread evenly, gross dated-securities supply works out to about Rs {wk:,.0f} crore a week. The issuance calendar, especially the share of 10-year-plus paper, will drive the term premium.", "Supply:")
    bullet(doc, "State development loans, RBI open-market operations, liquidity conditions and index-linked foreign demand are not in the Budget but decide how much of this supply the market can absorb at current yields.", "Watch:")
    bullet(doc, "Any slippage in tax revenue or disinvestment (see the revenue section) would show up as higher borrowing or T-bill supply during the year.", "Risk:")
    if secs.get("borrowing"):
        from .report import add_text
        add_text(doc, secs["borrowing"])
    bonds_section(doc, bonds, year)
    return label, score


# ------------------------------------------------------------------ banks
def banks(doc, year, parsed, detail, label, score, bank_paras):
    cfg = json.loads((CFG / "banks.json").read_text())
    C, P = fy(year), fy(year - 1)
    yrs, kinds, r = AN.trend_rows(detail)
    it = parsed["items"]
    doc.add_heading("Bank treasuries and operations", 1)
    nt, ntp = (r.get("net_market_borrowings") or [None, None])[-1], (r.get("net_market_borrowings") or [None, None])[-2]
    rp = (r.get("repayments") or [None])[-1]
    gb = (r.get("gross_market_borrowings") or [None])[-1]
    doc.add_heading("Treasury", 2)
    if nt:
        lo, hi = (nt * s / 100 for s in cfg["bank_share_of_gsec_pct"])
        txt = f"Net G-sec supply of {_lc(nt)} compares with {_lc(ntp)} in {P} RE. If banks absorb {cfg['bank_share_of_gsec_pct'][0]}-{cfg['bank_share_of_gsec_pct'][1]}% of it, as an illustrative assumption, banks must add Rs {lo / 1e5:.1f}-{hi / 1e5:.1f} lakh cr of G-secs"
        if rp:
            txt += f", while Rs {rp / 1e5:.2f} lakh cr of redemptions returns cash to holders for reinvestment"
        para(doc, txt + ". Bond-market tone: " + f"{label.lower()} (score {score:+d}).")
    doc.add_heading("Mark-to-market sensitivity of the AFS and trading book", 2)
    tbl(doc, ["Portfolio duration"] + [f"+{s} bps" for s in cfg["shocks_bps"]], AN.mtm_table(cfg), widths=[110, 80, 80, 80], left_cols=(0,))
    note(doc, "Loss as % of the AFS + HFT book = modified duration x yield rise. Illustrative maths, not Budget data. A matching fall in yields gives the same gain.")
    _img(doc, charts.grouped([f"+{s} bps" for s in cfg["shocks_bps"]],
                             {f"Duration {d:g} yrs": [d * s / 100 * 1e5 for s in cfg["shocks_bps"]] for d in cfg["durations"]},
                             "Treasury hit from a yield rise, % of AFS + HFT book", ylabel="% of book"))
    sg = "Positive" if score >= 2 else "Negative" if score <= -2 else "Neutral"
    rows_ = []
    for gp in cfg["groups"]:
        if gp["group"].startswith("Insurers"):
            s2 = "Mixed"
        else:
            s2 = sg
        rows_.append([gp["group"], ", ".join(gp["names"]), gp["treasury"], s2])
    doc.add_heading("Who feels the treasury impact", 2)
    tbl(doc, ["Group", "Nifty 200 names", "Treasury read", "Bond-view signal"], rows_, widths=[80, 130, 190, 50], sig_cols=(3,), left_cols=(0, 1, 2), size=8)
    note(doc, "Names are indicative large caps from the Nifty 200 universe; check current constituents. Signal follows the bond-market scorecard (positive = yields likely to ease or stay put).")
    doc.add_heading("Operations: what the Budget changes for lending and deposits", 2)
    rows_ = []
    cx, ec = it.get("capital_expenditure", {}), None
    if cx.get("be_next") and cx.get("re"):
        gcx = cx["be_next"] / cx["re"] - 1
        rows_.append(["Central capex", f"Rs {cx['be_next'] / 1e5:.2f} lakh cr, {gcx * 100:+.1f}% vs {P} RE", "Infra and capital-goods loan demand; PSU bank credit", "Positive" if gcx > 0.08 else "Neutral"])
    ss, ssp = (r.get("small_savings_net") or [None, None])[-1], (r.get("small_savings_net") or [None, None])[-2]
    if ss and ssp:
        rows_.append(["Small savings", f"Net Rs {ss / 1e5:.2f} lakh cr vs Rs {ssp / 1e5:.2f} lakh cr in RE", "Competes with bank deposits; lower inflows help deposit mobilisation", "Positive" if ss < ssp * 0.95 else "Neutral" if ss < ssp * 1.05 else "Negative"])
    tb = (r.get("short_term_borrowings") or [None])[-1]
    if tb:
        rows_.append(["T-bill issuance", f"Net Rs {tb:,.0f} crore in {C}", "Short-end supply; money-market rates and liquidity management", "Neutral"])
    ip, rr = it.get("interest_payments", {}), it.get("revenue_receipts", {})
    if ip.get("be_next") and rr.get("be_next"):
        rows_.append(["Interest burden", f"{ip['be_next'] / rr['be_next'] * 100:.1f}% of revenue receipts", "Limits fiscal room for credit-support schemes and recapitalisation", "Neutral"])
    di = it.get("disinvestment", {})
    if di.get("be_next") and di.get("re"):
        rows_.append(["Disinvestment target", f"Rs {di['be_next']:,.0f} cr vs Rs {di['re']:,.0f} cr in RE", "Possible PSU bank and insurer stake sales; supply overhang in PSU names", "Mixed"])
    tbl(doc, ["Budget signal", "What the numbers say", "Channel to banks", "Read"], rows_, widths=[80, 150, 185, 40], sig_cols=(3,), left_cols=(0, 1, 2), size=8)
    if bank_paras:
        doc.add_heading("Banking and credit announcements in the Speech", 2)
        for t in bank_paras[:8]:
            bullet(doc, analyst.third_person(t["text"], 260))
    doc.add_heading("Who feels the operating impact", 2)
    tbl(doc, ["Group", "Nifty 200 names", "Operations read"], [[g["group"], ", ".join(g["names"]), g["ops"]] for g in cfg["groups"]], widths=[80, 150, 220], left_cols=(0, 1, 2), size=8)


BANK_RX = None


def bank_paragraphs(speech: str | None):
    import re
    from .highlights import ACTION, split_paras
    if not speech:
        return []
    rx = re.compile(r"\b(bank(?:s|ing)?|NBFC|credit guarantee|microfinance|deposit|recapitali[sz]ation|IBC|SARFAESI|Mudra|Kisan Credit|interest subvention|lending|loans?|financial inclusion|UPI|insurance|priority sector)\b", re.I)
    out = [(len(rx.findall(p)), n, p) for n, p in split_paras(speech) if len(p) > 70 and ACTION.search(p) and rx.search(p)]
    out.sort(key=lambda t: -t[0])
    return [{"para": n, "text": p} for _, n, p in out[:8]]


# ------------------------------------------------------------------ revenue
def revenue(doc, year, parsed, detail, rev, secs):
    from .report_detail import table as dtable
    if not rev:
        return
    C, P = fy(year), fy(year - 1)
    it = parsed["items"]
    doc.add_heading("Revenue: breakup and how realistic the assumptions are", 1)
    design.section_kpis(doc, parsed, ["tax_revenue_net", "non_tax_revenue", "revenue_receipts"], ["Net tax revenue", "Non-tax revenue", "Revenue receipts"])
    rr = it.get("revenue_receipts", {})
    ng = rev["ngdp"]
    tg = AN.tax_gdp(parsed)
    if rr.get("be_next") and rr.get("re"):
        txt = f"Revenue receipts are budgeted at {_lc(rr['be_next'])}, up {(rr['be_next'] / rr['re'] - 1) * 100:.1f}% on {P} RE, against nominal GDP growth of {ng * 100:.1f}%."
        if len(tg) == 2:
            txt += f" Net tax revenue is {tg['be_next']:.1f}% of GDP, against {tg['re']:.1f}% in {P} RE."
        para(doc, txt)
    rows = rev["rows"]
    tax = [x for x in rows if x["key"] in AN.KEYS]
    gross = next((x for x in rows if x["key"] == "gross_tax_revenue"), None)
    ab = detail.get("abstract") or {}
    if tax:
        cols = [f"{fy(year-2)} Actual", f"{P} BE", f"{P} RE", f"{C} BE"]
        _img(doc, charts.stacked(cols, {x["label"]: x["vals"] for x in tax}, "Gross tax revenue by source (Rs lakh crore)"))
        doc.add_heading("Tax revenue breakup", 2)
        gtot = gross["vals"][3] if gross else None
        out = []
        for x in tax + [y for y in rows if y["key"] in ("gross_tax_revenue", "net_tax_revenue")]:
            v = x["vals"]
            out.append([x["label"], _n(v[2]), _n(v[3]), _p(v[3] / gtot) if gtot and x["key"] in AN.KEYS else "", _p(x["g_re"]), _p(x["g_be"]),
                        "n/a" if x["bu"] is None else f"{x['bu']:.2f}", _p(x["hit"], 0) if x["hit"] else "n/a", x["verdict"]])
        tbl(doc, ["Rs crore", f"{P} RE", f"{C} BE", "Share of gross", f"{P} RE growth", f"{C} BE growth", "Buoyancy", "Actual / BE, median", "Verdict"], out,
            widths=[100, 50, 50, 38, 42, 42, 40, 44, 52], size=7.5, sig_cols=(8,), bold_rows=(len(out) - 1, len(out) - 2))
        note(doc, f"Buoyancy = BE growth / nominal GDP growth ({ng * 100:.1f}%). 'Actual / BE' is the median of recent years from Receipt Budget abstracts. Verdict compares BE growth with nominal GDP and each head's own track record.")
        pts = [x for x in tax + [y for y in rows if y["key"] == "net_tax_revenue"] if x["g_be"] is not None]
        cmap = {"Stretch": "#C00000", "Realistic": "#2E7D32", "Conservative": "#B26B00", "n/a": "#7F7F7F"}
        _img(doc, charts.growth_vs_gdp([x["label"] for x in pts], [x["g_be"] for x in pts], [cmap[x["verdict"]] for x in pts], ng, f"{C} BE growth assumption by tax head"))
        hits = [x for x in pts if x["hit"]]
        _img(doc, charts.hit_bars([x["label"] for x in hits], [x["hit"] for x in hits], "Track record: actual collections vs Budget Estimate"))
        doc.add_heading("Head-by-head view", 2)
        for x in pts:
            p = doc.add_paragraph(style="List Bullet")
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(f"{x['label']}: {x['verdict']}. ")
            r.bold, r.font.size = True, Pt(11)
            col = signal_color(x["verdict"])
            if col is not None:
                r.font.color.rgb = col
            rich(p, x["why"] + " " + _comment(x, ng), size=11)
        ss = next((x for x in rows if x["key"] == "gross_tax_revenue"), None)
        if ss and ab.get("states_share"):
            sh = ab["states_share"]
            bullet(doc, f"States receive {sh[3] / ss['vals'][3] * 100:.1f}% of gross tax revenue in {C} BE (RE: {sh[2] / ss['vals'][2] * 100:.1f}%), which is why the Centre's net tax growth of {_p(next((y['g_be'] for y in rows if y['key'] == 'net_tax_revenue'), None))} can differ from gross growth of {_p(ss['g_be'])}.", "Devolution:")
    nt = [x for x in rows if x["key"] in ("dividends_profits", "interest_receipts", "non_tax_revenue", "disinvestment_misc_capital")]
    if nt:
        doc.add_heading("Non-tax and capital receipts", 2)
        out = [[x["label"], _n(x["vals"][2]), _n(x["vals"][3]), _p(x["g_be"]), _p(x["hit"], 0) if x["hit"] else "n/a", x["verdict"]] for x in nt]
        tbl(doc, ["Rs crore", f"{P} RE", f"{C} BE", "BE growth", "Actual / BE, median", "Verdict"], out, widths=[150, 60, 60, 55, 60, 55], sig_cols=(5,), size=8)
    st = [x for x in rows if x["verdict"] == "Stretch" and x["key"] in AN.KEYS + ["dividends_profits", "disinvestment_misc_capital"]]
    if st:
        short = 0
        for x in st:
            base = x["vals"][2] * (1 + (x["hist_g"] if x["hist_g"] is not None else ng))
            short += max(x["vals"][3] - base, 0)
        gd = it.get("gdp", {}).get("be_next")
        fdn = it.get("fiscal_deficit", {}).get("be_next")
        para(doc, f"Stretch calls: {', '.join(x['label'].lower() for x in st)}. If these grow only at their recent median pace, receipts fall short by about Rs {short:,.0f} crore" + (f" ({short / gd * 100:.2f}% of GDP), which would lift the {C} deficit to about {(fdn + short) / gd * 100:.2f}% of GDP without spending cuts." if gd and fdn else "."))
    else:
        para(doc, "No head looks stretched against its own record and nominal GDP growth, so the revenue plan carries limited slippage risk on these numbers.")
    if secs.get("receipts"):
        from .report import add_text
        add_text(doc, secs["receipts"])


def _comment(x, ng):
    k = x["key"]
    if x["verdict"] == "Stretch":
        return "The Budget asks for more than recent growth and the economy's pace support; watch monthly collections."
    if x["verdict"] == "Conservative":
        return "The Budget leaves room to beat the target if activity holds."
    if k == "gst":
        return "Rate rationalisation and the end of the compensation cess drive the base."
    return "In line with the economy's pace."


# ------------------------------------------------------------------ market announcements
def announcements(doc, year, rows, label, score):
    doc.add_heading("Financial markets: announcements and likely impact", 1)
    para(doc, f"The bond-market scorecard reads {label.lower()} (score {score:+d}); see the financing section. The Speech announcements below are ranked by the number of hard figures they carry. Direction reflects the wording of each proposal.")
    if not rows:
        para(doc, "No capital-market or financial-sector proposals were found in the Speech text.")
        return
    out = []
    for r in rows:
        up, dn = names_for(r)
        out.append([r["theme"] + "\n" + r["text"], r["segment"], r["signal"], up, dn])
    tbl(doc, ["Announcement", "Segment", "Likely impact", "Likely to benefit", "Likely to be hurt"], out, widths=[200, 52, 45, 85, 85], sig_cols=(2,), left_cols=(0, 3, 4), size=8)
    note(doc, "Names are indicative large caps from the Nifty 200 universe. The first line of each cell is the theme; direction is rule-based from the proposal's wording and should be checked against the Finance Bill.")
    seen = {}
    for r in rows:
        seen.setdefault(r["theme"], 0)
        seen[r["theme"]] += {"Positive": 1, "Negative": -1}.get(r["signal"], 0)
    _img(doc, charts.diverging(list(seen), list(seen.values()), "Net direction of announcements by theme", "Positive minus negative proposals"))


def sector_table(doc, sect):
    doc.add_heading("Sector impact (Nifty 200 names)", 1)
    if not sect:
        para(doc, "Sector signals need the Budget Speech text.")
        return
    live = [s for s in sect if s["signal"] != "Neutral"]
    para(doc, f"The Speech touches {len(sect)} sectors. {sum(1 for s in sect if s['signal'] == 'Positive')} read positive, {sum(1 for s in sect if s['signal'] == 'Negative')} negative and {sum(1 for s in sect if s['signal'] == 'Mixed')} mixed on the wording of the measures that mention them.")
    ordered = sorted(sect, key=lambda s: (-abs(s["net"]), -s["mentions"]))
    _img(doc, charts.diverging([s["sector"] for s in ordered[:20]], [s["net"] for s in ordered[:20]], "Net Budget signal by sector (supportive minus adverse mentions)", "Net mentions"))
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
        out.append([f"{s['sector']}\n{ev}", s["signal"], f"{s['mentions']} ({s['pos']}+/{s['neg']}-)", ben, hurt])
    tbl(doc, ["Sector and Budget evidence", "Signal", "Mentions", "Likely to benefit", "Likely to be hurt / watch"], out, widths=[190, 42, 42, 98, 95], sig_cols=(1,), left_cols=(0, 3, 4), size=8)
    quiet = [s["sector"] for s in sect if s["signal"] == "Neutral" and s["mentions"] < 2]
    if quiet:
        note(doc, "Little Budget trigger: " + ", ".join(quiet) + ".")
    note(doc, "Signals count supportive words (outlay, incentive, duty cut) against adverse ones (levy, duty rise) in the Speech paragraphs that mention a sector. They are a starting point, not a verdict. Names are indicative Nifty 200 large caps; check current index membership.")
