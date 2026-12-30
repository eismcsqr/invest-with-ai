#!/usr/bin/env python3
"""My list evals on a built site (no browser).

Checks, on DIST built by scripts/build_site.py:

  1. assets/stocks.json has an entry for every stock page, with the four
     economy drivers as [lean, pull now] signs, a pull only where there is a
     lean, a TradingView symbol where the page has one, and a results date
     that is a real date or blank.
  2. Every economy driver a stock page shows (in its Economy section) is one
     My list counts for that stock, and its pull now (helping, holding back,
     no clear pull) has the same sign. This is what keeps My list's shared
     drivers in line with each stock's own page, across every page built.
  3. Each economy date names only drivers that exist.
  4. The My list page and the stock pages carry the hooks the browser code
     needs, the header shows the My list link, Privacy and How it works say
     how the list is kept, and none of the My list wording ranks stocks or
     tells anyone to buy or sell.

Usage: python tests/my_list_check.py DIST
Exits 1 and prints a line per problem if anything fails.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRIVERS = {"rates", "inflation", "spending", "dollar"}
TONE = {"pos": 1, "neg": -1, "neu": 0}
# Words My list must never use about the stocks on it.
BANNED = re.compile(r"\b(top pick|best stocks?|strong buy|we recommend|you should (buy|sell)|"
                    r"buy now|sell now|outperform|ranked? (first|#1))\b", re.I)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    dist = Path(sys.argv[1])
    bad: list[str] = []
    data = json.loads((dist / "assets" / "stocks.json").read_text(encoding="utf-8"))
    stocks, names = data["stocks"], data["drivers"]
    by_name = {v: k for k, v in names.items()}

    if set(names) != DRIVERS:
        bad.append(f"stocks.json drivers are {sorted(names)}, expected {sorted(DRIVERS)}")
    for k, v in (data.get("now") or {}).items():
        if k not in DRIVERS or not (isinstance(v, list) and len(v) == 2 and all(v)):
            bad.append(f"stocks.json now[{k}] should be [sentence, move word], got {v!r}")

    pages = sorted((dist / "stock").glob("*/index.html"))
    if not pages:
        bad.append("no stock pages built")
    for p in pages:
        t = p.parent.name
        html = p.read_text(encoding="utf-8")
        s = stocks.get(t)
        if s is None:
            bad.append(f"{t}: stock page has no entry in stocks.json, so it can't go on My list")
            continue
        # 1. The entry's shape.
        if set(s["e"]) != DRIVERS:
            bad.append(f"{t}: drivers {sorted(s['e'])}")
        for k, (lean, now) in s["e"].items():
            if lean not in (-1, 0, 1) or now not in (-1, 0, 1):
                bad.append(f"{t} {k}: signs must be -1, 0 or 1, got {lean}, {now}")
            if lean == 0 and now != 0:
                bad.append(f"{t} {k}: a pull now with no lean")
        if 'quote-tv" data-symbol="' in html and not s.get("s"):
            bad.append(f"{t}: the page has a price but My list has no symbol for it")
        if s.get("r"):
            try:
                dt.date.fromisoformat(s["r"])
            except ValueError:
                bad.append(f"{t}: results date {s['r']!r} isn't a date")
        # 2. The page's Economy section and My list agree.
        m = re.search(r'<section[^>]*id="economy".*?</section>', html, re.S)
        econ = m.group(0) if m else ""
        for tone, name in re.findall(r'<li class="drv (pos|neg|neu)"><span class="name">([^<]+)</span>', econ):
            k = by_name.get(name.strip())
            if k is None:
                bad.append(f"{t}: the page shows driver {name!r}, which My list doesn't know")
                continue
            lean, now = s["e"][k]
            if lean == 0:
                bad.append(f"{t}: the page shows {name} as a driver but My list doesn't count it")
            elif now != TONE[tone]:
                bad.append(f"{t}: {name} pulls {tone} on the page but {now:+d} on My list")
        # 4. The add button.
        if f'data-add="{t}"' not in html:
            bad.append(f"{t}: no Add to My list button")
        if 'class="mylist-link"' not in html:
            bad.append(f"{t}: no My list link in the header")

    # 3. Dates.
    for d in data["dates"]:
        if len(d) != 3 or not set(d[2]) <= DRIVERS:
            bad.append(f"date {d!r} names an unknown driver")

    # 4. The page, the text pages and the wording.
    ml = dist / "my-list" / "index.html"
    if not ml.exists():
        bad.append("no my-list/index.html")
    else:
        h = ml.read_text(encoding="utf-8")
        for hook in ("data-list-view", "data-list-rail", "data-open-add", "data-copy-link",
                     "data-add-sheet", "data-pick", 'id="aq"', "assets/site.js"):
            if hook not in h:
                bad.append(f"My list page lacks {hook}")
        if BANNED.search(h):
            bad.append(f"My list page uses ranking or advice words: {BANNED.search(h).group(0)!r}")
    js = (dist / "assets" / "site.js").read_text(encoding="utf-8")
    m = re.search(r"// -+ my list page --(.*?)// -+ rulers --", js, re.S)
    if not m:
        bad.append("site.js: My list code not found")
    else:
        hit = BANNED.search(m.group(1))
        if hit:
            bad.append(f"site.js My list text uses ranking or advice words: {hit.group(0)!r}")
        # Ordering by swing on past days is allowed (Kshitij, Dec 30: "Go with
        # both"), with the line that it isn't a ranking of what to own.
        if ("doesn\\u2019t suggest anything to buy or sell" not in m.group(1)
                or "not by which is better to own" not in m.group(1)):
            bad.append("site.js: My list lost its line that it doesn't suggest anything or rank what to own")
    # A new build's stocks.json loads at once: pages carry the build's tag and
    # site.js asks for stocks.json with it (assets are cached an hour).
    if "'assets/stocks.json' + (build ? '?v=' + build : '')" not in js:
        bad.append("site.js: stocks.json is fetched without the build's tag, so a new build's data can wait an hour")
    for page in ("index.html", "my-list/index.html"):
        if not re.search(r'<body[^>]* data-build="\d{14}"', (dist / page).read_text(encoding="utf-8")):
            bad.append(f"{page}: no build tag on the page")
    if "var MAX = 10;" not in js:
        bad.append("site.js: My list should hold at most 10 stocks")
    for page, words in (("privacy", "My list"), ("how-it-works", "My list")):
        if words not in (dist / page / "index.html").read_text(encoding="utf-8"):
            bad.append(f"{page} page doesn't explain My list")

    for b in bad:
        print(f"::error title=My list check::{b}")
    print(f"My list check: {len(pages)} stock pages, {len(stocks)} in stocks.json, {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
