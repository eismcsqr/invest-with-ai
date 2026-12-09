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
          c["headline"].endswith("on profitability and cash use."), c["headline"])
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
    # Filed facts come from the company's own numbers, and say nothing when a number is missing.
    check("sales growth fact names the percent",
          "12%" in sv.filed_fact("growth", {"rev_growth_value": "0.12"}), sv.filed_fact("growth", {"rev_growth_value": "0.12"}))
    check("no growth number, no fact", sv.filed_fact("growth", {}) == "", sv.filed_fact("growth", {}))
    check("a loss-making margin isn't stated", sv.filed_fact("profitability", {"op_margin_value": "-0.1"}) == "",
          sv.filed_fact("profitability", {"op_margin_value": "-0.1"}))

    import build_site as bs  # noqa: E402
    co = {"measures": {"rev_growth_value": 0.14, "rev_growth_pct": 80, "margin_stability_pct": 20}}
    t = bs.tie_line("Demand cycle", co, "Example Co")
    check("demand tie names the company and its own sales", "Example Co" in t and "14%" in t, t)
    t = bs.tie_line("Coping with shocks", co, "Example Co")
    check("shocks tie uses the company's margin steadiness", "Example Co" in t, t)
    check("no filed numbers, no tie line", bs.tie_line("Demand cycle", {}, "Example Co") == "",
          bs.tie_line("Demand cycle", {}, "Example Co"))

    # The summary uses only drivers we're at least somewhat sure of, and never says "buy" or "returns".
    macro = {"rates": {"factor": "rates", "name": "Interest rates", "effect": 1, "exposure": 0.8,
                       "confidence": "High", "move": ""},
             "dollar": {"factor": "dollar", "name": "Dollar", "effect": -1, "exposure": 0.5,
                        "confidence": "Low", "move": ""}}
    v = {"cards": {"industry": {"group": "BusEq", "factors": [
        {"factor": "Demand cycle", "score": -1, "confidence": "Medium"}]},
        "company": {"state": "scored", "confidence": "High", "label": "Above peers"}}}
    t = bs.summary_line(v, macro, "Example Co")
    low = t.lower()
    check("summary names helping and holding back", bs.C["summary_names"]["rates"] in t
          and bs.C["summary_names"]["Demand cycle"].format(group=sv.industry_words("BusEq")) in t, t)
    check("summary leaves out an early read", bs.C["summary_names"]["dollar"] not in t, t)
    check("summary makes no return claim", not any(w in low for w in ("buy", "sell", "return", "predict")), t)
    print(f"{len(fails)} failed" if fails else "all passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
