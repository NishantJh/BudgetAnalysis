"""Unattended yearly fetch: download all budget docs, parse, write data/parsed.

Run by .github/workflows/fetch-budget.yml (GitHub runners, not the blocked sandbox).
Tries, per URL: plain HTTP with browser headers -> headless Chromium -> Wayback copy.
  python -m budget.autofetch [year] [--probe]
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

import requests

from . import detail, fetch, parse

ROOT = Path(__file__).resolve().parents[2]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept": "application/pdf,text/html,*/*;q=0.8",
           "Accept-Language": "en-IN,en;q=0.9", "Referer": "https://www.indiabudget.gov.in/"}


def budget_year(today: date | None = None) -> int:
    """FY start year of the latest budget: from 1 Feb it is this year, else last year."""
    t = today or date.today()
    return t.year if t.month >= 2 else t.year - 1


def _ok(b: bytes, url: str) -> bool:
    return len(b) > 2000 and (b[:4] == b"%PDF" or not url.lower().endswith(".pdf"))


_status: dict = {}


def via_http(url: str, tries=3) -> bytes | None:
    s = requests.Session()
    s.headers.update(HEADERS)
    for i in range(tries):
        try:
            r = s.get(url, timeout=45)
            if r.ok and _ok(r.content, url):
                return r.content
            print(f"  http {r.status_code}", file=sys.stderr)
            _status[url] = r.status_code
            if r.status_code == 404:
                return None  # genuinely absent: retrying just wastes time
        except Exception as e:
            print(f"  http err {e}", file=sys.stderr)
        time.sleep(2 ** i)
    return None


def via_browser(url: str) -> bytes | None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(user_agent=UA, locale="en-IN")
            pg = ctx.new_page()
            pg.goto("https://www.indiabudget.gov.in/", timeout=60000)  # pick up cookies
            r = ctx.request.get(url, timeout=90000, headers={"Referer": "https://www.indiabudget.gov.in/"})
            body = r.body() if r.ok else None
            b.close()
            if body and _ok(body, url):
                return body
            print(f"  browser {r.status}", file=sys.stderr)
    except Exception as e:
        print(f"  browser err {e}", file=sys.stderr)
    return None


def via_wayback(url: str) -> bytes | None:
    try:
        api = requests.get("https://archive.org/wayback/available", params={"url": url}, timeout=30).json()
        snap = api.get("archived_snapshots", {}).get("closest", {})
        if not snap.get("available"):
            return None
        raw = snap["url"].replace("/http", "id_/http", 1)  # id_ = original bytes
        r = requests.get(raw, timeout=45)
        return r.content if r.ok and _ok(r.content, url) else None
    except Exception as e:
        print(f"  wayback err {e}", file=sys.stderr)
        return None


STRATEGIES = (("http", via_http), ("browser", via_browser), ("wayback", via_wayback))


def get(url: str) -> tuple[bytes, str] | None:
    for name, fn in STRATEGIES:
        if name == "browser" and _status.get(url) == 404:
            continue  # a browser sees the same 404; go straight to Wayback
        body = fn(url)
        if body:
            return body, name
    return None


def run(year: int, probe=False, data: Path | None = None) -> dict:
    cfg = json.loads(fetch.CFG.read_text())
    data = data or ROOT / "data"
    raw = data / "raw" / str(year)
    raw.mkdir(parents=True, exist_ok=True)
    got, missed = {}, []
    for key, url in fetch.urls(year, budget_year(), cfg).items():
        dest = raw / f"{key}.pdf"
        print(f"{key}: {url}")
        res = get(url)
        if not res:
            missed.append(key)
            continue
        dest.write_bytes(res[0])
        got[key] = res[1]
        if probe:
            break  # one success is enough to prove access
    report = {"year": year, "got": got, "missed": missed}
    if probe or "bag" not in got:
        return report
    if year == budget_year() or not (data / "parsed" / f"{year}.json").exists():
        parse.parse_year(year, data / "raw", data / "parsed")  # older years: keep existing parsed data
    detail.load(year, data)
    if "speech" in got:
        from . import commentary
        sp = data / "speech" / f"{year}.txt"
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(commentary.speech_text(raw / "speech.pdf"))
    return report


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ys = []
    for a in args:  # "2026" or "2014-2025"
        lo, _, hi = a.partition("-")
        ys += list(range(int(lo), int(hi or lo) + 1))
    ys = ys or [budget_year()]
    reps = [run(y, probe="--probe" in sys.argv) for y in ys]
    for r in reps:
        print(json.dumps(r))
    print(json.dumps({"year": max(ys), "years": ys}))
    sys.exit(0 if any("bag" in r["got"] for r in reps) else 1)
