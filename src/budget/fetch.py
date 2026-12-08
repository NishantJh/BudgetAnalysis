"""Download Budget documents into data/raw/<year>/ (cached)."""
import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "configs" / "sources.json"


def fy_label(year: int) -> str:
    """Year = FY start year (Apr-Mar). Budget of 1 Feb 2025 -> FY 2025-26."""
    return f"{year}-{(year + 1) % 100:02d}"


def urls(year: int, current_year: int, cfg: dict) -> dict:
    prefix = (cfg["current_prefix"] if year == current_year
              else cfg["archive_prefix"].format(fy=fy_label(year)))
    return {k: cfg["base"] + prefix + p for k, p in cfg["docs"].items()}


def fetch_year(year: int, current_year: int, raw_dir: Path | None = None,
               only=None, session=None) -> dict:
    cfg = json.loads(CFG.read_text())
    raw = (raw_dir or ROOT / "data" / "raw") / str(year)
    raw.mkdir(parents=True, exist_ok=True)
    s = session or requests
    out = {}
    for key, url in urls(year, current_year, cfg).items():
        if only and key not in only:
            continue
        dest = raw / f"{key}.pdf"
        if dest.exists() and dest.stat().st_size > 0:
            out[key] = dest
            continue
        try:
            r = s.get(url, timeout=60)
            r.raise_for_status()
        except Exception as e:  # keep going; report missing docs
            print(f"WARN {year} {key}: {e}", file=sys.stderr)
            continue
        dest.write_bytes(r.content)
        out[key] = dest
    return out


if __name__ == "__main__":
    y = int(sys.argv[1])
    cur = int(sys.argv[2]) if len(sys.argv) > 2 else y
    print(fetch_year(y, cur))
