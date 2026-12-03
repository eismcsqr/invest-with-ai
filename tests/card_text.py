"""Company card text checks (no network): the headline names only factors
whose own rows point the same way, and an unscored factor says "hasn't
filed" only when the newest filing really is that old.

    python tests/card_text.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import stock_view as sv  # noqa: E402


def card(score, growth, profit, capital, filed="2026-10-29"):
    return sv.company_pillar({
        "ticker": "X", "name": "Example Co", "score": score, "confidence": "High",
        "peers_in_group": "40", "latest_filing": filed, "asof": "2026-12-03",
        "growth_reading": growth, "profitability_reading": profit,
        "capital_reading": capital}, "Business services")


def main() -> int:
    fails = []

    def check(name, ok, got):
        print(("ok   " if ok else "FAIL ") + name + (f": {got}" if not ok else ""))
        if not ok:
            fails.append(name)

    c = card("1.2", "0", "1", "1")              # above, growth in line
    check("growth in line is not named", "growth" not in c["headline"], c["headline"])
    check("above names profitability and cash use",
          c["headline"].endswith("peers on profitability and cash use."), c["headline"])
    c = card("1.5", "", "1", "1")               # above, growth not scored
    check("unscored growth is not named", "growth" not in c["headline"], c["headline"])
    check("recent filer is not called late",
          "hasn't filed" not in c["factors"][-1]["line"], c["factors"][-1]["line"])
    c = card("1.5", "", "1", "1", filed="2026-03-01")
    check("old filer is told it hasn't filed",
          "hasn't filed" in c["factors"][-1]["line"], c["factors"][-1]["line"])
    c = card("2.5", "1", "1", "1")
    check("well above with all three names all three",
          "on growth, profitability and cash use." in c["headline"], c["headline"])
    c = card("-1.2", "-0.5", "0.5", "-1")
    check("below names only the factors below", c["headline"].endswith("on growth and cash use."),
          c["headline"])
    c = card("0.3", "0", "0.5", "0")
    check("in line with nothing below doesn't claim weaknesses",
          "weaknesses" not in c["headline"], c["headline"])
    c = card("0.3", "0.5", "-0.5", "0")
    check("in line with both ways says they balance", "balance" in c["headline"], c["headline"])
    print(f"{len(fails)} failed" if fails else "all passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
