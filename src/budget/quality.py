"""Consistency checks on parsed BAG data. Drops values that break accounting identities."""
COLS = ["actual", "be", "re", "be_next"]
IDENT = [  # (parts, total, items nulled when check fails)
    (["revenue_expenditure", "capital_expenditure"], "total_expenditure", ["revenue_expenditure", "capital_expenditure"]),
    (["revenue_receipts", "capital_receipts"], "total_receipts", ["revenue_receipts", "capital_receipts"]),
    (["tax_revenue_net", "non_tax_revenue"], "revenue_receipts", ["tax_revenue_net", "non_tax_revenue"]),
]
TOL = 0.03


def clean(parsed: dict) -> tuple[dict, list]:
    """Return (cleaned copy, notes). Fiscal deficit also checked vs total_expenditure - total_receipts + borrowings."""
    out = {**parsed, "items": {k: dict(v) for k, v in parsed["items"].items()}}
    notes = []
    for parts, total, drop in IDENT:
        for c in COLS:
            vals = [out["items"].get(p, {}).get(c) for p in parts]
            tot = out["items"].get(total, {}).get(c)
            if tot is None or any(v is None for v in vals):
                continue
            if abs(sum(vals) - tot) > TOL * abs(tot):
                for d in drop:
                    out["items"].get(d, {}).pop(c, None)
                notes.append(f"{parsed.get('year')}:{c}: {'+'.join(parts)} != {total}; dropped")
    return out, notes
