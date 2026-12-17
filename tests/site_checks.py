"""Checks on a built site (dist/), run after every build: in PR checks on
the sample companies and in the Site workflow on the real build.

The redesign (design canvas, approved Dec 13) narrowed the site to the MVP
list of tech companies and cut the stock page's first view to about 230
words. These checks hold the build to that:

- every stock page is a company on the MVP list (config/mvp_list.csv), and
  at least --min-pages of them came out;
- the home and all-companies pages say "tech" and list exactly the pages built;
- every stock page has its sections (What can move this stock, Economy,
  Business outlook, Product strategy, Financials), the indexes the list gives it under its name,
  and no [bracketed] placeholder text;
- the first view of a stock page (everything outside the closed "More" parts,
  the price card and the footer) stays at or under --max-words;
- assets/stocks.json has the same companies as the pages.

    python tests/site_checks.py DIST [--min-pages N] [--max-words 480]
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MVP_LIST = ROOT / "config" / "mvp_list.csv"
SECTIONS = ["What can move this stock", "Economy", "Business outlook", "Product strategy", "Financials"]


class FirstView(HTMLParser):
    """Words a visitor sees before opening anything: the <main> text, minus
    closed <details> bodies (the summary line still counts), the price card
    and hidden elements."""

    VOID = {"br", "img", "input", "meta", "link", "hr", "source", "wbr"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, bool]] = []   # (tag, hides its text)
        self.in_main = False
        self.words: list[str] = []

    def hidden(self) -> bool:
        return any(h for _, h in self.stack)

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        a = dict(attrs)
        if tag == "main":
            self.in_main = True
        cls = a.get("class") or ""
        # Chart labels inside an SVG are read as a picture, not as words.
        hide = ("hidden" in a or "price-card" in cls or a.get("aria-hidden") == "true" or tag == "svg")
        # A closed <details>: only its <summary> shows.
        parent_details = self.stack and self.stack[-1][0] == "details*"
        if tag == "details" and "open" not in a:
            self.stack.append(("details*", False))
            return
        if parent_details and tag != "summary":
            hide = True
        self.stack.append((tag, hide))

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if tag == "main":
            self.in_main = False
        want = "details*" if tag == "details" else tag
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] in (want, tag):
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.in_main and not self.hidden():
            self.words += re.findall(r"[A-Za-z0-9][\w'’.&%+−-]*", data)


def first_view_words(page: str) -> int:
    p = FirstView()
    p.feed(page)
    return len(p.words)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dist", type=Path)
    ap.add_argument("--min-pages", type=int, default=70)
    # The stock page design approved Dec 16 (Business outlook, Product strategy
    # and Financials, each with its numbers and quotes up front) runs to about
    # 400 words before anything is opened (430 with chart labels). Real
    # companies' quotes run longer than the design's samples (up to 455 words
    # on the first SEC run); the limit keeps pages near the design.
    ap.add_argument("--max-words", type=int, default=480)
    a = ap.parse_args()
    d = a.dist
    with MVP_LIST.open(newline="") as f:
        mvp = {r["ticker"]: r for r in csv.DictReader(f)}
    bad: list[str] = []

    pages = sorted(p.name for p in (d / "stock").iterdir() if (p / "index.html").exists())
    off = [t for t in pages if t not in mvp]
    if off:
        bad.append(f"pages for companies not on the MVP list: {', '.join(off)}")
    if len(pages) < a.min_pages:
        bad.append(f"only {len(pages)} stock pages (want at least {a.min_pages})")

    home = (d / "index.html").read_text(encoding="utf-8")
    if "Understand any tech stock" not in home:
        bad.append("home page lacks its tech heading")
    allp = (d / "all" / "index.html").read_text(encoding="utf-8")
    if "All tech companies, A to Z" not in allp:
        bad.append("all-companies page lacks its tech heading")
    listed = re.findall(r'href="\.\./stock/([A-Z0-9-]+)/"', allp)
    if sorted(listed) != pages:
        bad.append(f"all-companies page lists {len(listed)} companies, {len(pages)} pages were built")

    words = {}
    for t in pages:
        s = (d / "stock" / t / "index.html").read_text(encoding="utf-8")
        text = html.unescape(re.sub(r"<[^>]+>", " ", s))
        for sec in SECTIONS:
            if f">{html.escape(sec, quote=False)}<" not in s and f">{sec}<" not in s:
                bad.append(f"{t}: no {sec} section")
        if re.search(r"\[[^\]]{1,40}\]", text):
            bad.append(f"{t}: bracketed placeholder text on the page")
        want = [x.strip() for x in mvp[t]["indexes"].split(";") if x.strip()]
        sub = re.search(r'<div class="who">.*?<p class="small">(.*?)</p>', s, re.S)
        shown = html.unescape(sub.group(1)) if sub else ""
        for ix in want:
            if ix not in shown:
                bad.append(f"{t}: index {ix} missing under the name")
        if mvp[t].get("confidence") == "Low" and "less sure about this company" not in text:
            bad.append(f"{t}: on the list as Low confidence but the page doesn't say so")
        words[t] = first_view_words(s)
        if words[t] > a.max_words:
            bad.append(f"{t}: first view is {words[t]} words (limit {a.max_words})")

    stocks = json.loads((d / "assets" / "stocks.json").read_text(encoding="utf-8"))["stocks"]
    if sorted(stocks) != pages:
        bad.append("assets/stocks.json doesn't match the pages built")

    if words:
        w = sorted(words.values())
        print(f"{len(pages)} stock pages; first view {w[0]} to {w[-1]} words "
              f"(median {w[len(w) // 2]})")
    for b in bad:
        print(f"::error::{b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
