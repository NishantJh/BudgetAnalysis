"""Analyst-style text helpers: third-person rewrite of Speech lines, lead phrases, Indian number format."""
import re

SUBS = [
    (r"\bI am (?:happy|pleased|glad) to (?:announce|inform[^.]*?that)\s*", "The Budget announces "),
    (r"\bI am happy to inform this august House that\s*", ""),
    (r"\bI (?:also |further |now )?propose(?: that)?\b", "The Budget proposes"),
    (r"\bI (?:also |further )?announce\b", "The Budget announces"),
    (r"\bI (?:also )?shall now take up\b", "The Budget also covers"),
    (r"\bI shall\b", "The Government will"),
    (r"\bI (?:also )?propose to\b", "The Budget proposes to"),
    (r"\bI am\b", "The Government is"),
    (r"\bI have\b", "The Government has"),
    (r"\bmy (?:proposals?|commitment)\b", "the proposals"),
    (r"\b(?:[Oo]ur|[Tt]his) Government\b", "The Government"),
    (r"\bour (?:country|nation)\b", "the country"),
    (r"\bwe (?:have|will|shall)\b", "the Government will"),
    (r"\bWe\b", "The Government"),
    (r"\bour\b", "the"),
]
DROP = re.compile(r"(Hon.?ble|Speaker Sir|Madam|Mr\.? Speaker|Jai Hind|august House|commend the Budget|I now present|Now I present|Sir,)", re.I)
HDR_JUNK = re.compile(r"\s*\b(?:PART|Annexure|Page No)\b.*$", re.I)


def third_person(text: str, maxlen: int = 300) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    t = HDR_JUNK.sub("", t)
    sents = re.split(r"(?<=[.;!?])\s+(?=[A-Z(])", t)
    sents = [s for s in sents if not DROP.search(s)] or sents
    t = " ".join(sents)
    for pat, rep in SUBS:
        t = re.sub(pat, lambda m, rep=rep: rep if (m.start() == 0 or t[max(0, m.start() - 2):m.start()] in (". ", "; ", "! ", "? ")) else rep[0].lower() + rep[1:] if rep.startswith("The ") else rep, t)
    t = re.sub(r"\bThe Budget proposes\s+to\b", "The Budget proposes to", t)
    t = re.sub(r"\bThe Budget proposes\s+that\b", "The Budget proposes that", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([.,;])", r"\1", t)
    t = re.sub(r"\b(\w{3,}) s\b", r"\1's", t)
    t = re.sub(r"^(?:\d+\s*)+(?=[A-Za-z])", "", t)
    if len(t) > maxlen:
        cut = t[:maxlen]
        last = max(cut.rfind(". "), cut.rfind("; "))
        t = cut[: last + 1] if last > maxlen * 0.5 else cut.rsplit(" ", 1)[0] + "..."
    return t[:1].upper() + t[1:]


def lead_and_rest(text: str, max_lead: int = 75) -> tuple[str, str]:
    """Split into an orange lead phrase and the remainder."""
    m = re.search(r"[,;:]| to | at | with | for | by | of ", text[20:])
    cut = 20 + m.start() if m else min(len(text), max_lead)
    if cut > max_lead:
        cut = text.rfind(" ", 0, max_lead)
    cut = max(cut, 15)
    return text[:cut].rstrip(), text[cut:]


def inr(v) -> str:
    """Indian digit grouping: 3036619 -> 30,36,619."""
    if v is None:
        return "n/a"
    n = int(round(abs(v)))
    s = str(n)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if v < 0 and n else "") + s


def lakh(v) -> str:
    return "n/a" if v is None else f"{v / 1e5:,.2f}"
