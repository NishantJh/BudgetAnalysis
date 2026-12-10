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
