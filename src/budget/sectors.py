"""Keyword sector signals from the Speech (rule-based, shown as a lead, not a verdict)."""
import json
import re
from pathlib import Path

from .highlights import ACTION, MONEY, split_paras

CFG = Path(__file__).resolve().parents[2] / "configs" / "sectors.json"
NEG = re.compile(r"\b(increas\w+ (?:in )?(?:the )?(?:duty|tax|rate|cess)|impos\w+|levy|withdraw\w+ (?:the )?exemption|raise[sd]? (?:the )?(?:duty|tax|STT)|hike)", re.I)
POS = re.compile(r"\b(exempt|reduc\w+ (?:the )?(?:duty|tax|rate)|incentive|outlay|launch|scheme|mission|allocat|boost|support|propose to (?:set up|establish|introduce)|waive|rebate)", re.I)


def signals(text: str, cfg_path=None, per_sector=2) -> list[dict]:
    cfg = json.loads((cfg_path or CFG).read_text())["sectors"]
    paras = [(n, p) for n, p in split_paras(text) if len(p) > 60]
    out = []
    for name, c in cfg.items():
        kws = [re.compile(r"\b" + re.escape(k.strip()), re.I) for k in c["kw"]]
        hits = []
        for n, p in paras:
            k = sum(1 for rx in kws if rx.search(p))
            if k:
                hits.append((k + len(MONEY.findall(p)) * 0.5, n, p))
        if not hits:
            continue
        pos = sum(1 for _, _, p in hits if POS.search(p))
        neg = sum(1 for _, _, p in hits if NEG.search(p))
        hits.sort(key=lambda t: -t[0])
        out.append({"sector": name, "index": c["index"], "mentions": len(hits), "pos": pos, "neg": neg,
                    "top": [{"para": n, "text": (p if len(p) <= 220 else p[:220].rsplit(" ", 1)[0] + "...")} for _, n, p in hits[:per_sector]]})
    return sorted(out, key=lambda x: -x["mentions"])
