"""Expenditure Profile: major variations (Stmt 2A/2B), transfers to States (Stmt 18), extra-budgetary
resources (Stmt 27)."""
import re

from . import tabular as T

VAR = re.compile(r"^(\d+)\s+(.*?)\s+(\.\.\.|[\d,]+)\s+([\d,]+)\s+\(([+-])\)\s+([\d,]+)")
TOTAL = re.compile(r"^Total(?: Expenditure)?\s+([\d,]+)\s+([\d,]+)\s+\(([+-])\)\s+([\d,]+)")


def _i(t):
    return 0.0 if t == "..." else float(t.replace(",", ""))


def parse_variations(lines) -> dict:
    """Rows: {label, from, to, change}; left half of the page only (right half holds reasons)."""
    rows, cur, total = [], None, None
    for raw in lines:
        line = T.clean(raw)
        m, mt = VAR.match(line), TOTAL.match(line)
        if m:
            sign = 1 if m.group(5) == "+" else -1
            cur = {"label": m.group(2).strip(), "from": _i(m.group(3)), "to": _i(m.group(4)), "change": sign * _i(m.group(6))}
            rows.append(cur)
        elif mt:
            total = {"from": _i(mt.group(1)), "to": _i(mt.group(2)), "change": (1 if mt.group(3) == "+" else -1) * _i(mt.group(4))}
            cur = None
        elif cur and re.match(r"^[\d/()\s.+-]*$", line):
            continue  # footnote numbers beside the table
        elif cur and not re.match(r"^Total|^Statement|^\(in", line, re.I) and len(line) < 40:
            cur["label"] += " " + re.sub(r"\s+\d+$", "", line)
        else:
            cur = None
    for r in rows:
        r["label"] = re.sub(r"\s+\d+$", "", r["label"]).strip()
    return {"rows": rows, "total": total}


def parse_transfers(lines) -> dict:
    out = {}
    for label, n in T.rows(lines, 4, "after"):
        lab = re.sub(r"\s+", " ", label).strip()
        d = dict(zip(["actual", "be", "re", "be_next"], n))
        for k, pat in (("important", r"^I\.\s*Some Important"), ("finance_commission", r"^II\.\s*Finance Commission"),
                       ("other_states", r"^III\.\s*Transfer to States"), ("uts", r"^IV\.\s*Transfer to Delhi"),
                       ("total", r"^Grand Total"), ("css", r"^a Under Centrally Sponsored Schemes \(Revenue\)\^\*"),
                       ("special_assistance_loan", r"^f Special Assistance as Loan"), ("rural_local_bodies", r"^d Grants for Rural local"),
                       ("urban_local_bodies", r"^a Grants for Urban local bodies - Basic"), ("ndrf", r"^b Assistance to States from NDRF"),
                       ("eap_loans", r"^d Externally Aided Projects-Loan")):
            if k not in out and re.search(pat, lab):
                out[k] = d
    return out


def parse_ebr(text: str) -> dict:
    out = {}
    m = re.search(r"^Total\s+([\d,]+\.\d+)\s+([\d,]+\.\d+)\s*$", text, re.M)
    if m:
        out["outstanding"] = {"re": _i(m.group(1)), "be_next": _i(m.group(2))}
    m = re.search(r"REPAYMENTS[\s-]+([\d,]+\.\d+)", text)
    if m:
        out["repayments_be_next"] = _i(m.group(1))
    return out


def _page_with(pdf, pat, first=60):
    for p in pdf.pages[:first]:
        t = p.extract_text() or ""
        if re.search(pat, t, re.I) and "Table of Contents" not in t:
            return p
    return None


def extras(pdf_path) -> dict:
    import pdfplumber
    out = {}
    with pdfplumber.open(pdf_path) as pdf:
        for key, pat in (("variation_be_re", r"Statement 2A\b"), ("variation_re_be", r"Statement 2B\b")):
            p = _page_with(pdf, pat, 15)
            if p:
                out[key] = parse_variations(p.crop((0, 0, p.width * 0.55, p.height)).extract_text().splitlines())
        pg = [p for p in pdf.pages if "STATEMENT 18" in (p.extract_text() or "") and "TOTAL TRANSFER OF RESOURCES" in (p.extract_text() or "")]
        if pg:
            out["transfers"] = parse_transfers(pg[0].extract_text().splitlines())
        pg = [p for p in pdf.pages[250:] if re.search(r"Statement 27\s+Statement of Extra Budgetary", p.extract_text() or "")]
        if pg:
            out["ebr"] = parse_ebr(pg[0].extract_text())
    return out
