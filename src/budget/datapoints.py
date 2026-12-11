"""Highlight actual data points (amounts, percentages, rates, FY labels with numbers) in report text."""
import re

from docx.shared import Pt, RGBColor

ORANGE = RGBColor(0xC5, 0x5A, 0x11)
GREEN, RED, AMBER, GREY = RGBColor(0x2E, 0x7D, 0x32), RGBColor(0xC0, 0x00, 0x00), RGBColor(0xB2, 0x6B, 0x00), RGBColor(0x59, 0x59, 0x59)
UNIT = r"(?:\s?(?:lakh crore|lakh cr|crore|cr|billion|trillion|million|bn|mn|bps|basis points|percent|per cent|%))"
DATA = re.compile(
    r"(?:(?-i:Rs)\.?\s?|₹\s?|USD\s?|\$)\d[\d,]*(?:\.\d+)?" + UNIT + "?"
    r"|\d[\d,]*(?:\.\d+)?" + UNIT + r"(?!\w)"
    r"|\d{1,2}(?:st|nd|rd|th)? (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}"
    r"|\b(?:FY|BE|RE)\s?\d{2}\b(?=[^.]{0,3}\d)" , re.I)
SIGNAL = {"positive": GREEN, "supportive": GREEN, "benefit": GREEN, "negative": RED, "cautious": RED, "adverse": RED,
          "mixed": AMBER, "neutral": GREY, "watch": AMBER, "stretch": RED, "realistic": GREEN, "conservative": AMBER}


def split(text: str) -> list[tuple[str, bool]]:
    """[(chunk, is_data)] covering the whole text."""
    out, pos = [], 0
    for m in DATA.finditer(text):
        s, e = m.span()
        if not re.search(r"\d", m.group()) or (e - s < 2 and not m.group().strip().startswith(("Rs", "₹"))):
            continue
        if s > pos:
            out.append((text[pos:s], False))
        out.append((text[s:e], True))
        pos = e
    if pos < len(text):
        out.append((text[pos:], False))
    return out


def rich(paragraph, text: str, size=None, bold=False, italic=False, color=None):
    """Add text to a paragraph; data points in bold orange."""
    for chunk, is_data in split(str(text)):
        r = paragraph.add_run(chunk)
        if size:
            r.font.size = Pt(size)
        r.italic = italic
        if is_data:
            r.bold, r.font.color.rgb = True, ORANGE
        else:
            r.bold = bold
            if color is not None:
                r.font.color.rgb = color
    return paragraph


def signal_color(text: str):
    w = str(text).split()[0].lower().strip(":,.") if str(text).split() else ""
    return SIGNAL.get(w)
