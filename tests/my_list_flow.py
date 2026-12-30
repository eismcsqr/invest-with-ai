#!/usr/bin/env python3
"""My list in a real browser: the list rules, the counts and privacy.

Runs against a built site served locally (as in PR checks) and checks:

  1. Empty page: the start box shows, the Add and Copy link buttons wait,
     and the header count is hidden.
  2. A quick pick adds a stock; the list goes into the page address and this
     browser's storage, and the header count shows 1.
  3. Add a stock: searching and pressing Enter adds the first match, and the
     table stays A to Z.
  4. The link wins over storage, duplicates and unknown tickers are dropped.
  5. Each shared-driver count on the page equals the count worked out here
     from assets/stocks.json, and so does each economy date's count.
  6. Removing a stock takes it out of the table, the address and storage.
  7. Stock page: Add to My list turns into On My list and back, the header
     count follows, and with 10 stocks already the page says to remove one.
  8. No request to our own site carries the list (only page, style, script
     and stocks.json files are asked for).
  9. The page never uses ranking or buy and sell words.

Usage: python tests/my_list_flow.py BASE_URL DIST [--out DIR]
DIST is the built site folder (for stocks.json). Writes screenshots to DIR
when given. Exits 1 on any problem.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

BANNED = re.compile(r"\b(top pick|best stocks?|strong buy|we recommend|you should (buy|sell)|"
                    r"buy now|sell now|outperform)\b", re.I)
OWN_FILES = re.compile(r"/(|[a-z-]+/|stock/[A-Z0-9-]+/|favicon\.ico|assets/[a-z.-]+\.(css|js|json|svg))(\?v=[0-9A-Za-z]+)?$")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("dist")
    ap.add_argument("--out")
    a = ap.parse_args()
    base = a.base.rstrip("/") + "/"
    host = urlparse(base).netloc
    data = json.loads((Path(a.dist) / "assets" / "stocks.json").read_text(encoding="utf-8"))
    stocks = data["stocks"]
    known = sorted(stocks, key=lambda t: stocks[t]["n"].lower())
    out = Path(a.out) if a.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    bad: list[str] = []

    def check(ok, what):
        if not ok:
            bad.append(what)

    def shot(page, name):
        if out:
            page.screenshot(path=str(out / f"flow-{name}.png"), full_page=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        own = []
        ctx.on("request", lambda r: own.append(r.url) if urlparse(r.url).netloc == host else None)
        page = ctx.new_page()
        page.on("pageerror", lambda e: bad.append(f"script error: {e}"))
        rows = page.locator(".wl.mine tbody tr")

        def stored():
            return page.evaluate("() => JSON.parse(localStorage.getItem('iwai.mylist') || '[]')")

        def wait_list():
            page.locator("[data-list-view] .loading").wait_for(state="detached", timeout=15000)

        # 1. Empty.
        page.goto(base + "my-list/")
        wait_list()
        check(page.locator("#h-empty").count() == 1, "empty page: start box missing")
        check(page.locator("[data-open-add]").is_hidden(), "empty page: Add a stock button should wait in the start box")
        check(page.locator("[data-copy-link]").is_hidden(), "empty page: Copy link should be hidden")
        check(page.locator(".site-h [data-list-count]").is_hidden(), "empty page: header count should be hidden")
        shot(page, "empty")

        # 2. Quick pick.
        quick = page.locator(".quick button")
        check(quick.count() >= 1, "empty page: no quick picks")
        if quick.count():
            quick.first.click()
            check(rows.count() == 1, f"after a quick pick: {rows.count()} rows, expected 1")
            check(len(stored()) == 1, f"after a quick pick: storage holds {stored()}")
            check(re.search(r"#[A-Z]", page.url) is not None, f"after a quick pick: address has no list ({page.url})")
            check(page.locator(".site-h [data-list-count]").inner_text().strip() == "1", "header count should show 1")
            check("Add one more to compare" in page.locator(".call").inner_text(), "one stock: should ask for one more")

        # 3. Add a stock by search.
        have = stored()
        target = next((t for t in known if t not in have), None)
        if target:
            page.locator("[data-open-add]").click()
            page.locator("#aq").fill(target)
            page.locator("#aq").press("Enter")
            page.wait_for_timeout(300)
            check(target in stored(), f"search for {target} + Enter didn't add it ({stored()})")
            check(not page.locator("dialog.sheet").evaluate("d => d.open"), "the add sheet should close after adding")
            shown = [x.strip() for x in page.locator(".wl.mine td.co a").all_inner_texts()]
            check(shown == sorted(shown, key=str.lower), f"table isn't A to Z: {shown}")

        # 4. The link wins; duplicates and unknown tickers are dropped.
        pick = known[:5]
        page.goto(base + "my-list/#" + ",".join([pick[0], pick[0], "ZZZZ"] + pick[1:]))
        wait_list()
        check(rows.count() == len(pick), f"link with duplicates and an unknown ticker: {rows.count()} rows, expected {len(pick)}")
        check(sorted(stored()) == sorted(pick), f"storage {stored()} should match the link {pick}")
        shot(page, "five")

        # 5. Counts match stocks.json.
        n = len(pick)
        for k, name in data["drivers"].items():
            who = [t for t in pick if stocks[t]["e"][k][0] != 0]
            li = page.locator(".shd li", has=page.locator(".name", has_text=re.compile(f"^{re.escape(name)}$")))
            if not who:
                check(li.count() == 0, f"{name}: no stock leans on it but the page lists it")
                continue
            check(li.count() == 1, f"{name}: {len(who)} stocks lean on it but the page doesn't list it")
            if li.count():
                check(f"{len(who)} of {n}" in li.locator(".meter").inner_text(),
                      f"{name}: page says {li.locator('.meter').inner_text()!r}, expected {len(who)} of {n}")
        for date, label, tests in data["dates"]:
            who = [t for t in pick if any(stocks[t]["e"][k][0] != 0 for k in tests)]
            ev = page.locator(".rail .events li", has=page.locator(".ev-name", has_text=label))
            if who and ev.count():
                txt = ev.first.locator(".ev-who").inner_text()
                check((f"{len(who)} of your {n}" in txt) or (len(who) == n and f"all {n}" in txt),
                      f"{label}: page says {txt!r}, expected {len(who)} of {n}")
            elif who:
                bad.append(f"{label} tests {len(who)} of the list but isn't shown")

        # 9. Wording.
        text = page.locator("main").inner_text()
        hit = BANNED.search(text)
        check(hit is None, f"My list uses ranking or advice words: {hit.group(0) if hit else ''!r}")
        check("suggest anything to buy or sell" in text and "not by which is better to own" in text,
              "My list lost its line that it doesn't suggest anything or rank what to own")

        # 6. Remove.
        first = page.locator(".wl.mine td.co a").first.inner_text()
        page.locator(".wl.mine .xbtn").first.click()
        check(rows.count() == n - 1, f"after removing {first}: {rows.count()} rows")
        check(len(stored()) == n - 1, f"after removing {first}: storage {stored()}")
        check(page.url.count(",") == n - 2, f"after removing {first}: address {page.url}")

        # 7. Stock page button.
        t = pick[-1]
        page.evaluate("() => localStorage.setItem('iwai.mylist', '[]')")
        page.goto(base + f"stock/{t}/")
        b = page.locator(f'[data-add="{t}"]')
        try:
            b.wait_for(state="visible", timeout=10000)
        except Exception:
            pass
        check(b.is_visible(), f"{t}: Add to My list isn't shown")
        if b.is_visible():
            check("Add to My list" in b.inner_text(), f"{t}: button reads {b.inner_text()!r}")
            b.click()
            check("On My list" in b.inner_text() and b.get_attribute("aria-pressed") == "true", f"{t}: pressing didn't add it")
            check(stored() == [t], f"{t}: storage after adding {stored()}")
            check(page.locator(".site-h [data-list-count]").inner_text().strip() == "1", f"{t}: header count didn't follow")
            shot(page, "stock-added")
            b.click()
            check("Add to My list" in b.inner_text() and stored() == [], f"{t}: pressing again didn't remove it")
            page.evaluate("() => localStorage.setItem('iwai.mylist', JSON.stringify(Array.from({length: 10}, (_, i) => 'X' + i)))")
            page.reload()
            b.wait_for(state="visible", timeout=10000)
            b.click()
            check("Remove one first" in page.locator(".addrow .list-msg").inner_text(), f"{t}: full list should say to remove one")
            check(t not in stored(), f"{t}: a full list took an 11th stock")

        # 8. No request to our site carries the list.
        for u in own:
            path = urlparse(u).path + (("?" + urlparse(u).query) if urlparse(u).query else "")
            if not OWN_FILES.search(path) or "," in u:
                bad.append(f"request to our own site that isn't a plain page or file: {u}")
        browser.close()

    for x in bad:
        print(f"::error title=My list flow::{x}")
    print(f"My list flow: {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
