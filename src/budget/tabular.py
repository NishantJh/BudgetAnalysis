"""Generic parsing of 'label + N numbers' rows from Budget PDF text ('...' = nil -> 0)."""
import re

NUMTOK = re.compile(r"^-?\(?[\d,]*\d(?:\.\d+)?\)?$|^\.\.\.$")


def clean(raw: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\x00-\x7f]", " ", raw)).strip()


def num(t: str) -> float:
    if t == "...":
        return 0.0
    neg = t.startswith("-") or t.startswith("(")
    v = float(t.strip("-()").replace(",", ""))
    return -v if neg else v


def split_row(line: str, n: int):
    """(label, last n numbers) if the line ends with >= n numeric tokens, else None."""
    toks = line.split()
    k = 0
    while k < len(toks) and NUMTOK.match(toks[-1 - k]):
        k += 1
    if k < n:
        return None
    return " ".join(toks[: len(toks) - n]), [num(t) for t in toks[len(toks) - n:]]


def rows(lines, n: int, continuation: str = "after"):
    """Yield (label, nums). Text-only lines join the label of the next ('before') or previous ('after') numeric row."""
    out, pending = [], ""
    for raw in lines:
        line = clean(raw)
        if not line:
            continue
        r = split_row(line, n)
        if r:
            label, nums = r
            if continuation == "before" and pending:
                label, pending = f"{pending} {label}".strip(), ""
            out.append([label, nums])
        elif continuation == "before":
            pending = f"{pending} {line}".strip()
        elif out and not re.match(r"^(Demand ?No|STATEMENT|MINISTRY|\(In|Actuals|Expenditure Profile|Receipt Budget)", line, re.I):
            out[-1][0] += " " + line
    return [tuple(x) for x in out]


def pdf_pages_with(path, pattern: str, limit=None, skip_toc=True):
    """Text of pages whose text matches pattern (regex, case-insens.)."""
    import pdfplumber
    rx = re.compile(pattern, re.I)
    hits = []
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            t = p.extract_text() or ""
            if rx.search(t) and not (skip_toc and re.search(r"Table of Contents", t, re.I)):
                hits.append(t)
                if limit and len(hits) >= limit:
                    break
    return hits
