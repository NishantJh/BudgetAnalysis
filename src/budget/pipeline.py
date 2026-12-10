"""End to end: fetch/parse years, commentary, docx + xlsx bytes."""
import io
import json
from pathlib import Path

from . import bonds, commentary, excel, fetch, highlights, parse, quality, report

ROOT = Path(__file__).resolve().parents[2]


def ensure_year(year: int, current_year: int, data: Path, uploads: dict | None = None) -> dict:
    """Parsed BAG for a year: cached JSON, else upload/fetch then parse."""
    pj = data / "parsed" / f"{year}.json"
    if pj.exists():
        return json.loads(pj.read_text())
    raw = data / "raw" / str(year)
    raw.mkdir(parents=True, exist_ok=True)
    for key, (name, blob) in (uploads or {}).items():
        (raw / f"{key}{Path(name).suffix}").write_bytes(blob)
    if not any((raw / f"bag.{e}").exists() for e in ("pdf", "xlsx")):
        fetch.fetch_year(year, current_year, raw_dir=data / "raw", only=["bag", "speech"])
    return json.loads(parse.parse_year(year, data / "raw", data / "parsed").read_text())


def speech_path(year: int, data: Path):
    p = data / "raw" / str(year) / "speech.pdf"
    return p if p.exists() else None


def run(year: int, compare_years: list[int], api_key: str | None, market: dict | None = None,
        model: str = commentary.DEFAULT_MODEL, data: Path | None = None,
        uploads: dict | None = None, client=None) -> dict:
    data = data or ROOT / "data"
    by_year = {y: ensure_year(y, year, data, uploads if y == year else None) for y in sorted({year, *compare_years})}
    cleaned = {y: quality.clean(p) for y, p in by_year.items()}
    by_year = {y: c for y, (c, _) in cleaned.items()}
    notes = [n for _, ns in cleaned.values() for n in ns]
    parsed = by_year[year]
    sp = speech_path(year, data)
    speech = commentary.speech_text(sp) if sp else None
    bd = None
    if (data / "raw" / str(year)).exists():
        bd = bonds.scan_year(data / "raw" / str(year))
    com = {"sections": {}, "warnings": []}
    if api_key or client:
        com = commentary.generate(year, parsed, api_key, bd, speech, market, model, client)
    hl = highlights.extract(speech) if speech else None
    doc = report.build(year, parsed, com, by_year, market, com["warnings"], hl)
    wb = excel.build_workbook(by_year)
    xb = io.BytesIO(); wb.save(xb)
    return {"docx": report.to_bytes(doc), "xlsx": xb.getvalue(), "commentary": com, "parsed": parsed, "quality_notes": notes}
