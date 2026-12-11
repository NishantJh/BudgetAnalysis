"""Collect detail tables (receipt trends, tax mix, expenditure composition, ministries, schemes,
subsidies) for a year from raw PDFs, cached as data/parsed/<year>_detail.json."""
import json
from pathlib import Path

from . import expprofile, receipts

ROOT = Path(__file__).resolve().parents[2]


def gdp_table() -> dict:
    p = ROOT / "configs" / "gdp.json"
    return {int(k): v for k, v in json.loads(p.read_text())["gdp"].items()} if p.exists() else {}


def load(year: int, data: Path) -> dict:
    for base in (data, ROOT / "data"):
        cache = base / "parsed" / f"{year}_detail.json"
        if cache.exists():
            return json.loads(cache.read_text())
    raw = data / "raw" / str(year)
    out = {}
    for name, fn in (("receipt.pdf", lambda p: {"trends": receipts.trends(p), "abstract": receipts.abstract(p)}),
                     ("expenditure_profile.pdf", expprofile.statements)):
        p = raw / name
        if p.exists():
            try:
                out.update(fn(p))
            except Exception as e:  # keep going; report missing parts
                out.setdefault("errors", []).append(f"{name}: {e}")
    if out:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(out))
    return out
