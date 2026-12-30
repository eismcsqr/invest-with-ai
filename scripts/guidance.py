"""Revenue guidance in an earnings release, and the chief executive who
signs the company's latest certification, from the company's own filings.

The guidance rules are the ones the Views lane used (scripts/views_signals.py
on the score branch, Dec 24): a sentence counts only with a forward verb, a
revenue word, a quarter and a dollar amount, and no past tense. No language
model reads anything.
"""
from __future__ import annotations

import re

FORWARD = re.compile(r"\b(expects?|expected|anticipates?|anticipated|outlook|guidance|"
                     r"forecasts?|projects?|projected|estimates?|targets?)\b", re.I)
PAST = re.compile(r"\b(was|were|reported|grew|increased|decreased|declined|totaled|"
                  r"compared (?:to|with) revenue)\b", re.I)
REVENUE = re.compile(r"\b(?:total |net )?(?:revenues?|net sales|sales)\b", re.I)
QUARTER = re.compile(r"\b(quarter|Q[1-4])\b", re.I)
YEAR_ONLY = re.compile(r"\b(full[- ]year|fiscal (?:year|20\d\d)|for the year|annual)\b", re.I)
MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|thousand|[BMK]\b)?", re.I)
RANGE_GLUE = re.compile(r"^\s*(?:billion|million|thousand)?\s*(?:to|and|-|–|—)\s*$", re.I)
PLUS_MINUS = re.compile(r"\s*,?\s*(?:plus or minus|\+/-|±)\s*(\d+(?:\.\d+)?)\s*%", re.I)
OUTLOOK_HEAD = re.compile(r"\b(outlook|guidance|expects?|expected|anticipates?)\b", re.I)
SCALE = {"billion": 1e9, "b": 1e9, "million": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3}


def money(m: re.Match, unit: str | None) -> float:
    v = float(m.group(1).replace(",", ""))
    u = (m.group(2) or unit or "").lower()
    return v * SCALE.get(u, 1.0)


def guidance(sentence: str, before: str = "") -> tuple[float, float] | None:
    """(low, high) revenue guidance for the quarter in progress, or None.
    before: the text just ahead of the sentence, for guidance listed under
    an outlook heading that names the quarter ("Outlook for the third
    quarter: Revenue is expected to be...")."""
    heading = bool(OUTLOOK_HEAD.search(before)) and bool(QUARTER.search(before))
    if not (FORWARD.search(sentence) and REVENUE.search(sentence)
            and (QUARTER.search(sentence) or heading)) or PAST.search(sentence):
        return None
    if YEAR_ONLY.search(sentence) and not re.search(r"\bquarter\b", sentence, re.I):
        return None
    if YEAR_ONLY.search(sentence + " " + before[-150:]) and not QUARTER.search(sentence) \
            and not re.search(r"\bquarter\b", before[-150:], re.I):
        return None
    rv = REVENUE.search(sentence)
    tail = sentence[rv.end():]
    ms = list(MONEY.finditer(tail))
    if not ms:
        return None
    a = ms[0]
    if a.start() > 120:
        return None
    if len(ms) > 1 and RANGE_GLUE.match(tail[a.end():ms[1].start()]):
        b = ms[1]
        unit = b.group(2) or a.group(2)
        lo, hi = money(a, unit), money(b, unit)
    elif (pm := PLUS_MINUS.match(tail[a.end():])):
        mid, band = money(a, None), float(pm.group(1)) / 100
        lo, hi = mid * (1 - band), mid * (1 + band)
    elif re.search(r"\b(approximately|about|around|roughly|to be|of)\s*$", tail[:a.start()], re.I):
        lo = hi = money(a, None)
    else:
        return None
    if lo <= 0 or hi < lo or lo < 1e6:
        return None
    return lo, hi



def release_guidance(text: str, sentences) -> dict | None:
    """The first revenue guidance for the quarter in progress in a release's
    text: {"low", "high", "sentence"}. sentences: the splitter the sections
    step uses, so quotes match the saved text word for word."""
    pos = 0
    for s in sentences(text):
        at = text.find(s[:40], pos)
        if at >= 0:
            pos = at
        if 30 <= len(s) <= 600:
            g = guidance(s, text[max(0, pos - 400):pos])
            if g:
                return {"low": g[0], "high": g[1], "sentence": s}
    return None


CERT = re.compile(r"\bI,\s+([A-Z][A-Za-z.'’ -]{2,60}?),\s+(?:certify|hereby certify)", re.S)
CERT_TITLE = re.compile(r"chief executive officer|principal executive officer", re.I)


def certifier(text: str) -> str:
    """The name in "I, <name>, certify that..." of a principal executive
    officer's certification (exhibit 31.1), or "" when it isn't one."""
    m = CERT.search(text[:4000])
    if not m or not CERT_TITLE.search(text):
        return ""
    return re.sub(r"\s+", " ", m.group(1)).strip()


NICKNAMES = {"bill": "william", "will": "william", "jim": "james", "dave": "david", "bob": "robert",
             "rob": "robert", "mike": "michael", "tom": "thomas", "rick": "richard", "dick": "richard",
             "steve": "stephen", "ken": "kenneth", "chuck": "charles", "charlie": "charles", "andy": "andrew",
             "tony": "anthony", "joe": "joseph", "greg": "gregory", "matt": "matthew", "dan": "daniel",
             "chris": "christopher", "ed": "edward", "ted": "edward", "jeff": "jeffrey", "sam": "samuel"}


def same_person(a: str, b: str) -> bool:
    """Same name, allowing a middle initial, "Dr." and suffixes, and a
    common short first name: the last names must match, and the first name
    must match the other's first name (or its first letter), or the short
    form of a name the other gives (Dave Mosley = William D. Mosley only
    through the middle initial D, Bill Burns = William J. Burns)."""
    def parts(x: str) -> list[str]:
        x = re.sub(r"\b(Dr|Mr|Ms|Mrs|Jr|Sr|III|II)\.?\b", " ", x)
        return [p for p in re.split(r"[\s.,]+", x.lower()) if p]
    pa, pb = parts(a), parts(b)
    if not pa or not pb or pa[-1] != pb[-1]:
        return False
    if pa[0][0] == pb[0][0]:
        return True
    full = lambda n: NICKNAMES.get(n, n)
    givens_a, givens_b = pa[:-1], pb[:-1]
    for x in givens_a:
        for y in givens_b:
            if full(x) == full(y) and len(x) > 1 and len(y) > 1:
                return True
            if len(y) == 1 and len(x) > 1 and full(x)[0] == y and x is givens_a[0]:
                return True
            if len(x) == 1 and len(y) > 1 and full(y)[0] == x and y is givens_b[0]:
                return True
    return False
