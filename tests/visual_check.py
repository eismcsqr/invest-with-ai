#!/usr/bin/env python3
"""Visual check: open the site in a real browser and fail on visible UX bugs.

Opens each page at desktop (1440 x 900) and phone (390 x 844) widths, in the
light palette, and stock pages in the dark palette too. For each view it saves
a full-page screenshot and fails when it finds:

  - the page scrolls sideways (content wider than the screen);
  - text cut off inside a box that hides its overflow (ellipsis on purpose
    is allowed);
  - an embed that didn't load, is cut short, or is hard to read: the price
    text must have at least 3:1 contrast with what shows behind it, and the
    frame must not show a light box on a dark page (or the reverse);
  - an embed that didn't load or is cut short: the TradingView price chart
    must show its whole widget (name, price, the chart drawn, and the row of
    time-range buttons) inside its frame, at least MIN_PRICE px tall, with
    no box around it hiding part of it; home-page mini charts must show at
    least MIN_MINI px;
  - a broken image;
  - an empty card or section (no text and nothing drawn in it);
  - on stock pages with the Financials period switch: a period (8 quarters,
    5 years, Max) whose three charts don't show, or show no bars. Each
    period gets its own screenshot of the Financials part, and the page is
    checked again with every "More" section opened.

Before the full-page screenshot the page is scrolled to the bottom and back,
so charts that load only when scrolled into view (the home page's mini
charts on a phone) have loaded.

Usage:
  python tests/visual_check.py BASE_URL --out DIR [--page PATH ...]

BASE_URL is the site root (a local server or a preview address). Needs
Playwright with Chromium (pip install playwright; python -m playwright
install --with-deps chromium). Writes DIR/*.png, DIR/report.json and
DIR/index.html (a page of every screenshot), prints GitHub annotations for
each problem, and exits 1 if any were found.

When the site sits behind Cloudflare Access (it is private to its owner), set
CF_ACCESS_CLIENT_ID and CF_ACCESS_CLIENT_SECRET to a service token's values.
They are sent only on requests to BASE_URL's own host, never to embeds such
as TradingView.
"""

import argparse
import io
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image
from playwright.sync_api import sync_playwright

VIEWS = {
    "desktop": {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 1,
                "is_mobile": False, "has_touch": False},
    "phone": {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2,
              "is_mobile": True, "has_touch": True},
}
DEFAULT_PAGES = ["", "stock/AAPL/", "how-it-works/", "sources/", "all/"]
# The price chart is 340 px tall on desktop and phones; anything shorter is
# cut off.
MIN_PRICE = {"desktop": 330, "phone": 330}
MIN_CONTRAST = 3.0  # price text against what shows behind it (WCAG large text)
MIN_MINI = 60
EMBED_WAIT = 25  # seconds to wait for TradingView to draw

PAGE_JS = r"""
() => {
  const out = [];
  const W = window.innerWidth;
  const vis = el => {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden') return false;
    if (el.closest('details:not([open]) > :not(summary)')) return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const label = el => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    if (el.className && typeof el.className === 'string')
      s += '.' + el.className.trim().split(/\s+/).slice(0, 3).join('.');
    const t = (el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 60);
    return t ? s + ' "' + t + '"' : s;
  };

  // 1. Sideways scroll.
  const sw = document.documentElement.scrollWidth;
  if (sw > W + 1) {
    const wide = [...document.querySelectorAll('body *')]
      .filter(el => vis(el) && el.getBoundingClientRect().right > W + 1)
      .filter(el => !el.parentElement || el.parentElement.getBoundingClientRect().right <= W + 1)
      .slice(0, 4).map(label);
    out.push({kind: 'sideways scroll', detail: 'page is ' + sw + 'px wide on a ' + W + 'px screen: ' + wide.join('; ')});
  }

  // 2. Text cut off inside a box that hides overflow.
  for (const el of document.querySelectorAll('main *, header *, footer *')) {
    if (!vis(el) || el.closest('.price-chart, .mini-chart, .vh, .skip')) continue;
    if (!(el.innerText || '').trim()) continue;
    const s = getComputedStyle(el);
    const hides = v => v === 'hidden' || v === 'clip';
    if (!hides(s.overflowX) && !hides(s.overflowY)) continue;
    if (s.textOverflow === 'ellipsis') continue;
    if (hides(s.overflowY) && el.scrollHeight > el.clientHeight + 2)
      out.push({kind: 'text cut off', detail: label(el) + ' shows ' + el.clientHeight + 'px of ' + el.scrollHeight + 'px'});
    else if (hides(s.overflowX) && el.scrollWidth > el.clientWidth + 2)
      out.push({kind: 'text cut off', detail: label(el) + ' shows ' + el.clientWidth + 'px of ' + el.scrollWidth + 'px wide'});
  }

  // 3. Embeds: the frame's visible height after every box around it clips it.
  const shown = el => {
    const r = el.getBoundingClientRect();
    let top = r.top, bottom = r.bottom;
    for (let a = el.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowY !== 'visible' || s.overflowX !== 'visible') {
        const ar = a.getBoundingClientRect();
        top = Math.max(top, ar.top); bottom = Math.min(bottom, ar.bottom);
      }
    }
    return {frame: Math.round(r.height), shown: Math.max(0, Math.round(bottom - top))};
  };
  const embeds = [];
  for (const box of document.querySelectorAll('.price-chart[data-symbol], .mini-chart[data-symbol]')) {
    if (!vis(box)) continue;
    const kind = box.classList.contains('mini-chart') ? 'mini' : 'price';
    const f = box.querySelector('iframe');
    const e = {kind, symbol: box.getAttribute('data-symbol'), loaded: !!f};
    if (f) Object.assign(e, shown(f), {src: f.src.split('#')[0]});
    // How the frame sits in our markup, for diagnosis.
    const path = [];
    for (let a = f; a && a !== box.parentElement; a = a && a.parentElement) {
      if (!a) break;
      const s = getComputedStyle(a);
      path.push(a.tagName.toLowerCase() + (a.className && typeof a.className === 'string' ? '.' + a.className.trim().split(/\s+/).join('.') : '')
        + ' h=' + Math.round(a.getBoundingClientRect().height) + ' overflow=' + s.overflowY
        + (a.getAttribute('style') ? ' style="' + a.getAttribute('style') + '"' : ''));
    }
    e.path = path;
    embeds.push(e);
  }

  // 4. Broken images.
  for (const img of document.images)
    if (vis(img) && img.complete && img.naturalWidth === 0)
      out.push({kind: 'broken image', detail: img.currentSrc || img.src});

  // 5. Empty cards and sections.
  for (const el of document.querySelectorAll('main section, main .card, main .part, main [role=region], main .tile')) {
    if (!vis(el)) continue;
    const text = (el.innerText || '').trim();
    if (!text && !el.querySelector('iframe, img, svg, canvas, video'))
      out.push({kind: 'empty section', detail: label(el)});
  }
  return {problems: out, embeds, width: W, scrollWidth: sw};
}
"""

# Inside TradingView's frame: is the whole widget inside the frame's viewport?
FRAME_JS = r"""
() => {
  const H = window.innerHeight;
  const canv = [...document.querySelectorAll('canvas')].map(c => c.getBoundingClientRect())
    .filter(r => r.width > 50 && r.height > 20);
  const chartH = canv.length ? Math.round(Math.max(...canv.map(r => Math.min(r.bottom, H) - Math.max(r.top, 0)))) : 0;
  let lowest = 0;
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if ((el.innerText || '').trim() && !el.children.length) lowest = Math.max(lowest, r.bottom);
  }
  const ranges = [...document.querySelectorAll('body *')].filter(el =>
    !el.children.length && /^(1D|1M|3M|1Y|5Y|ALL|All)$/.test((el.innerText || '').trim()));
  const rangesBottom = ranges.length ? Math.round(Math.max(...ranges.map(el => el.getBoundingClientRect().bottom))) : null;
  // The biggest text (the price): its color, to check against what shows behind.
  let big = null, bigSize = 0;
  for (const el of document.querySelectorAll('body *')) {
    if (el.children.length || !(el.innerText || '').trim()) continue;
    const s = getComputedStyle(el), f = parseFloat(s.fontSize);
    if (f > bigSize && el.getBoundingClientRect().height > 1) { big = s.color; bigSize = f; }
  }
  return {viewport: H, chart: chartH, lowestText: Math.round(lowest), rangesBottom, priceColor: big,
          text: (document.body.innerText || '').trim().slice(0, 80)};
}
"""


def rgb(css):
    """'rgb(1, 2, 3)' or 'rgba(1, 2, 3, 0.5)' -> (1, 2, 3)."""
    nums = css[css.index("(") + 1:css.index(")")].replace("/", ",").split(",")
    return tuple(round(float(x)) for x in nums[:3])


def luminance(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def backdrop(page):
    """The most common color in a screenshot of the price chart's frame:
    what shows behind the widget's text."""
    shot = page.locator(".price-chart iframe").first.screenshot()
    img = Image.open(io.BytesIO(shot)).convert("RGB")
    img.thumbnail((200, 200))
    counts = {}
    for px in img.getdata():
        key = tuple(v // 8 * 8 for v in px)
        counts[key] = counts.get(key, 0) + 1
    return max(counts, key=counts.get)


def check_embed(page, e, view):
    """Problems for one embed, using the page-side measure and, for the
    price chart, a look inside TradingView's frame."""
    out = []
    name = "price chart" if e["kind"] == "price" else "mini chart"
    where = e["symbol"]
    if not e.get("loaded"):
        return [{"kind": "embed missing", "detail": f"{name} {where}: no frame appeared"}]
    need = MIN_PRICE[view] if e["kind"] == "price" else MIN_MINI
    if e["shown"] < need:
        out.append({"kind": "embed cut short", "detail": f"{name} {where}: {e['shown']}px shown "
                    f"(frame {e['frame']}px), needs at least {need}px. Path: " + " > ".join(reversed(e["path"]))})
    if e["kind"] != "price":
        return out
    frame = next((f for f in page.frames if f.url.split("#")[0] == e["src"] or
                  (f.url and "tradingview" in f.url and "symbol-overview" in f.url)), None)
    if frame is None:
        out.append({"kind": "embed missing", "detail": f"{name} {where}: TradingView frame not found"})
        return out
    try:
        m = frame.evaluate(FRAME_JS)
    except Exception as exc:  # frame gone or blocked
        out.append({"kind": "embed missing", "detail": f"{name} {where}: could not read the frame ({exc})"})
        return out
    e["inside"] = m
    if m["chart"] < 100:
        out.append({"kind": "embed cut short", "detail": f"{name} {where}: chart drawing is {m['chart']}px "
                    f"tall inside a {m['viewport']}px frame (needs 100px or more)"})
    if m["rangesBottom"] is None:
        out.append({"kind": "embed cut short", "detail": f"{name} {where}: time-range buttons not found"})
    elif m["rangesBottom"] > m["viewport"]:
        out.append({"kind": "embed cut short", "detail": f"{name} {where}: time-range buttons end at "
                    f"{m['rangesBottom']}px, below the {m['viewport']}px frame"})
    if m.get("priceColor"):
        bg = backdrop(page)
        card = page.evaluate("""() => { let el = document.querySelector('.price-chart');
            for (; el; el = el.parentElement) { const c = getComputedStyle(el).backgroundColor;
              if (c && !/rgba\\(.*,\\s*0\\)$/.test(c) && c !== 'transparent') return c; }
            return getComputedStyle(document.body).backgroundColor; }""")
        e["colors"] = {"price": m["priceColor"], "behind": "rgb%s" % (bg,), "card": card}
        ratio = contrast(rgb(m["priceColor"]), bg)
        if ratio < MIN_CONTRAST:
            out.append({"kind": "hard to read", "detail": f"{name} {where}: price text {m['priceColor']} on "
                        f"rgb{bg} behind it, contrast {ratio:.1f}:1 (needs {MIN_CONTRAST}:1)"})
        if abs(luminance(bg) - luminance(rgb(card))) > 0.25:
            out.append({"kind": "embed doesn't match the page", "detail": f"{name} {where}: frame shows "
                        f"rgb{bg} behind the chart on a {card} card (a light box on a dark page, or the reverse)"})
    return out


def scroll_through(page):
    """Scroll to the bottom in steps and back, so lazy embeds load."""
    h = page.evaluate("() => document.documentElement.scrollHeight")
    step = page.viewport_size["height"] // 2
    for y in range(0, h + step, step):
        page.evaluate(f"() => window.scrollTo(0, {y})")
        time.sleep(0.25)
    page.evaluate("() => window.scrollTo(0, 0)")


PERIOD_JS = r"""
p => {
  const box = document.querySelector('.charts[data-period="' + p + '"]');
  if (!box) return {found: false};
  const r = box.getBoundingClientRect();
  const svgs = [...box.querySelectorAll('svg.bars')].map(s => ({
    h: Math.round(s.getBoundingClientRect().height), bars: s.querySelectorAll('rect.bar').length}));
  return {found: true, visible: !box.hidden && r.height > 0, svgs: svgs,
          since: box.textContent.includes('Since FY')};
}
"""


def check_periods(page, out, slug):
    """Click each Financials period and check its charts; screenshot each."""
    found = []
    buttons = page.locator(".seg [data-period]")
    for i in range(buttons.count()):
        b = buttons.nth(i)
        p = b.get_attribute("data-period")
        if b.is_disabled():
            continue
        b.click()
        time.sleep(0.3)
        m = page.evaluate(PERIOD_JS, p)
        if not m.get("found") or not m.get("visible"):
            found.append({"kind": "chart missing", "detail": f"Financials, {p}: charts don't show after the click"})
        else:
            if len(m["svgs"]) != 3:
                found.append({"kind": "chart missing", "detail": f"Financials, {p}: {len(m['svgs'])} charts, needs 3"})
            for j, s in enumerate(m["svgs"]):
                if s["h"] < 60 or s["bars"] == 0:
                    found.append({"kind": "chart cut short", "detail": f"Financials, {p}, chart {j + 1}: "
                                  f"{s['h']}px tall with {s['bars']} bars"})
            if p == "max" and not m["since"]:
                found.append({"kind": "missing text", "detail": "Financials, Max: doesn't say since when"})
        part = page.locator("section.part:has(.seg)").first
        part.screenshot(path=str(out / f"{slug}-fin-{p}.png"))
    if buttons.count():
        page.locator('.seg [data-period="y5"]').first.click()
    return found


def wait_for_embeds(page):
    """Wait until every chart has a frame and TradingView has drawn, or time out."""
    scroll_through(page)
    end = time.time() + EMBED_WAIT
    while time.time() < end:
        n_box = page.locator(".price-chart[data-symbol], .mini-chart[data-symbol]").count()
        n_frame = page.locator(".price-chart[data-symbol] iframe, .mini-chart[data-symbol] iframe").count()
        drawn = True
        for f in page.frames:
            if "tradingview" in (f.url or "") and "symbol-overview" in f.url and "mini" not in f.url:
                try:
                    drawn = drawn and f.evaluate(
                        "() => [...document.querySelectorAll('canvas')].some(c => c.getBoundingClientRect().height > 20)")
                except Exception:
                    drawn = False
        if n_frame >= n_box and drawn:
            break
        time.sleep(1)
    time.sleep(2)  # let the widget finish its layout


def access_headers():
    """Cloudflare Access service token headers, or {} when none is set."""
    cid, secret = os.environ.get("CF_ACCESS_CLIENT_ID"), os.environ.get("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:
        return {"CF-Access-Client-Id": cid, "CF-Access-Client-Secret": secret}
    return {}


def add_access(ctx, host, headers):
    """Send the service token on requests to the site's own host only."""
    if not headers:
        return

    def handle(route, request):
        if urlparse(request.url).hostname == host:
            route.continue_(headers={**request.headers, **headers})
        else:
            route.continue_()

    ctx.route("**/*", handle)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("--out", required=True)
    ap.add_argument("--page", action="append", help="path under the site root; repeat")
    args = ap.parse_args()
    base = args.base.rstrip("/") + "/"
    pages = args.page or DEFAULT_PAGES
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    host = urlparse(base).hostname
    token = access_headers()

    report, problems = [], 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for view, opts in VIEWS.items():
            for path in pages:
                schemes = ["light", "dark"] if path.startswith("stock/") else ["light"]
                for scheme in schemes:
                    ctx = browser.new_context(color_scheme=scheme, **opts)
                    add_access(ctx, host, token)
                    page = ctx.new_page()
                    url = base + path
                    slug = (re.sub(r"[^A-Za-z0-9]+", "-", path).strip("-") or "home") + f"-{view}-{scheme}"
                    entry = {"url": url, "view": view, "scheme": scheme, "shot": slug + ".png", "problems": []}
                    try:
                        resp = page.goto(url, wait_until="load", timeout=45000)
                        if resp is None or resp.status >= 400:
                            entry["problems"].append({"kind": "page failed", "detail": f"HTTP {resp.status if resp else 'none'}"})
                        if page.locator("[data-list-view]").count():
                            # My list draws itself from stocks.json after the page loads.
                            # A locator wait, not wait_for_function: the site's CSP refuses eval.
                            page.locator("[data-list-view] .loading").wait_for(state="detached", timeout=15000)
                        wait_for_embeds(page)
                        res = page.evaluate(PAGE_JS)
                        entry["problems"] += res["problems"]
                        entry["embeds"] = res["embeds"]
                        for e in res["embeds"]:
                            entry["problems"] += check_embed(page, e, view)
                        page.screenshot(path=str(out / entry["shot"]), full_page=True)
                        card = page.locator(".price-card").first
                        if card.count():
                            card.screenshot(path=str(out / (slug + "-price.png")))
                            entry["price_shot"] = slug + "-price.png"
                        if page.locator(".seg [data-period]").count():
                            entry["problems"] += check_periods(page, out, slug)
                            entry["period_shots"] = [f"{slug}-fin-{p}.png" for p in ("q8", "y5", "max")
                                                     if (out / f"{slug}-fin-{p}.png").exists()]
                        if page.locator("details.full").count():
                            page.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
                            time.sleep(0.3)
                            again = page.evaluate(PAGE_JS)
                            for pr in again["problems"]:
                                pr = dict(pr, detail="with More opened: " + pr["detail"])
                                if pr not in entry["problems"]:
                                    entry["problems"].append(pr)
                            page.screenshot(path=str(out / (slug + "-open.png")), full_page=True)
                            entry["open_shot"] = slug + "-open.png"
                    except Exception as exc:
                        entry["problems"].append({"kind": "page failed", "detail": str(exc).splitlines()[0]})
                    ctx.close()
                    report.append(entry)
                    for pr in entry["problems"]:
                        problems += 1
                        print(f"::error title=Visual check ({view}, {scheme}) /{path}::{pr['kind']}: {pr['detail']}")
                    for e in entry.get("embeds", []):
                        if e["kind"] == "price":
                            print(f"::notice title=Price chart /{path} {view} {scheme}::shown {e.get('shown')}px, "
                                  f"frame {e.get('frame')}px, inside {json.dumps(e.get('inside'))}, "
                                  f"colors {json.dumps(e.get('colors'))}; "
                                  + " > ".join(reversed(e.get("path", []))))
                    print(f"{'FAIL' if entry['problems'] else 'ok  '} {view:7} {scheme:5} /{path}")
        browser.close()

    (out / "report.json").write_text(json.dumps(report, indent=2))
    rows = []
    for r in report:
        bad = "".join(f"<li>{x['kind']}: {x['detail']}</li>" for x in r["problems"])
        shots = f'<a href="{r["shot"]}"><img src="{r["shot"]}" loading="lazy"></a>'
        for k in ["price_shot", "open_shot"]:
            if r.get(k):
                shots += f'<a href="{r[k]}"><img src="{r[k]}" loading="lazy"></a>'
        for f in r.get("period_shots", []):
            shots += f'<a href="{f}"><img src="{f}" loading="lazy"></a>'
        rows.append(f'<section><h2>{"FAIL" if r["problems"] else "OK"}: /{r["url"][len(base):]} '
                    f'({r["view"]}, {r["scheme"]})</h2><ul>{bad}</ul>{shots}</section>')
    (out / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><meta name=robots content=noindex><title>Visual check</title>"
        "<style>body{font:15px system-ui;margin:24px}img{max-width:46%;border:1px solid #ccc;margin:4px;"
        "vertical-align:top}section{margin-bottom:32px}li{color:#a33}</style>"
        f"<h1>Visual check: {problems} problem(s)</h1>" + "".join(rows))
    print(f"Visual check: {len(report)} views, {problems} problem(s). Screenshots in {out}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
