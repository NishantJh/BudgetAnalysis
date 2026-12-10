"""Rule-based highlights from the Budget Speech (no API key needed).

Speech paragraphs are numbered ("98. Now I present ..."). Part A = announcements,
Part B = Direct then Indirect tax proposals.
"""
import re

PARA = re.compile(r"(?m)^(\d{1,3})\.\s+")
ACTION = re.compile(r"\b(I propose|propos(?:e|ed|al)|announce|launch|set up|setting up|establish|will be|shall|introduc|extend|enhance|increase|reduc|exempt|allocat|outlay|scheme|mission|programme|yojana|initiative|corridor|fund)\b", re.I)
MONEY = re.compile(r"(?:Rs\.?|₹)\s?[\d,.]+|\b[\d,.]+\s*(?:crore|lakh|billion|trillion|percent|per cent)\b", re.I)
DIRECT = re.compile(r"\b(income tax|TDS|TCS|slab|rebate|tax regime|capital gains|deduction|surcharge|assessee|taxpayer|advance tax|STT|MAT|return)\b", re.I)
INDIRECT = re.compile(r"\b(customs|basic customs duty|BCD|GST|excise|cess|tariff|duty)\b", re.I)
SKIP = re.compile(r"^(Hon|Speaker|Sir|Madam)", re.I)


def split_paras(text: str) -> list[tuple[int, str]]:
    """Numbered speech paragraphs; keep only the main chain 1,2,3.. (drops annexure/table numbers)."""
    idx = list(PARA.finditer(text))
    out, last = [], 0
    for i, m in enumerate(idx):
        n = int(m.group(1))
        end = idx[i + 1].start() if i + 1 < len(idx) else len(text)
        if last < n <= last + 3 or (n == 1 and not out):
            out.append((n, re.sub(r"\s+", " ", text[m.end():end]).strip()))
            last = n
    return out


def _trim(s: str, n=330) -> str:
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "..."


def extract(text: str, max_a=14, max_tax=8) -> dict:
    paras = split_paras(text)
    find = lambda rx: next((i for i, (_, p) in enumerate(paras) if re.search(rx, p, re.I)), None)
    d0 = find(r"proposals? (?:on|relating to|related to) direct tax|direct tax(?:es)? (?:proposals|reforms)|my proposals on direct")
    i0 = find(r"indirect tax(?:es)? (?:proposals|take up)|proposals? (?:on|related to|relating to) indirect|take up proposals related to indirect|Customs and Central Excise|rationali[sz]e(?:d)? Customs|Customs rate structure")
    a_end = d0 if d0 is not None else len(paras)
    a = [(n, p) for n, p in paras[:a_end] if len(p) > 80 and not SKIP.match(p)]
    top_a = sorted(sorted(a, key=lambda t: -(len(ACTION.findall(t[1])) + 2 * len(MONEY.findall(t[1]))))[:max_a])
    direct = paras[d0:i0] if d0 is not None else []
    indirect = paras[i0:] if i0 is not None else []
    d = [(n, p) for n, p in direct if len(p) > 60 and ACTION.search(p)]
    ind = [(n, p) for n, p in indirect if len(p) > 60 and ACTION.search(p)]
    rank = lambda xs: sorted(sorted(xs, key=lambda t: -(len(MONEY.findall(t[1])) + len(ACTION.findall(t[1]))))[:max_tax])
    fis = [(n, p) for n, p in paras if re.search(r"fiscal deficit|debt[- ]to[- ]GDP|market borrowing|gross borrowing|net borrowing|fiscal consolidation|capital expenditure", p, re.I) and MONEY.search(p)]
    fmt = lambda xs: [{"para": n, "text": _trim(p)} for n, p in xs]
    return {"announcements": fmt(top_a), "direct_tax": fmt(rank(d)), "indirect_tax": fmt(rank(ind)), "fiscal": fmt(fis[:5])}
