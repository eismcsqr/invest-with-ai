#!/usr/bin/env python3
"""The stock page rethink in a real browser: Your score and getting around.

Runs against a built site served locally (as in PR checks), at desktop
(1440 x 900) and phone (390 x 844) widths:

  1. Your score: with nothing picked the tile says No score yet. Picking two
     experts with calls and setting their weights changes the tile and the
     box above the experts to the score worked out here by hand from the
     calls in the page (+1, 0 or -1 times Low 1, Med 2, High 3, calls over a
     year old left out). Picking an expert with no call on the stock leaves
     the score as it was.
  2. The picks stay: after a reload, and on another stock page (the score
     there comes from the same picks and that page's calls). "Your experts"
     shows only the picked rows.
  3. Getting around: the What if tab opens What if; the way back at the top
     and Back under the results both return to the stock page; the
     browser's Back goes back the way it came. Section links in the bar move
     down the page without leaving it.
  4. Phone: the Menu button opens the site menu with its links and Escape
     closes it; the stock bar stays at the top while scrolling.
  5. On every page visited: no sideways scroll, no script error, and no
     "undefined", "NaN" or "null" on the page.

Screenshots go to --out (flow-experts-<view>-<step>.png).

Usage: python tests/experts_flow.py BASE_URL --page stock/NVDA/ --other stock/MSFT/ [--out DIR]
Exits 1 on any problem.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from visual_check import access_headers, add_access  # noqa: E402

VIEWS = {"desktop": {"width": 1440, "height": 900}, "phone": {"width": 390, "height": 844}}
PROBLEMS: list[str] = []
WEIGHT = {"Low": 1, "Med": 2, "High": 3}


def want(ok: bool, msg: str) -> None:
    if not ok:
        PROBLEMS.append(msg)
        print(f"::error title=Experts flow::{msg}")


def page_data(page) -> dict:
    return json.loads(page.locator("#ex-data").text_content())


def by_hand(data: dict, picks: dict) -> int | None:
    asof = dt.date.fromisoformat(data["asof"])
    num = den = 0
    for v in data["voices"]:
        w = picks.get(v["k"])
        if not w or v.get("s") is None or not v.get("d"):
            continue
        if (asof - dt.date.fromisoformat(v["d"])).days > data["old"]:
            continue
        num += w * v["s"]
        den += w
    return round(num / den * 100) if den else None


def signed(x: int) -> str:
    return f"+{x}" if x > 0 else f"\u2212{abs(x)}" if x < 0 else "0"


def healthy(page, where: str, errors: list) -> None:
    sw = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    want(sw <= 1, f"{where}: page scrolls sideways by {sw}px")
    body = page.locator("main").inner_text() if page.locator("main").count() else page.inner_text("body")
    for bad in ("undefined", "NaN", "null"):
        want(not re.search(rf"\b{bad}\b", body), f"{where}: the word {bad!r} shows on the page")
    for e in errors:
        want(False, f"{where}: script error: {e}")
    errors.clear()


def pick(page, key: str, weight: str | None = None) -> None:
    box = page.locator(f'[data-pick="{key}"]')
    box.scroll_into_view_if_needed()
    if not box.is_checked():
        box.check()
    if weight:
        page.locator(f'[data-weight="{key}"] [data-w="{WEIGHT[weight]}"]').click()


def flow(browser, base: str, stock: str, other: str, view: str, out: Path) -> None:
    ctx = browser.new_context(viewport=VIEWS[view])
    add_access(ctx, urlparse(base).hostname, access_headers())
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    url = base.rstrip("/") + "/" + stock
    page.goto(url, wait_until="domcontentloaded")
    tag = f"{view} {stock}"
    if not page.locator("[data-experts]").count():
        want(False, f"{tag}: no experts block")
        ctx.close()
        return
    data = page_data(page)
    tile = page.locator("[data-myscore] [data-ms-g]")
    want("No score yet" in tile.inner_text(), f"{tag}: tile before any pick reads {tile.inner_text()!r}")

    # 1. Two experts with calls this year, one positive and one negative where there are both.
    asof = dt.date.fromisoformat(data["asof"])
    fresh = [v for v in data["voices"] if v["k"] != "ceo" and v.get("s") is not None and v.get("d")
             and (asof - dt.date.fromisoformat(v["d"])).days <= data["old"]]
    pos = [v for v in fresh if v["s"] > 0]
    neg = [v for v in fresh if v["s"] <= 0]
    chosen = ([pos[0], neg[0]] if pos and neg else fresh[:2])
    want(len(chosen) == 2, f"{tag}: needs two experts with calls this year to test the score, has {len(chosen)}")
    picks: dict[str, int] = {}
    for v, w in zip(chosen, ("High", "Low")):
        pick(page, v["k"], w)
        picks[v["k"]] = WEIGHT[w]
    exp = by_hand(data, picks)
    got = tile.inner_text()
    want(exp is not None and signed(exp) in got, f"{tag}: score shows {got!r}, worked out by hand {exp}")
    box = page.locator("[data-msbox]").inner_text()
    want(exp is not None and signed(exp) in box, f"{tag}: box above the experts says {box!r}, expected {exp}")
    page.screenshot(path=str(out / f"flow-experts-{view}-picked.png"), full_page=False)
    none = [v for v in data["voices"] if v["k"] != "ceo" and v.get("s") is None]
    if none:
        pick(page, none[0]["k"], "Med")
        picks[none[0]["k"]] = 2
        want(signed(exp) in tile.inner_text(), f"{tag}: an expert with no call changed the score")
    # "Your experts" shows only picked rows.
    page.locator('[data-filter="mine"]').click()
    shown = page.locator(".vt:not(.ceo-t) tbody tr:not([hidden])")
    want(shown.count() == len(picks), f"{tag}: Your experts shows {shown.count()} rows, picked {len(picks)}")
    page.locator('[data-filter="all"]').click()
    healthy(page, f"{tag} after picks", errors)

    # 2. Picks stay after a reload and on another stock.
    page.reload(wait_until="domcontentloaded")
    want(signed(exp) in page.locator("[data-myscore] [data-ms-g]").inner_text(), f"{tag}: score lost after reload")
    want(all(page.locator(f'[data-pick="{k}"]').is_checked() for k in picks), f"{tag}: picks lost after reload")
    page.goto(base.rstrip("/") + "/" + other, wait_until="domcontentloaded")
    if page.locator("#ex-data").count():
        exp2 = by_hand(page_data(page), picks)
        got2 = page.locator("[data-myscore] [data-ms-g]").inner_text()
        want((exp2 is None and "No score yet" in got2) or (exp2 is not None and signed(exp2) in got2),
             f"{view} {other}: score with the same picks shows {got2!r}, worked out {exp2}")
        healthy(page, f"{view} {other}", errors)

    # 3. Getting around: stock -> What if -> back, and the browser's Back.
    page.goto(url, wait_until="domcontentloaded")
    wi = page.locator('.sbar .stabs a[href="what-if/"]')
    if wi.count():
        wi.click()
        page.wait_for_url("**/what-if/")
        healthy(page, f"{view} What if", errors)
        page.screenshot(path=str(out / f"flow-experts-{view}-whatif-top.png"), full_page=False)
        page.locator(".sbar [data-back]").click()
        page.wait_for_load_state("domcontentloaded")
        want(page.url.rstrip("/").endswith(stock.rstrip("/")), f"{view}: the way back at the top of What if lands on {page.url}")
        page.go_back()
        page.wait_for_load_state("domcontentloaded")
        want("/what-if/" in page.url, f"{view}: browser Back from the stock page should return to What if, got {page.url}")
        page.locator(".wi-back [data-back]").scroll_into_view_if_needed()
        page.locator(".wi-back [data-back]").click()
        page.wait_for_load_state("domcontentloaded")
        want(page.url.rstrip("/").endswith(stock.rstrip("/")), f"{view}: Back under the results lands on {page.url}")
    for sec in ("business", "moonshots"):
        link = page.locator(f'.sb-sec a[href="#{sec}"]')
        if link.count():
            before = page.url.split("#")[0]
            link.click()
            page.wait_for_timeout(400)
            want(page.url.split("#")[0] == before, f"{view}: the {sec} link left the page")
            top = page.evaluate(f"document.getElementById('{sec}').getBoundingClientRect().top")
            want(-5 <= top <= 200, f"{view}: after the {sec} link the section sits {top:.0f}px from the top")
    bar = page.evaluate("document.querySelector('.sbar').getBoundingClientRect().top")
    want(abs(bar) <= 1, f"{view}: the stock bar is {bar:.0f}px from the top while scrolled, should stay pinned")
    page.screenshot(path=str(out / f"flow-experts-{view}-moonshots.png"), full_page=False)

    # 4. Phone menu.
    if view == "phone":
        page.evaluate("window.scrollTo(0, 0)")
        btn = page.locator("[data-menu]")
        want(btn.is_visible(), "phone: Menu button not visible")
        btn.click()
        menu = page.locator("#site-menu")
        want(menu.is_visible(), "phone: Menu did not open")
        want(btn.get_attribute("aria-expanded") == "true", "phone: Menu button doesn't say it is open")
        for label in ("All companies", "How it works", "Data sources"):
            want(menu.get_by_text(label).is_visible(), f"phone: menu has no {label}")
        page.screenshot(path=str(out / f"flow-experts-{view}-menu.png"), full_page=False)
        page.keyboard.press("Escape")
        want(not menu.is_visible(), "phone: Escape did not close the menu")
    else:
        want(not page.locator("#site-menu").is_visible(), "desktop: the phone menu shows on desktop")
    healthy(page, f"{tag} end", errors)
    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("--page", default="stock/NVDA/")
    ap.add_argument("--other", default="stock/MSFT/")
    ap.add_argument("--out", type=Path, default=Path("shots"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for view in VIEWS:
            flow(browser, a.base, a.page, a.other, view, a.out)
        browser.close()
    print("Experts flow passes" if not PROBLEMS else f"Experts flow: {len(PROBLEMS)} problem(s)")
    return 1 if PROBLEMS else 0


if __name__ == "__main__":
    sys.exit(main())
