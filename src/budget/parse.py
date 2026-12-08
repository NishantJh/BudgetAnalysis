"""Parse Budget at a Glance PDF into data/parsed/<year>.json."""
import json
import re
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[2]
NUM = re.compile(r"\(?-?[\d,]+(?:\.\d+)?\)?")
COLS = ["actual", "be", "re", "be_next"]


def to_num(tok: str):
    t = tok.replace(",", "")
    neg = t.startswith("(") or t.startswith("-")
    t = t.strip("()-")
    if not t:
        return None
    v = float(t)
    return -v if neg else v


def parse_lines(lines, items: dict) -> dict:
    """Match row labels to items; take the trailing numeric columns."""
    pats = {k: re.compile(p, re.I) for k, p in items.items()}
    out = {}
    for line in lines:
        text = line.strip()
        # split label (leading non-numeric words) from numbers
        m = re.match(r"^(?:[\d.]+\s+)?(.*?)((?:\s+\(?-?[\d,]+(?:\.\d+)?\)?){2,})$", text)
        if not m:
            continue
        label = m.group(1).strip()
        nums = [to_num(t) for t in NUM.findall(m.group(2))]
        for key, pat in pats.items():
            if key not in out and pat.search(label):
                vals = nums[-len(COLS):]
                out[key] = dict(zip(COLS[-len(vals):], vals))
                break
    return out


def pdf_lines(path: Path):
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            yield from (page.extract_text() or "").splitlines()


def xlsx_lines(path: Path):
    """Flatten Excel rows to text lines so the same row matcher is used."""
    import pandas as pd
    for df in pd.read_excel(path, sheet_name=None, header=None).values():
        for row in df.itertuples(index=False):
            cells = [str(c).strip() for c in row if str(c) not in ("nan", "")]
            if cells:
                yield " ".join(cells)


def parse_bag(path: Path, cfg_path: Path | None = None) -> dict:
    items = json.loads((cfg_path or ROOT / "configs" / "bag_items.json").read_text())["items"]
    lines = xlsx_lines(path) if path.suffix in (".xlsx", ".xls") else pdf_lines(path)
    data = parse_lines(lines, items)
    missing = sorted(set(items) - set(data))
    return {"items": data, "missing": missing}


def parse_year(year: int, raw_dir: Path | None = None, out_dir: Path | None = None) -> Path:
    d = (raw_dir or ROOT / "data" / "raw") / str(year)
    raw = next((d / f"bag.{e}" for e in ("xlsx", "pdf") if (d / f"bag.{e}").exists()), d / "bag.pdf")
    res = parse_bag(raw)
    res["source"] = raw.suffix.lstrip(".")
    res["year"] = year
    out = (out_dir or ROOT / "data" / "parsed")
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{year}.json"
    p.write_text(json.dumps(res, indent=2))
    if res["missing"]:
        print(f"WARN {year}: missing {res['missing']}", file=sys.stderr)
    return p


if __name__ == "__main__":
    print(parse_year(int(sys.argv[1])))
