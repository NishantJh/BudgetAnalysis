"""Expenditure Profile Statement 1 (Summary of Expenditure): composition of spending.

Each row has 12 numbers: for Actual, BE, RE, next BE -> Revenue, Capital, Total ('...' = nil).
Output per key: {actual, be, re, be_next} of Total, plus *_capital variants.
"""
import re
from pathlib import Path

ROWS = {
    "central_expenditure": r"^1\.\s*Central Expenditure",
    "establishment": r"^2\.\s*Establishment",
    "central_sector_schemes": r"^3\.\s*Central Sector Schemes",
    "other_central_expenditure": r"^4\.\s*Other Central Expenditure",
    "transfers": r"^5\.\s*Transfers",
    "centrally_sponsored_schemes": r"^6\.\s*Centrally Sponsored Schemes",
    "finance_commission_transfers": r"^7\.\s*Finance Commission Transfers",
    "other_transfers": r"^8\.\s*Other Transfers",
    "total_through_budget": r"^9\.\s*Total Expenditure through Budget\b",
}
TOK = re.compile(r"-?[\d,]+(?:\.\d+)?|\.\.\.")
LABELS = {k: k.replace("_", " ").title() for k in ROWS}


def _num(t):
    return 0.0 if t == "..." else float(t.replace(",", ""))


def parse_lines(lines) -> dict:
    out = {}
    for raw in lines:
        line = re.sub(r"\s+", " ", re.sub(r"[^\x00-\x7f]", " ", raw)).strip()
        for key, pat in ROWS.items():
            if key in out or not re.match(pat, line, re.I):
                continue
            toks = TOK.findall(re.sub(r"^\d+\.", "", line, count=1))
            toks = [t for t in toks if t != "..." or True]
            # drop numbers embedded in the label, e.g. '(2+3+4)' digits
            nums = [_num(t) for t in toks][-12:]
            if len(nums) == 12:
                cols = ["actual", "be", "re", "be_next"]
                out[key] = {c: nums[i * 3 + 2] for i, c in enumerate(cols)}
                out[key + "_capital"] = {c: nums[i * 3 + 1] for i, c in enumerate(cols)}
    return out


def find_statement1(pdf_path: Path) -> dict:
    import pdfplumber
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages[:20]:
            text = page.extract_text() or ""
            if re.search(r"SUMMARY OF EXPENDITURE", text) and "Statement 1" in text.title().replace("STATEMENT", "Statement"):
                r = parse_lines(text.splitlines())
                if len(r) >= 8:
                    return r
    return {}


# ---- Statements 3, 4A, 4B, 7 (ministries, schemes, subsidies) ----
from . import tabular as T  # noqa: E402

COLS4 = ["actual", "be", "re", "be_next"]


def _totals(nums12):
    return {c: nums12[i * 3 + 2] for i, c in enumerate(COLS4)}


def parse_demands(lines) -> list[dict]:
    """Statement 3/4A/4B: 'Demand No. N <12 nums>' then the ministry name on the next line."""
    out = []
    ls = [T.clean(l) for l in lines]
    for i, line in enumerate(ls):
        m = re.match(r"^Demand ?No\.? (\d+)\s+(.*)$", line, re.I)
        if not m:
            continue
        r = T.split_row(m.group(2), 12)
        if not r or r[0]:
            continue
        name = ls[i + 1] if i + 1 < len(ls) else ""
        out.append({"demand": int(m.group(1)), "name": name, **_totals(r[1])})
    return out


def parse_schemes(lines) -> list[dict]:
    """Numbered scheme rows with 12 numbers; name continues on following text lines."""
    rs = T.rows([l for l in lines if not re.match(r"^\s*Demand ?No", l, re.I)], 12, "after")
    out = []
    for label, nums in rs:
        m = re.match(r"^(\d+)\.\s*(.*)$", label)
        if m:
            out.append({"name": m.group(2).strip(), **_totals(nums)})
    return out


def parse_subsidies(lines) -> dict:
    """Statement 7: major heads (unnumbered rows with 4 numbers) and Grand Total."""
    rs = T.rows(lines, 4, "after")
    majors, total = {}, None
    for label, nums in rs:
        lab = re.sub(r"\s+", " ", label).strip()
        d = dict(zip(COLS4, nums))
        if lab.lower().startswith("grand total"):
            total = d
        elif lab in ("Food", "Fertiliser", "Petroleum", "Interest Subsidies", "Other Subsidies"):
            majors[lab] = d
    return {"majors": majors, "total": total}


def statements(pdf_path) -> dict:
    """All detail statements from an Expenditure Profile PDF."""
    out = {}
    s1 = T.pdf_pages_with(pdf_path, r"STATEMENT 1\s+SUMMARY OF EXPENDITURE", limit=1)
    if s1:
        out["summary"] = parse_lines(s1[0].splitlines())
    s3 = T.pdf_pages_with(pdf_path, r"STATEMENT 3\s+EXPENDITURE OF MINISTRIES")
    out["ministries"] = parse_demands([l for p in s3 for l in p.splitlines()])
    for key, pat in (("css", r"STATEMENT 4A\s+CENTRALLY SPONSORED"), ("cs_schemes", r"STATEMENT 4B\s+CENTRAL SECTOR SCHEMES")):
        pg = T.pdf_pages_with(pdf_path, pat)
        out[key] = parse_schemes([l for p in pg for l in p.splitlines()])
    s7 = T.pdf_pages_with(pdf_path, r"STATEMENT 7\s+STATEMENT ON SUBSIDIES")
    out["subsidies"] = parse_subsidies([l for p in s7 for l in p.splitlines()])
    return out
