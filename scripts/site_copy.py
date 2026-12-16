"""The site's wording, read from site/copy.json (one place for every word a
visitor reads; the Claude Doc "Invest with AI: site wording" mirrors it).

    from site_copy import C, say
    say("stock", "Late update", date="Dec 9, 2026")
"""
from __future__ import annotations

import json
from pathlib import Path

COPY_FILE = Path(__file__).resolve().parent.parent / "site" / "copy.json"
C: dict = json.loads(COPY_FILE.read_text(encoding="utf-8"))


def say(section: str, key: str, **kw) -> str:
    """One piece of wording, with its {placeholders} filled in."""
    text = C[section][key]
    return text.format(**kw) if kw else text


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]
