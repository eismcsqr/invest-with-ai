#!/usr/bin/env python3
"""What if in a real browser: the run, its numbers and the layout.

Runs against a built site served locally (as in PR checks). For each What if
page given, at desktop (1440 x 900) and phone (390 x 844) widths:

  1. Before a run: the empty result shows, Basic is picked, rates and sales
     growth are on at "A lot", and the run button is ready.
  2. Run: the past-days result shows; its ranges are in order (bad case below
     the 8 in 10 range, which holds the middle), for the what if and for
     ordinary days; the share of runs that fell is between 0 and 100%.
  3. The browser's Against peers and Your math equal the numbers worked out
     in Python when the page was built (each growth step), so the page's
     re-rank and math can't drift from the site's scoring.
  4. Changes: picking "Extreme" growth, switching to Advanced, turning
     rates down and turning on oil each change what runs; Each change on its
     own shows in Advanced; Copy link puts the picks in the address and a
     reload brings them back; ?try=inflation starts with inflation on.
  5. One source per run: every change and the ordinary days come from the
     stock's own days, or all from its group's (never a mix).
  6. How long after the news (approved Dec 30): the switch shows Day of the
     news, 1 month and 3 months; each window replays its own past moves (21
     or 63 trading days) next to ordinary stretches of the same length, and
     every results table names its window; 3 months always reads Not checked
     and Not proven; the window comes back from a copied link.
  8. How we work it out (approved Dec 30): the standard way is picked to
     start; Similar stocks and Learning model each replay exactly the moves
     built for them in Python, say "Worked out with" that way, and show that
     way's check; a longer window falls back to the standard way and says
     so; a copied link brings the way back; a page with no data for a way
     has it greyed out and a link asking for it runs the standard way.
  7. Layout after each run: no sideways scroll, no text cut off inside a box
     that hides overflow, nothing wider than the screen, no script error,
     and no word "undefined", "NaN" or "null" on the page.

Screenshots go to --out (flow-whatif-<T>-<view>-<step>.png).

Usage: python tests/what_if_flow.py BASE_URL --page stock/NVDA/what-if/ [--page ...] [--out DIR]
Exits 1 on any problem.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from visual_check import access_headers, add_access   # noqa: E402

VIEWS = {"desktop": {"width": 1440, "height": 900}, "phone": {"width": 390, "height": 844}}
BAD_WORDS = re.compile(r"\b(undefined|NaN|null|Infinity)\b|\b1 trading days\b|\b1 changes\b|[\u2212+]0(\.0+)?%|\d{4}-\d{2}-\d{2}")

LAYOUT_JS = r"""
() => {
  const out = [];
  const doc = document.documentElement;
  if (doc.scrollWidth > doc.clientWidth + 1) {
    // Name the widest things past the screen's edge, anywhere on the page.
    const wide = [...document.body.querySelectorAll('*')].map(el => [el, el.getBoundingClientRect()])
      .filter(([el, r]) => r.width > 0 && r.right > doc.clientWidth + 1)
      .sort((a, b) => b[1].right - a[1].right).slice(0, 4)
      .map(([el, r]) => `${el.tagName.toLowerCase()}.${String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className).split(' ')[0]} (${Math.round(r.left)} to ${Math.round(r.right)})`);
    out.push(`page scrolls sideways (${doc.scrollWidth} > ${doc.clientWidth}): ${wide.join(', ')}`);
  }
  const root = document.querySelector('[data-whatif]');
  root.querySelectorAll('*').forEach(el => {
    if (!el.offsetParent && getComputedStyle(el).position !== 'fixed') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    if (r.right > doc.clientWidth + 1 || r.left < -1) {
      const cls = (el.className && el.className.baseVal !== undefined) ? el.className.baseVal : el.className;
      out.push(`${el.tagName.toLowerCase()}.${cls} sticks out of the screen (${Math.round(r.left)} to ${Math.round(r.right)})`);
    }
    const cs = getComputedStyle(el);
    const hides = ['hidden', 'clip'].includes(cs.overflowX) || ['hidden', 'clip'].includes(cs.overflowY);
    if (hides && cs.textOverflow !== 'ellipsis' && el.textContent.trim() &&
        (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 2)) {
      out.push(`text cut off in ${el.tagName.toLowerCase()}.${el.className}: "${el.textContent.trim().slice(0, 40)}"`);
    }
    if (el.tagName === 'BUTTON' && el.offsetParent && el.scrollWidth > el.clientWidth + 1) {
      out.push(`button text cut off: "${el.textContent.trim()}"`);
    }
  });
  return out.slice(0, 20);
}
"""


def close(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=tol, abs_tol=tol)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--page", action="append", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    base = a.base.rstrip("/") + "/"
    out = Path(a.out) if a.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    bad: list[str] = []
    runs = 0

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for path in a.page:
            t = path.strip("/").split("/")[1]
            for vname, vp in VIEWS.items():
                ctx = browser.new_context(viewport=vp)
                # A private preview (Cloudflare Access) needs the service token on its own host.
                add_access(ctx, urlparse(base).hostname, access_headers())
                # Keep the price widget from slowing the check; it isn't part of What if.
                ctx.route(re.compile(r"https?://[^/]*tradingview[^/]*/.*"), lambda r: r.abort())
                page = ctx.new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                tag = f"{t} {vname}"

                def check(ok, what):
                    if not ok:
                        bad.append(f"{tag}: {what}")

                def shot(name):
                    if out:
                        page.screenshot(path=str(out / f"flow-whatif-{t}-{vname}-{name}.png"), full_page=True)

                def layout(step):
                    for b in page.evaluate(LAYOUT_JS):
                        bad.append(f"{tag} {step}: {b}")
                    text = page.locator("[data-whatif]").inner_text()
                    m = BAD_WORDS.search(text)
                    check(not m, f"{step}: the word {m.group(0) if m else ''} shows on the page")

                def run_btn():
                    sel = ".runbar.desk [data-run]" if vname == "desktop" else ".stickrun [data-run]"
                    return page.locator(sel)

                def do_run(step):
                    nonlocal runs
                    btn = run_btn()
                    check(btn.is_visible(), f"{step}: run button not visible")
                    check(btn.is_enabled(), f"{step}: run button not ready")
                    btn.click()
                    page.wait_for_function("() => window.__whatIf && window.__whatIf.picks")
                    runs += 1
                    L = page.evaluate("() => JSON.parse(JSON.stringify(window.__whatIf))")
                    # One source per run: the stock's own days only when every change has
                    # them, else the group's for every change and for ordinary days.
                    mk = L["picks"]["market"]
                    srcs = {m["info"]["src"] for m in mk}
                    check(not mk or len(srcs) == 1, f"{step}: run mixes own and group days {srcs}")
                    meth = L["picks"].get("method", "own")
                    if meth == "own":
                        check(not mk or L["picks"]["own"] == (srcs == {"own"}), f"{step}: ordinary days from another source")
                    else:
                        check(not mk or srcs == {meth}, f"{step}: {meth} run uses moves from {srcs}")
                    return L

                page.goto(base + path, wait_until="domcontentloaded")
                page.evaluate("() => localStorage.clear()")
                page.reload(wait_until="domcontentloaded")
                page.wait_for_selector("[data-whatif]")
                data = json.loads(page.evaluate("() => document.getElementById('wi-data').textContent"))
                exp = data["expected"]

                # 1. Before a run
                check(page.locator("[data-empty]").is_visible(), "empty result not showing before a run")
                # Anything marked hidden stays out of sight (a display rule can't override it).
                leaks = page.evaluate("""() => [...document.querySelectorAll('[data-whatif] [hidden]')]
                    .filter(e => getComputedStyle(e).display !== 'none').map(e => e.className || e.tagName).slice(0, 5)""")
                check(not leaks, f"hidden parts showing before a run: {leaks}")
                check(not page.locator("[data-actions]").is_visible(), "Copy link and Save show before a run")
                check(page.locator('[data-mode] [data-v="basic"]').get_attribute("aria-pressed") == "true",
                      "Basic isn't picked to start")
                basic = page.locator('[data-view="basic"]')
                rates = basic.locator('[data-lever="rates"]')
                check(rates.locator("[data-sw]").get_attribute("aria-pressed") == "true", "rates not on to start")
                check(rates.locator('[data-seg="rates-step"] [aria-pressed="true"]').get_attribute("data-v") == "lot",
                      "rates not at A lot to start")
                gsw = basic.locator('[data-lever="growth"] [data-sw]')
                has_growth = data.get("growth") is not None
                if has_growth:
                    check(gsw.get_attribute("aria-pressed") == "true", "growth not on to start")
                layout("before run")
                shot("1-before")

                # 2-3. Run with the starting picks
                L = do_run("first run")
                page.wait_for_selector('[data-res="past"]:not([hidden])')
                past = L.get("past") or {}
                check(bool(past), "no past-days result after the run")
                if past:
                    check(past["bad"] <= past["lo"] <= past["mid"] <= past["hi"], f"what if ranges out of order {past}")
                    check(past["obad"] <= past["olo"] <= past["omid"] <= past["ohi"], f"ordinary ranges out of order {past}")
                    check(0 <= past["fell"] <= 1 and 0 <= past["ofell"] <= 1, "share of runs that fell out of range")
                    check(L["days"] == 1, f"rates alone should replay 1 day, got {L['days']}")
                check(page.locator("[data-actions]").is_visible(), "Copy link and Save missing after a run")
                check(not page.locator("[data-empty]").is_visible(), "empty result still showing after a run")
                check(L["peersToday"] == exp["today"]["peers"], f"peers today {L['peersToday']} vs {exp['today']['peers']}")
                if has_growth:
                    e = exp["growth.lot"]
                    check(L["peers"] == e["peers"], f"peers at A lot {L['peers']} vs {e['peers']}")
                    if e["math"]:
                        check(L["math"] and close(L["math"]["pct"], e["math"]["pct"]),
                              f"Your math at A lot {L['math'] and L['math']['pct']} vs {e['math']['pct']}")
                        check(page.locator('[data-res="math"]').is_visible(), "Your math not showing")
                    if e["peers"]:
                        check(page.locator('[data-res="peers"] table').is_visible(), "Against peers table not showing")
                models = data.get("models") or {}
                check(page.locator('[data-method="own"]').is_checked(), "the standard way isn't picked to start")
                check(L["picks"].get("method") == "own", f"first run used {L['picks'].get('method')}")
                check("This stock's past days" in page.locator('[data-res="past"] .mused').inner_text(),
                      "the result doesn't say it was worked out with this stock's past days")
                for m_ in ("similar", "model"):
                    check(page.locator(f'[data-method="{m_}"]').is_disabled() == (m_ not in models),
                          f"{m_} is {'greyed out' if m_ not in models else 'usable'} but the page {'has' if m_ in models else 'lacks'} its data")
                layout("after run")
                shot("2-run")

                # 6. How long after the news
                def win_click(w, step):
                    nonlocal runs
                    page.locator(f'[data-win] [data-w="{w}"]').click()
                    page.wait_for_function(f"() => window.__whatIf && window.__whatIf.win === '{w}'")
                    runs += 1
                    Lw = page.evaluate("() => JSON.parse(JSON.stringify(window.__whatIf))")
                    heads = page.locator('[data-res="past"] .pair .ph2').all_inner_texts()
                    want = {"day": ["The day of the news", "Ordinary days"], "1m": ["Month after the news", "Ordinary months"],
                            "3m": ["3 months after", "Ordinary 3 months"]}[w]
                    check([h.strip() for h in heads if h.strip()] == want, f"{step}: table headers {heads}, want {want}")
                    check(page.locator(f'[data-win] [data-w="{w}"]').get_attribute("aria-pressed") == "true",
                          f"{step}: switch doesn't show {w} picked")
                    meth = Lw["picks"].get("method", "own")
                    for m in Lw["picks"]["market"]:
                        if meth != "own":
                            want_m = data["models"][meth]["changes"][m["key"]][m["dir"]]["steps"][m["step"]]["m"]
                            check(m["info"]["m"] == want_m, f"{step}: {m['key']} replays moves from another way")
                            continue
                        ch = data["changes"][m["key"]][m["dir"]]
                        tab = ch if w == "day" else ch["w"][w]
                        st_ = tab["steps"][m["step"]]
                        want_m = st_["g"]["m"] if (m["info"]["src"] == "group" and st_.get("g")) else st_["m"]
                        check(m["info"]["m"] == want_m, f"{step}: {m['key']} replays moves from another window or source")
                    pw = Lw.get("past") or {}
                    if pw:
                        check(pw["bad"] <= pw["lo"] <= pw["mid"] <= pw["hi"], f"{step}: ranges out of order {pw}")
                        check(pw["obad"] <= pw["olo"] <= pw["omid"] <= pw["ohi"], f"{step}: ordinary ranges out of order")
                    return Lw

                check(page.locator("[data-win] button").count() == 3, "window switch should have 3 choices")
                ld = win_click("day", "day of the news")
                l1 = win_click("1m", "1 month")
                check(l1["days"] == 21, f"1 month should cover 21 trading days, got {l1['days']}")
                txt = page.locator('[data-res="past"]').inner_text()
                check("21 trading days" in txt and "Ordinary months: any 21 trading days in a row since 1994" in txt,
                      "1 month result doesn't say its window")
                allr = all(m["check"]["range"] for m in l1["picks"]["market"])
                tag1 = page.locator('[data-res="past"] .sure .tag2').first.inner_text().strip()
                check(tag1 == ("Checked" if allr else "Not checked"), f"1 month range tag {tag1} vs checks {allr}")
                if ld.get("past") and l1.get("past"):
                    check(l1["past"]["ohi"] - l1["past"]["olo"] > ld["past"]["ohi"] - ld["past"]["olo"],
                          "ordinary months aren't wider than ordinary days")
                layout("1 month")
                shot("2b-month")
                l3 = win_click("3m", "3 months")
                check(l3["days"] == 63, f"3 months should cover 63 trading days, got {l3['days']}")
                tags = [x.strip() for x in page.locator('[data-res="past"] .sure .tag2').all_inner_texts()]
                check(tags[:2] == ["Not checked", "Not proven"], f"3 months should read Not checked and Not proven, got {tags}")
                check("no clear direction" in page.locator('[data-res="past"] .res-h').inner_text(), "3 months headline shows a lean")
                layout("3 months")
                shot("2c-3months")
                if has_growth and exp["growth.lot"]["math"]:
                    check(page.locator('[data-res="math"] .res-k').inner_text().strip().lower() == "your math \u00b7 next year",
                          "Your math doesn't say next year")
                win_click("day", "back to the day of the news")

                # 4. Extreme growth
                if has_growth and basic.locator('[data-seg="growth-step"] [data-v="extreme"]').is_enabled():
                    basic.locator('[data-seg="growth-step"] [data-v="extreme"]').click()
                    L = do_run("extreme growth")
                    e = exp["growth.extreme"]
                    check(L["peers"] == e["peers"], f"peers at Extreme {L['peers']} vs {e['peers']}")
                    if e["math"]:
                        check(L["math"] and close(L["math"]["pct"], e["math"]["pct"]), "Your math at Extreme differs")

                # Advanced: rates down, oil on
                page.locator('[data-mode] [data-v="adv"]').click()
                adv = page.locator('[data-view="adv"]')
                check(adv.is_visible() and not basic.is_visible(), "Advanced didn't replace Basic")
                adv.locator('[data-seg="rates-dir"] [data-v="down"]').click()
                adv.locator('[data-lever="oil"] [data-sw]').click()
                L = do_run("advanced")
                keys = sorted((m["key"], m["dir"]) for m in L["picks"]["market"])
                check(keys == [("oil", "jump"), ("rates", "down")], f"Advanced ran {keys}")
                check(L["days"] == 3, f"rates and oil should replay 3 days, got {L['days']}")
                check(page.locator('[data-res="each"]').is_visible(), "Each change on its own not showing in Advanced")
                check(page.locator('[data-res="each"] tbody tr').count() >= 2, "Each change lists fewer than 2 rows")
                layout("advanced run")
                shot("3-advanced")
                win_click("1m", "advanced, 1 month")
                check("month after the news" in page.locator('[data-res="each"] .res-k').inner_text().lower(),
                      "Each change on its own doesn't name the 1-month window")
                layout("advanced 1 month")

                # Copy link and reload
                page.locator("[data-copy]").click()
                url = page.url
                check("rates=" in url and "oil=" in url and "v=adv" in url and "w=1m" in url, f"link lacks the picks: {url}")
                page.evaluate("() => localStorage.clear()")
                page.goto("about:blank")
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_selector("[data-whatif]")
                check(page.locator('[data-mode] [data-v="adv"]').get_attribute("aria-pressed") == "true",
                      "link didn't bring back Advanced")
                check(page.locator('[data-view="adv"] [data-lever="oil"] [data-sw]').get_attribute("aria-pressed") == "true",
                      "link didn't bring back oil")
                check(page.locator('[data-view="adv"] [data-seg="rates-dir"] [aria-pressed="true"]').get_attribute("data-v") == "down",
                      "link didn't bring back rates down")
                L = do_run("from link")
                check(L.get("win") == "1m" and L.get("days") == 21, f"link didn't bring back the 1-month window: {L.get('win')}")

                # Quick start from the stock page's Coming up card
                page.evaluate("() => localStorage.clear()")
                page.goto(base + path + "?try=inflation", wait_until="domcontentloaded")
                page.wait_for_selector("[data-whatif]")
                infl = page.locator('[data-view="basic"] [data-lever="inflation"] [data-sw]')
                check(infl.get_attribute("aria-pressed") == "true", "?try=inflation didn't turn inflation on")
                L = do_run("quick start")
                check(any(m["key"] == "inflation" for m in L["picks"]["market"]), "quick start run has no inflation")
                layout("quick start")
                shot("4-quick-start")

                # 8. How we work it out
                page.evaluate("() => localStorage.clear()")
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_selector("[data-whatif]")
                names = {"similar": "Similar stocks", "model": "Learning model"}
                for m_ in ("similar", "model"):
                    if m_ not in models:
                        continue
                    if m_ == "similar":
                        do_run("before picking a way")
                    page.locator(f'label.mopt:has([data-method="{m_}"])').click()
                    page.wait_for_function(f"() => window.__whatIf && window.__whatIf.picks.method === '{m_}'")
                    runs += 1
                    Lm = page.evaluate("() => JSON.parse(JSON.stringify(window.__whatIf))")
                    for c in Lm["picks"]["market"]:
                        want = models[m_]["changes"][c["key"]][c["dir"]]
                        check(c["info"]["m"] == want["steps"][c["step"]]["m"], f"{m_}: {c['key']} doesn't replay the {m_} moves")
                        check(c["check"] == want["check"], f"{m_}: {c['key']} shows another check")
                    check(names[m_] in page.locator('[data-res="past"] .mused').inner_text(),
                          f"{m_}: the result doesn't say it was worked out with {names[m_]}")
                    pm = Lm.get("past") or {}
                    if pm:
                        check(pm["bad"] <= pm["lo"] <= pm["mid"] <= pm["hi"], f"{m_}: ranges out of order {pm}")
                    allr = all(c["check"]["range"] for c in Lm["picks"]["market"])
                    tg = page.locator('[data-res="past"] .sure .tag2').first.inner_text().strip()
                    check(tg == ("Checked" if allr else "Not checked"), f"{m_}: range tag {tg} vs its checks {allr}")
                    layout(f"{m_} run")
                    shot(f"5-{m_}")
                if models:
                    last = "model" if "model" in models else "similar"
                    lw = win_click("1m", f"{last}, 1 month")
                    check(lw["picks"]["method"] == "own" and lw["picks"]["methodAsked"] == last,
                          f"1 month should fall back to the standard way, got {lw['picks']['method']}")
                    check("tested for the day of the news only" in page.locator('[data-res="past"]').inner_text(),
                          "1 month doesn't say the way is tested for the day of the news only")
                    layout("way, 1 month")
                    win_click("day", "way, back to the day")
                    page.locator("[data-copy]").click()
                    url = page.url
                    check(f"m={last}" in url, f"link lacks the way: {url}")
                    page.goto("about:blank")
                    page.goto(url, wait_until="domcontentloaded")
                    page.wait_for_selector("[data-whatif]")
                    check(page.locator(f'[data-method="{last}"]').is_checked(), "link didn't bring back the way")
                    Lr = do_run("way from link")
                    check(Lr["picks"]["method"] == last, f"run from link used {Lr['picks']['method']}")
                else:
                    page.goto(base + path + "#v=basic&rates=up.lot&m=model", wait_until="domcontentloaded")
                    page.wait_for_selector("[data-whatif]")
                    Lr = do_run("way asked for, no data")
                    check(Lr["picks"]["method"] == "own", "a way with no data ran instead of the standard way")
                    check(page.locator('[data-method="own"]').is_checked(), "the standard way isn't picked when the asked way has no data")

                for e in errs:
                    bad.append(f"{tag}: script error: {e}")
                ctx.close()
        browser.close()

    print(f"What if in the browser: {len(a.page)} pages x {len(VIEWS)} widths, {runs} runs")
    for b in bad:
        print(f"::error::{b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
