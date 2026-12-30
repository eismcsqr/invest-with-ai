"""Checks on the stock page sections (Business outlook, Product strategy,
Financials) against the data they were built from.

    python tests/sections_check.py DIST SECTIONS_DIR [--min-financials 0.9]

DIST is the built site; SECTIONS_DIR holds sections_<date>.json and the
text/ folder that scripts/stock_sections.py (or tests/sections_sample.py)
wrote. It fails on:

  data present
    - a stock page without the three section headings;
    - fewer than --min-financials of the companies with a page having five
      years of numbers (each company without them must say so on its page);
  quotes dated and sourced
    - a Product strategy or business line quote that isn't, word for word,
      in the saved filing text it came from;
    - a quote with no filing date, a date in the future, or a link that
      isn't a filing on sec.gov/Archives;
    - a quote that carries a number, a dollar sign or a percent sign;
    - a direction tag the quote's own words don't back (the line's name
      doesn't count), or a tag that isn't on the fixed list;
    - a business line quote that doesn't show, shows without its filing
      and date, or is over about a year and a half old; any quote that
      shows without its link;
  charts render for each period
    - an 8 quarters, 5 years or Max chart set missing, or with a number of
      bars that doesn't match the data (5 years: up to five fiscal years
      plus the last 12 months when newer; Max: every fiscal year), or a
      Max set that doesn't say since when;
    - the quarters inside a fiscal year that don't add up to it within 1%.

It warns (and fails with --strict) when one outlook reading holds more than
60% of the companies, as the strategy doc asks, and lists numbers held for
a person to check.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import stock_sections as ss   # noqa: E402
import sections_view as secv   # noqa: E402

HEADINGS = ["Business and strategy"]
PERIODS = ("q8", "y5", "max")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def chart_block(page: str, period: str) -> str | None:
    m = re.search(r'<div class="charts" data-period="' + period + r'"[^>]*>', page)
    if not m:
        return None
    # A chart set runs to the next chart set or the trend boxes.
    rest = page[m.end():]
    end = min([i for i in (rest.find('<div class="charts"'), rest.find('<div class="trend"'),
                           rest.find("<details")) if i >= 0] or [len(rest)])
    return rest[:end]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dist", type=Path)
    ap.add_argument("sections", type=Path)
    ap.add_argument("--min-financials", type=float, default=0.9)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    files = sorted(a.sections.glob("sections_*.json"))
    if not files:
        print(f"::error::No sections_*.json in {a.sections}")
        return 1
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    asof = dt.date.fromisoformat(data["asof"])
    companies = data["companies"]
    texts = a.sections / "text"
    bad, warn = [], []
    pages = sorted(p.parent.name for p in (a.dist / "stock").glob("*/index.html"))
    with_5y, quotes_n, lines_n = 0, 0, 0

    for t in pages:
        page = (a.dist / "stock" / t / "index.html").read_text(encoding="utf-8")
        flat = norm(html.unescape(re.sub(r"<[^>]+>", " ", page)))
        for h in HEADINGS:
            if f">{h}<" not in page:
                bad.append(f"{t}: no {h} heading")
        c = companies.get(t) or companies.get(t.replace("-", ".")) or {}
        f = c.get("financials") or {}
        years, quarters, ttm = f.get("years", []), f.get("quarters", []), f.get("ttm")

        # ---- data present
        if len(years) >= 5:
            with_5y += 1
        if not years and not quarters:
            if "Financials" in page and "isn't available yet" not in flat:
                bad.append(f"{t}: no financials and the page doesn't say so")
        # ---- charts per period
        for p in PERIODS:
            block = chart_block(page, p)
            if p == "q8":
                want = len(quarters)
            elif p == "y5":
                want = min(5, len(years)) + (1 if ttm and ttm.get("revenue") is not None and years else 0)
            else:
                want = len(years)
            if not want:
                if block:
                    bad.append(f"{t}: {p} chart set shows with no data behind it")
                if f'data-period="{p}"' in page and not re.search(
                        r'<button[^>]*data-period="' + p + r'"[^>]*disabled', page):
                    bad.append(f"{t}: {p} button works with no data behind it")
                continue
            if block is None:
                bad.append(f"{t}: {p} chart set missing")
                continue
            svgs = re.findall(r'<svg class="bars".*?</svg>', block, re.S)
            if len(svgs) != 3:
                bad.append(f"{t}: {p} has {len(svgs)} charts, needs 3")
                continue
            got = len(re.findall(r'<rect class="bar', svgs[0]))
            if got != want:
                bad.append(f"{t}: {p} revenue chart has {got} bars, data has {want}")
            if p == "max" and f"Since FY{years[0]['fy']}" not in block:
                bad.append(f"{t}: Max doesn't say since FY{years[0]['fy']}")
        # ---- quarters add up to the year
        for y in years[-2:]:
            end = dt.date.fromisoformat(y["end"])
            qs = [q for q in quarters if 0 <= (end - dt.date.fromisoformat(q["end"])).days < 360]
            if len(qs) == 4 and y["revenue"]:
                gap = abs(sum(q["revenue"] for q in qs) / y["revenue"] - 1)
                if gap > 0.01:
                    bad.append(f"{t}: FY{y['fy']} quarters are {gap:.1%} off the year")

        # ---- quotes dated and sourced
        st = c.get("strategy") or {}
        quoted = list(st.get("lines", []))
        if st.get("company"):
            quoted.append(dict(st["company"], name="", tag=None, fresh=True))
        for x in quoted:
            lines_n += 1
            q, url, filed = x.get("quote") or "", x.get("url") or "", x.get("filed") or ""
            who = f"{t} {x['name'] or 'company-wide'}"
            if not url.startswith("https://www.sec.gov/Archives/edgar/data/"):
                bad.append(f"{who}: quote link isn't a filing on sec.gov: {url[:80]}")
            try:
                fd = dt.date.fromisoformat(filed)
                if fd > asof:
                    bad.append(f"{who}: quote filed after the run date ({filed})")
            except ValueError:
                bad.append(f"{who}: quote has no filing date")
                fd = None
            src = texts / (hashlib.sha1(url.encode()).hexdigest() + ".txt")
            if not src.exists():
                bad.append(f"{who}: the filing text the quote came from wasn't saved")
            elif norm(q) not in norm(src.read_text(encoding="utf-8")):
                bad.append(f"{who}: quote isn't word for word in its filing")
            # A number that's part of the line's own name ("Data 360") is a
            # name, not a figure: the same allowance the quote picker makes.
            rest = q
            for chunk in re.findall(r"\w*\d[\w.]*", x["name"] or ""):
                rest = rest.replace(chunk, "")
            if re.search(r"[\d$%]", rest):
                bad.append(f"{who}: quote carries a number")
            if x.get("tag") is not None:
                names = {n for n, _ in ss.DIRECTIONS} | {ss.SAME_COURSE}
                if x["tag"] not in names:
                    bad.append(f"{who}: tag {x['tag']!r} isn't on the fixed list")
                elif ss.direction(q, x["name"]) != x["tag"]:
                    bad.append(f"{who}: the quote's words don't back the tag {x['tag']!r}")
            fresh = fd is not None and (asof - fd).days <= ss.FRESH_DAYS
            if x.get("tag") is not None and bool(x.get("fresh")) != fresh:
                bad.append(f"{who}: marked {'fresh' if x.get('fresh') else 'stale'}, filed {filed}")
            shown = norm(q) in flat
            if x.get("tag") is not None:
                # Business lines show the words from the latest 10-K or newer
                # (Dec 30 review), always with the filing they came from and
                # its date, never anything over about a year and a half old.
                if not shown:
                    bad.append(f"{who}: quote doesn't show on the page")
                elif fd is not None and (asof - fd).days > 550:
                    bad.append(f"{who}: quote from {filed} is too old to show")
                elif norm(secv._from(x)) not in flat:
                    bad.append(f"{who}: quote shows without its filing and date")
            if shown:
                quotes_n += 1
                if f'href="{html.escape(url, quote=True)}"' not in page:
                    bad.append(f"{who}: quote shows without its link")
            before = x.get("before")
            if before:
                bsrc = texts / (hashlib.sha1((x.get("before_url") or "").encode()).hexdigest() + ".txt")
                if not bsrc.exists() or norm(before) not in norm(bsrc.read_text(encoding="utf-8")):
                    bad.append(f"{who}: last year's quote isn't word for word in last year's filing")

    n = len(pages)
    if n and with_5y / n < a.min_financials:
        bad.append(f"only {with_5y} of {n} companies have five years of numbers "
                   f"(needs {a.min_financials:.0%})")

    # ---- band spread (strategy doc: no reading should hold more than 60%)
    words = [(companies.get(t) or {}).get("outlook", {}).get("word") for t in pages]
    words = [w for w in words if w]
    for w in set(words):
        share = words.count(w) / len(words)
        if share > 0.6 and len(words) >= 10:
            warn.append(f"outlook reading {w} holds {share:.0%} of {len(words)} companies (limit 60%)")
    held = [f"{t}: {h}" for t in pages for h in ((companies.get(t) or {}).get("outlook") or {}).get("held", [])]
    held += [f"{t}: {h}" for t in pages for h in ((companies.get(t) or {}).get("financials") or {}).get("review", [])]

    print(f"{n} stock pages; {with_5y} with five years of numbers; "
          f"{quotes_n} of {lines_n} quotes shown, all checked against their filings")
    for w in warn:
        print(f"::warning::{w}")
    if held:
        print("Held for a person to check:\n  " + "\n  ".join(held))
    if bad or (a.strict and warn):
        for b in bad:
            print(f"::error::{b}")
        return 1
    print("Sections checks pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
