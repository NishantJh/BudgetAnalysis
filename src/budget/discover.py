"""Discover Excel/PDF links on a year's index pages and download them.

Index page URLs are configurable (configs/sources.json "index_pages", {fy}
placeholder). Files land in data/raw/<year>/files/<original name>.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import requests

from budget.fetch import CFG, ROOT, fy_label

HREF = re.compile(r'href\s*=\s*["\']([^"\']+)["\']', re.I)
EXT = (".xls", ".xlsx")


def extract_links(html: str, page_url: str, exts=EXT) -> list[str]:
    seen, out = set(), []
    for h in HREF.findall(html):
        u = urljoin(page_url, h.strip())
        if u.lower().split("?")[0].endswith(exts) and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def discover(year: int, session=None, cfg: dict | None = None, exts=EXT) -> list[str]:
    cfg = cfg or json.loads(CFG.read_text())
    s = session or requests
    links = []
    for tmpl in cfg.get("index_pages", []):
        page = cfg["base"] + tmpl.format(fy=fy_label(year))
        try:
            r = s.get(page, timeout=60)
            r.raise_for_status()
        except Exception as e:
            print(f"WARN index {page}: {e}", file=sys.stderr)
            continue
        links += [u for u in extract_links(r.text, page, exts) if u not in links]
    for p in cfg.get("extra_files", []):  # manual additions, {fy} allowed
        u = cfg["base"] + p.format(fy=fy_label(year))
        if u not in links:
            links.append(u)
    return links


def download_all(year: int, raw_dir: Path | None = None, session=None, cfg=None) -> list[Path]:
    dest_dir = (raw_dir or ROOT / "data" / "raw") / str(year) / "files"
    dest_dir.mkdir(parents=True, exist_ok=True)
    s = session or requests
    out = []
    for u in discover(year, s, cfg):
        dest = dest_dir / u.rsplit("/", 1)[1].split("?")[0]
        if dest.exists() and dest.stat().st_size > 0:
            out.append(dest)
            continue
        try:
            r = s.get(u, timeout=120)
            r.raise_for_status()
        except Exception as e:
            print(f"WARN {u}: {e}", file=sys.stderr)
            continue
        dest.write_bytes(r.content)
        out.append(dest)
    return out


if __name__ == "__main__":
    print(*download_all(int(sys.argv[1])), sep="\n")
