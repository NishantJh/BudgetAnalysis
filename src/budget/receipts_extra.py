"""More Receipt Budget tables: cess/surcharge lines, Annex 2 (10-yr tax/non-tax), state-wise
tax shares (Annex 4/4A/4B), unrealised taxes (Annex 5), NTR arrears (Annex 6), tax incentives
(Annex 7 headlines), NSSF (Annex 8) and Annex 14 (market loans / bonds due for discharge)."""
import re

from . import tabular as T

NIL = "…"


def _fix(lines):
    return [l.replace(NIL, "...") for l in lines]


# ---- cess, surcharge, GST compensation cess (Tax Revenue pages) ----
CODE = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+(.*)$")
CESS = re.compile(r"cess|surcharge|levy|compensation", re.I)


def parse_taxlines(lines) -> list[dict]:
    ls = [T.clean(l) for l in _fix(lines)]
    out = []
    for i, line in enumerate(ls):
        m = CODE.match(line)
        if not m:
            continue
        r = T.split_row(m.group(2), 5)
        if not r or not re.fullmatch(r"\d{4}", str(int(r[1][0])).zfill(4)) or r[1][0] != int(r[1][0]):
            continue
        label = r[0]
        nxt = ls[i + 1] if i + 1 < len(ls) else ""
        if not (CESS.search(label) or (not CODE.match(nxt) and len(nxt) < 40 and CESS.search(nxt) and not T.split_row(nxt, 1))):
            continue
        if not CESS.search(label):
            label += " " + nxt
        out.append({"code": m.group(1), "label": label, "head": f"{int(r[1][0]):04d}",
                    "actual": r[1][1], "be": r[1][2], "re": r[1][3], "be_next": r[1][4]})
    return out


def taxlines(pdf_path) -> list[dict]:
    pages = T.pdf_pages_with(pdf_path, r"Tax Revenue Major Head")
    return parse_taxlines([l for p in pages for l in p.splitlines()])


# ---- Annex 2 ----
def parse_annex2(lines) -> dict:
    ls = _fix(lines)
    years = None
    for raw in ls:
        t = T.clean(raw).split()
        if len(t) == 10 and all(re.fullmatch(r"\d{4}-\d{2}", x) for x in t):
            years = [int(x[:4]) for x in t]
            break
    if not years:
        return {}
    keys = [("gross_tax_revenue", r"Total Gross Tax Revenue"), ("states_share", r"8\. Less-States"),
            ("nccf_ndrf", r"9\. Less-NCCF"), ("net_tax_revenue", r"B\. Net-Centre"),
            ("service_tax", r"a\. Service Tax$"), ("other_taxes", r"6\. Other Taxes"),
            ("ntr_interest", r"2\. Interest Receipts$"), ("ntr_dividends", r"3\. Dividends"),
            ("ntr_economic_services", r"6\. Economic Services$"), ("non_tax_revenue", r"Total - Non Tax"),
            ("revenue_receipts", r"Total-Revenue Receipts")]
    rs = T.rows(ls, 10, "before")
    out = {}
    for label, nums in rs:
        lab = re.sub(r"\s+", " ", label)
        for k, pat in keys:
            if k not in out and re.search(pat, lab, re.I):
                out[k] = nums
    return {"years": years, "rows": out}


def annex2(pdf_path) -> dict:
    p = T.pdf_pages_with(pdf_path, r"ANALYSIS OF TAX AND NON-TAX REVENUE RECEIPTS INCLUDED", limit=1)
    return parse_annex2(p[0].splitlines()) if p else {}


# ---- Annex 4 / 4A / 4B ----
STATE = re.compile(r"^(\d+)\s+([A-Za-z][A-Za-z&.\s]*?)\s+(-?\d[\d.,\-\s]*)$")


def parse_states(lines) -> dict:
    out, total = [], None
    for raw in lines:
        line = T.clean(raw)
        m = STATE.match(line)
        if m:
            nums = [T.num(t) for t in m.group(3).split() if T.NUMTOK.match(t)]
            if len(nums) >= 8:
                out.append({"state": m.group(2).strip(), "share": nums[0], "gross": nums[7], "last": nums[-1]})
            continue
        if line.upper().startswith("TOTAL "):
            nums = [T.num(t) for t in line.split()[1:] if T.NUMTOK.match(t)]
            if len(nums) >= 8:
                total = {"share": nums[0], "corporation_tax": nums[1], "income_tax": nums[2], "cgst": nums[3],
                         "customs": nums[4], "excise": nums[5], "other": nums[6], "gross": nums[7], "last": nums[-1]}
    return {"states": out, "total": total}


def states(pdf_path) -> dict:
    res = {}
    for key, pat in (("be", r"ANNEX-?\s*4\s+STATEMENT SHOWING STATE-WISE"), ("re", r"ANNEX\s*-\s*4A\s+STATEMENT SHOWING STATE-WISE"),
                     ("actual", r"ANNEX\s*-\s*4B\s+STATEMENT SHOWING STATE-WISE")):
        pg = T.pdf_pages_with(pdf_path, pat, limit=1)
        if pg:
            res[key] = parse_states(pg[0].splitlines())
    return res


# ---- Annex 5, 6, 8, 7 headlines ----
def parse_unrealised(lines) -> dict:
    for raw in lines:
        line = T.clean(raw)
        if line.startswith("Total "):
            n = [T.num(t) for t in line.split()[1:] if T.NUMTOK.match(t)]
            if len(n) == 11:
                return {"disputed": n[4], "not_disputed": n[9], "total": n[10]}
    return {}


def parse_arrears(lines) -> dict:
    for raw in lines:
        line = T.clean(raw)
        if line.startswith("Total [1+2+3+4]"):
            n = [T.num(t) for t in line.split() if T.NUMTOK.match(t)]
            n = n[-6:]
            return dict(zip(["y0_1", "y1_2", "y2_3", "y3_5", "over5", "total"], n))
    return {}


def parse_nssf(lines) -> dict:
    out = {}
    for raw in lines:
        line = T.clean(raw)
        for k, pat in (("total_deposits", r"^TOTAL DEPOSITS"), ("net_collection", r"^Net collection during the year")):
            r = T.split_row(line, 3)
            if r and re.match(pat, line, re.I):
                out[k] = dict(zip(["actual", "re", "be_next"], r[1]))
    return out


def parse_incentives(text: str) -> dict:
    """Headline totals of Annex 7: {key: [prev_year, cur_year]}."""
    out = {}
    chunks = re.split(r"\n(?=Table [1-7]:|Table I:)", text)
    for ch in chunks:
        head = ch[:80]
        tot = None
        for raw in ch.splitlines():
            line = T.clean(raw)
            if re.match(r"^TOTAL REVENUE FORGONE", line):
                r = T.split_row(line, 2)
                if r:
                    out["corporate_net"] = r[1]
            elif re.match(r"^TOTAL \d", line):
                r = T.split_row(line, 2)
                if r:
                    tot = r[1]
        key = ({"Table 5": "corporate_gross", "Table 6": "firms", "Table 7": "individuals"}).get(head[:7])
        if key and tot:
            out[key] = tot
    for raw in text.splitlines():
        line = T.clean(raw)
        for k, pre in (("customs_bcd_gap", "A. On account of BCD"), ("customs_unconditional", "A.1 Unconditional"),
                       ("customs_fta", "A.2 FTA"), ("customs_conditional_net", "B. Revenue foregone"),
                       ("customs_export_schemes", "C. Revenue impact on account of input")):
            if line.startswith(pre):
                r = T.split_row(line, 2)
                if r:
                    out[k] = r[1]
    return out


def _all(pdf_path, pat, limit=None):
    return [l for p in T.pdf_pages_with(pdf_path, pat, limit=limit) for l in p.splitlines()]


def misc(pdf_path) -> dict:
    out = {}
    out["unrealised"] = parse_unrealised(_all(pdf_path, r"TAX REVENUES RAISED BUT NOT REALISED", 1))
    out["arrears"] = parse_arrears(_all(pdf_path, r"ARREARS OF NON-TAX REVENUE", 1))
    out["nssf"] = parse_nssf(_all(pdf_path, r"SOURCES AND APPLICATION OF NATIONAL SMALL SAVINGS", 1))
    pages = T.pdf_pages_with(pdf_path, r"Revenue Impact|REVENUE FORGONE|Tax Incentives|Deduction")
    out["incentives"] = parse_incentives("\n".join(pages))
    return out


# ---- Annex 14: market loans / special securities due for discharge ----
RED = re.compile(r"^(?:(\d+)\s+)?(.*?)\s*(\d{2}-[A-Za-z]{3}-\d{4})\s+([\d,]+\.\d+)$")


def parse_redemptions(lines) -> dict:
    ls = [T.clean(l) for l in lines]
    rows, special, tot = [], False, {}
    for line in ls:
        if re.match(r"^B\.\s*Government of India Special", line, re.I):
            special = True
        m = RED.match(line)
        if m and "%" in m.group(2):
            rows.append({"security": m.group(2).strip(), "date": m.group(3), "amount": T.num(m.group(4)),
                         "special": special or "spl" in m.group(2).lower()})
            continue
        for k, pat in (("market_loans", r"^\d+\s+Total Market Loans"), ("switching_buyback", r"^\d+\s+Provision for Switching"),
                       ("total_market", r"^\d+\s+Total \(12\+13\)")):
            r = T.split_row(line, 1)
            if r and re.match(pat, line):
                tot[k] = r[1][0]
    for i, line in enumerate(ls):
        if re.match(r"^\(Mkt\. Loans\+GoI Spl sec\)", line):
            r = T.split_row(line, 1)
            if r:
                tot["total_repayments"] = r[1][0]
    return {"rows": rows, "totals": tot}


def annex14(pdf_path) -> dict:
    import pdfplumber
    with pdfplumber.open(pdf_path) as pdf:
        lines = [l for p in pdf.pages for l in (p.extract_text() or "").splitlines()]
    return parse_redemptions(lines)


def schedule_by_month(rows) -> list[tuple[str, float]]:
    """Redemptions summed by calendar month in date order."""
    from datetime import datetime
    agg = {}
    for r in rows:
        d = datetime.strptime(r["date"], "%d-%b-%Y")
        agg[d.strftime("%Y-%m")] = agg.get(d.strftime("%Y-%m"), 0) + r["amount"]
    return [(datetime.strptime(k, "%Y-%m").strftime("%b %Y"), v) for k, v in sorted(agg.items())]


def extras(receipt_pdf=None, annex14_pdf=None) -> dict:
    out = {}
    if receipt_pdf:
        out["taxlines"] = taxlines(receipt_pdf)
        out["annex2"] = annex2(receipt_pdf)
        out["states"] = states(receipt_pdf)
        out.update(misc(receipt_pdf))
    if annex14_pdf:
        out["redemptions"] = annex14(annex14_pdf)
    return out
