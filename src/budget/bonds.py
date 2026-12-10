"""Find special-bond mentions across all downloaded Budget docs (PDF/Excel).

GST compensation cess borrowing is rarely named directly, so every document
under data/raw/<year>/ is scanned line by line against keyword patterns
(configs/bonds.json). Hits keep doc, page, matched category, trailing numbers
and neighbouring lines. Output: data/parsed/<year>_bonds.json.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "configs" / "bonds.json"
NUM = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?")
CTX = 1


def load_patterns(cfg_path: Path | None = None) -> dict:
    cfg = json.loads((cfg_path or CFG).read_text())["categories"]
    return {k: [re.compile(p, re.I) for p in v] for k, v in cfg.items()}


def pdf_pages(path: Path):
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            yield f"p{i}", (page.extract_text() or "").splitlines()


def xlsx_pages(path: Path):
    import pandas as pd
    for name, df in pd.read_excel(path, sheet_name=None, header=None).items():
        lines = []
        for row in df.itertuples(index=False):
            cells = [str(c).strip() for c in row if str(c) not in ("nan", "")]
            if cells:
                lines.append(" ".join(cells))
        yield str(name), lines


def doc_pages(path: Path):
    return pdf_pages(path) if path.suffix == ".pdf" else xlsx_pages(path)


def scan_lines(lines, pats: dict, doc: str, loc: str) -> list:
    hits = []
    for i, line in enumerate(lines):
        cats = [c for c, ps in pats.items() if any(p.search(line) for p in ps)]
        if not cats:
            continue
        nums = [n for n in NUM.findall(line) if len(n.strip("()-,")) > 0]
        hits.append({
            "doc": doc, "loc": loc, "categories": cats, "line": line.strip(),
            "numbers": nums[-4:],
            "context": [l.strip() for l in lines[max(0, i - CTX):i + CTX + 1]],
        })
    return hits


def scan_year(raw_year: Path, cfg_path: Path | None = None) -> dict:
    pats = load_patterns(cfg_path)
    hits = []
    for path in sorted(raw_year.glob("*")):
        if path.suffix not in (".pdf", ".xlsx", ".xls"):
            continue
        try:
            for loc, lines in doc_pages(path):
                hits += scan_lines(lines, pats, path.stem, loc)
        except Exception as e:
            print(f"WARN {path.name}: {e}", file=sys.stderr)
    summary = {c: {"hits": 0, "docs": []} for c in pats}
    for h in hits:
        for c in h["categories"]:
            summary[c]["hits"] += 1
            if h["doc"] not in summary[c]["docs"]:
                summary[c]["docs"].append(h["doc"])
    return {"summary": summary, "hits": hits}


def run(year: int, root: Path | None = None) -> Path:
    base = root or ROOT / "data"
    res = scan_year(base / "raw" / str(year))
    out = base / "parsed" / f"{year}_bonds.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    return out


if __name__ == "__main__":
    print(run(int(sys.argv[1])))
