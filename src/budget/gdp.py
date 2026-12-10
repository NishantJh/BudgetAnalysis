"""Pull nominal GDP (Rs crore) from Budget at a Glance footnotes."""
import re

NUM = r"([\d,]{7,})"
PATS = [
    # 'GDP for BE 2019-2020 has been projected at 21100607 crore'
    (re.compile(r"GDP for (?:Budget FY |BE |FY )(\d{4})-\d+[^\d]{0,120}?(?:projected|estimated) at\s*[`Rs.\s]*" + NUM, re.S | re.I), None),
    # 'estimated GDP of `18840731 crore for 2018-2019 (RE)'
    (re.compile(r"GDP of\s*[`Rs.\s]*" + NUM + r"\s*crore[^.]{0,40}?for (\d{4})-\d+", re.S | re.I), "rev"),
]


def _n(s):
    return float(s.replace(",", ""))


def extract(lines) -> dict:
    text = " ".join(re.sub(r"[^\x00-\x7f`]", " ", l) for l in lines)
    text = re.sub(r"\s+", " ", text)
    out = {}
    if "GDP" in text:
        for m in re.finditer(r"(\d{4})-\d{2,4}\s*(?:\(\s*[^)]{0,12}\)\s*)?`\s*([\d,]{9,})", text):
            v = _n(m.group(2))
            if 5e6 < v < 1e9:
                out.setdefault(int(m.group(1)), v)
    for pat, mode in PATS:
        for m in pat.finditer(text):
            y, v = (int(m.group(2)), _n(m.group(1))) if mode == "rev" else (int(m.group(1)), _n(m.group(2)))
            if 5e6 < v < 1e9:
                out.setdefault(y, v)
    return out
