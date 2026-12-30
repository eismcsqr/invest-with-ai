#!/usr/bin/env python3
"""Ready-made What if in a real browser (design approved Dec 30, 2026: "Go
with both"), at desktop (1440 x 900) and phone (390 x 844) widths, on a
built site served locally:

1. Stock page card: the numbers on the card equal What if's own run. The
   card's button opens What if with only that change on, at A lot; a run
   there gives the same middle and 8 in 10 ranges, for the change and for
   ordinary days, and the same words (wider, calmer or about like usual;
   leaning up or down only where the card says so). Each other chip opens
   What if with its change on. A stock with no checked change shows the
   no-result card with quick starts and no numbers.
2. My list (What if, across your list): rows match assets/stocks.json; the
   checked stocks are ordered by swing, biggest first, and A to Z reorders
   them; stocks not checked sit at the bottom with no verdict; every change
   chip redraws the rows for that change; a row's link opens What if with
   that change on and a run there equals the row's numbers.
3. Home (Start from a what if): each chip shows its change's panel and
   hides the others; an item's link opens What if with that change on and
   a run there equals stocks.json.
4. Layout on every page: no sideways scroll, nothing in the new parts
   sticks out of the screen or has its text cut off, no script error, no
   "undefined", "NaN" or "null".

Screenshots go to --out (flow-ready-<where>-<view>.png).

Usage: python tests/prominence_flow.py BASE_URL DIST --page stock/NVDA/ [--page ...] --list T,T,... [--out DIR]
Exits 1 on any problem.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import what_if_ready_view as wrv                        # noqa: E402
from visual_check import access_headers, add_access    # noqa: E402

VIEWS = {"desktop": {"width": 1440, "height": 900}, "phone": {"width": 390, "height": 844}}
BAD_WORDS = re.compile(r"\b(undefined|NaN|null|Infinity)\b|[\u2212+]0(\.0+)?%")
SWING_JS = {"wider": "Wider swings than usual", "calmer": "Calmer than usual", "about": "Swings about like usual"}
LEAN_JS = {"up": "leaning up", "down": "leaning down", "none": "no clear direction"}

LAYOUT_JS = r"""
(sel) => {
  const out = [];
  const doc = document.documentElement;
  if (doc.scrollWidth > doc.clientWidth + 1) out.push(`page scrolls sideways (${doc.scrollWidth} > ${doc.clientWidth})`);
  document.querySelectorAll(sel).forEach(root => root.querySelectorAll('*').forEach(el => {
    if (!el.offsetParent && getComputedStyle(el).position !== 'fixed') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    const cls = (el.className && el.className.baseVal !== undefined) ? el.className.baseVal : el.className;
    if (r.right > doc.clientWidth + 1 || r.left < -1) out.push(`${el.tagName.toLowerCase()}.${cls} sticks out of the screen`);
    const cs = getComputedStyle(el);
    const hides = ['hidden', 'clip'].includes(cs.overflowX) || ['hidden', 'clip'].includes(cs.overflowY);
    if (hides && el.textContent.trim() && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 2))
      out.push(`text cut off in ${el.tagName.toLowerCase()}.${cls}`);
    if ((el.tagName === 'BUTTON' || el.tagName === 'A') && el.scrollWidth > el.clientWidth + 1 && cs.overflowX !== 'visible')
      out.push(`text cut off: "${el.textContent.trim()}"`);
  }));
  return out.slice(0, 20);
}
"""


def vals(mid, lo, hi):
    return f"{wrv.pct(mid)} middle \u00b7 {wrv.pct(lo)} to {wrv.pct(hi)}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("dist", type=Path)
    ap.add_argument("--page", action="append", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    base = a.base.rstrip("/") + "/"
    out = Path(a.out) if a.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    sj = json.loads((a.dist / "assets" / "stocks.json").read_text(encoding="utf-8"))
    S = sj["stocks"]
    bad: list[str] = []
    runs = 0
    kw = {}
    if os.environ.get("CHROMIUM_PATH"):   # a local Chromium, for runs outside PR checks
        kw = {"executable_path": os.environ["CHROMIUM_PATH"],
              "args": ["--no-sandbox", "--single-process", "--no-zygote", "--disable-gpu", "--headless=new"]}

    with sync_playwright() as p:
        for vname, vp in VIEWS.items():
            browser = p.chromium.launch(**kw)
            ctx = browser.new_context(viewport=vp)
            add_access(ctx, urlparse(base).hostname, access_headers())
            ctx.route(re.compile(r"https?://[^/]*(tradingview|googleapis|gstatic)[^/]*/.*"), lambda r: r.abort())
            page = ctx.new_page()
            errs: list[str] = []
            page.on("pageerror", lambda e: errs.append(str(e)))

            def check(ok, what, tag=vname):
                if not ok:
                    bad.append(f"{tag}: {what}")

            def shot(name):
                if out:
                    page.screenshot(path=str(out / f"flow-ready-{name}-{vname}.png"), full_page=True)

            def layout(sel, where):
                for b in page.evaluate(LAYOUT_JS, sel):
                    bad.append(f"{vname} {where}: {b}")
                for el in page.locator(sel).all():
                    m = BAD_WORDS.search(el.inner_text())
                    check(not m, f"{where}: the word {m.group(0) if m else ''} shows")

            def run_here(key, where):
                """On a What if page opened from a link: only `key` is on, at A
                lot, in Basic; run it and return the result."""
                nonlocal runs
                page.wait_for_selector("[data-whatif]")
                on = page.evaluate("""() => [...document.querySelectorAll('[data-view="basic"] [data-lever]')]
                    .filter(l => l.querySelector('[data-sw]') && l.querySelector('[data-sw]').getAttribute('aria-pressed') === 'true')
                    .map(l => [l.getAttribute('data-lever'), (l.querySelector('[aria-pressed="true"][data-v]:not([data-sw])') || {}).textContent])""")
                check([x[0] for x in on] == [key], f"{where}: What if opened with {on}, want only {key} on")
                sel = ".runbar.desk [data-run]" if vname == "desktop" else ".stickrun [data-run]"
                page.locator(sel).click()
                page.wait_for_function("() => window.__whatIf && window.__whatIf.past")
                runs += 1
                L = page.evaluate("() => JSON.parse(JSON.stringify(window.__whatIf))")
                mk = L["picks"]["market"]
                check(len(mk) == 1 and mk[0]["key"] == key and mk[0]["step"] == "lot",
                      f"{where}: What if ran {[(m['key'], m['step']) for m in mk]}")
                head = page.locator('[data-res="past"] .res-h').inner_text()
                return L["past"], head

            # 1. Stock page cards
            for path in a.page:
                t = path.strip("/").split("/")[1]
                where = f"card {t}"
                page.goto(base + path, wait_until="domcontentloaded")
                page.evaluate("() => localStorage.clear()")
                card = page.locator("section.wic")
                check(card.count() == 1 and card.is_visible(), f"{where}: no card")
                if not card.count():
                    continue
                layout("section.wic", where)
                shot(f"card-{t}")
                key = card.get_attribute("data-wic")
                if key == "none":
                    txt = card.inner_text()
                    check("%" not in txt, f"{where}: no-result card shows numbers")
                    check(card.locator(".wic-more .qchip").count() >= 2, f"{where}: no quick starts")
                    continue
                you, ord_ = card.locator("[data-wic-you]").inner_text(), card.locator("[data-wic-ord]").inner_text()
                head = card.locator(".wic-t").inner_text()
                chips = card.locator("[data-wic-chip]").evaluate_all("els => els.map(e => e.getAttribute('data-wic-chip'))")
                card.locator("[data-wic-open]").click()
                page.wait_for_url(re.compile(r"/what-if/"))
                past, jhead = run_here(key, where)
                check(you == vals(past["mid"], past["lo"], past["hi"]), f"{where}: card {you!r} vs What if {vals(past['mid'], past['lo'], past['hi'])!r}")
                check(ord_ == vals(past["omid"], past["olo"], past["ohi"]), f"{where}: card ordinary {ord_!r} vs What if")
                w = S[t]["wi"][key]
                sw = {"w": "wider", "c": "calmer", "a": "about"}[w[7][0]]
                ln = {"u": "up", "d": "down", "n": "none"}[w[7][1]]
                check(jhead.startswith(SWING_JS[sw]), f"{where}: What if says {jhead!r}, card data says {sw}")
                check(LEAN_JS[ln] in jhead,
                      f"{where}: What if lean {jhead!r} vs card {ln}")
                check(("leaned up" in head) == (ln == "up") and ("leaned down" in head) == (ln == "down"),
                      f"{where}: card headline lean {head!r} vs {ln}")
                for c in chips[:2]:
                    page.goto(base + path, wait_until="domcontentloaded")
                    page.locator(f'[data-wic-chip="{c}"]').click()
                    page.wait_for_url(re.compile(r"/what-if/"))
                    run_here(c, f"{where} chip {c}")

            # 2. My list
            tick = [x for x in a.list.split(",") if x in S]
            page.goto(base + "my-list/#" + ",".join(tick), wait_until="domcontentloaded")
            page.evaluate("() => localStorage.clear()")
            page.reload(wait_until="domcontentloaded")
            sec = page.locator("[data-wsx]")
            sec.wait_for()
            layout("[data-wsx]", "My list")
            shot("mylist")
            keys = sec.locator("[data-wsx-key]").evaluate_all("els => els.map(e => e.getAttribute('data-wsx-key'))")
            check(keys and keys[0] == "rates", f"My list: change chips {keys}")
            for k in keys:
                sec = page.locator("[data-wsx]")
                sec.locator(f'[data-wsx-key="{k}"]').click()
                sec = page.locator("[data-wsx]")
                check(sec.locator(f'[data-wsx-key="{k}"]').get_attribute("aria-pressed") == "true", f"My list: chip {k} not picked")
                rows = sec.locator(".wr[data-t]").evaluate_all(
                    "els => els.map(e => [e.getAttribute('data-t'), e.hasAttribute('data-nc'), e.innerText])")
                ok = [r for r in rows if not r[1]]
                nc = [r for r in rows if r[1]]
                want_ok = sorted([t for t in tick if S[t].get("wi", {}).get(k) and S[t]["wi"][k][7][2] == "1"],
                                 key=lambda t: (-S[t]["wi"][k][6], S[t]["n"].lower()))
                check([r[0] for r in ok] == want_ok, f"My list {k}: order {[r[0] for r in ok]} vs {want_ok}")
                check(set(r[0] for r in nc) == set(tick) - set(want_ok), f"My list {k}: not checked rows {[r[0] for r in nc]}")
                check(rows == ok + nc, f"My list {k}: a not-checked row sits above a checked one")
                for t, _, txt in ok:
                    w = S[t]["wi"][k]
                    check(f"{wrv.pct(w[1])} to {wrv.pct(w[2])}" in txt and f"usual {wrv.pct(w[4])} to {wrv.pct(w[5])}" in txt,
                          f"My list {k} {t}: numbers don't match stocks.json")
                for t, _, txt in nc:
                    check(not re.search(r"Wider|Calmer|about like|leaned|%", txt), f"My list {k} {t}: not checked row has a verdict")
                if len(ok) >= 2:
                    sec.locator('[data-wsx-order="az"]').click()
                    sec = page.locator("[data-wsx]")
                    az = sec.locator(".wr[data-t]:not([data-nc])").evaluate_all("els => els.map(e => e.getAttribute('data-t'))")
                    check(az == sorted(want_ok, key=lambda t: S[t]["n"].lower()), f"My list {k}: A to Z order {az}")
                    sec.locator('[data-wsx-order="swing"]').click()
            # a row's link, run there
            page.locator('[data-wsx] [data-wsx-key="rates"]').click()
            first = page.locator("[data-wsx] .wr[data-t]:not([data-nc]) .co a").first
            if first.count():
                t = page.locator("[data-wsx] .wr[data-t]:not([data-nc])").first.get_attribute("data-t")
                first.click()
                page.wait_for_url(re.compile(r"/what-if/"))
                past, _ = run_here("rates", f"My list link {t}")
                w = S[t]["wi"]["rates"]
                got = [round(past[x], 6) for x in ("mid", "lo", "hi", "omid", "olo", "ohi")]
                check(got == w[:6], f"My list link {t}: What if {got} vs stocks.json {w[:6]}")

            # 3. Home
            page.goto(base, wait_until="domcontentloaded")
            whm = page.locator("section.whm")
            check(whm.count() == 1, "home: no Start from a what if")
            if whm.count():
                layout("section.whm", "home")
                shot("home")
                hk = whm.locator("[data-whm]").evaluate_all("els => els.map(e => e.getAttribute('data-whm'))")
                for k in hk:
                    whm.locator(f'[data-whm="{k}"]').click()
                    vis = page.evaluate("() => [...document.querySelectorAll('[data-whm-p]')].filter(p => !p.hidden && getComputedStyle(p).display !== 'none').map(p => p.getAttribute('data-whm-p'))")
                    check(vis == [k], f"home: chip {k} shows panels {vis}")
                whm.locator(f'[data-whm="{hk[0]}"]').click()
                item = page.locator(f'[data-whm-p="{hk[0]}"] .whm-it a').first
                if item.count():
                    t = page.locator(f'[data-whm-p="{hk[0]}"] .whm-it').first.get_attribute("data-t")
                    item.click()
                    page.wait_for_url(re.compile(r"/what-if/"))
                    past, _ = run_here(hk[0], f"home link {t}")
                    w = S[t]["wi"][hk[0]]
                    got = [round(past[x], 6) for x in ("mid", "lo", "hi", "omid", "olo", "ohi")]
                    check(got == w[:6], f"home link {t}: What if {got} vs stocks.json {w[:6]}")
            check(not errs, f"script errors: {errs[:3]}")
            ctx.close()
            browser.close()
    print(f"Ready-made What if flow: {runs} runs checked against cards, My list and home")
    for b in bad[:60]:
        print(f"::error::{b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
