"""Evals for the ready-made What if results (design approved Dec 30, 2026:
"Go with both"): the card on each stock page, What if across your list on
My list (assets/stocks.json) and Start from a what if on home.

Offline: needs the What if JSON and a built site.

1. Same numbers as the What if page: the seeded random numbers equal
   what-if.js's (first values worked out in a browser), percent text rounds
   the way toFixed does, and a run here equals a hand-worked tiny example.
2. Card: picks only a change whose ranges passed the check, and of those the
   one that swung most differently from usual; its numbers and words are the
   result's; "leaned up/down" only where the lean check passed; a stock with
   no checked change gets the no-result card with no numbers; every other
   chip is a checked change; every link opens What if with that change set.
3. My list data: each stock's "wi" entry equals its results, and the
   checked flag equals the range check.
4. Home: in each change's panel, every stock shows at most once, only
   checked stocks show, wider swings are ordered most first and calmer ones
   calmest first, lean words only where the lean passed, and the counts of
   stocks swinging about like usual and not checked are right.
5. Wording: past tense, no forecast words, no direction words for a stock
   whose lean didn't pass.

    python tests/prominence_check.py --data DIR_OR_JSON --built DIST [--min-pages N]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import what_if_ready as wir          # noqa: E402
import what_if_ready_view as wrv     # noqa: E402
import what_if_view as wiv           # noqa: E402

W = json.loads((ROOT / "site" / "copy.json").read_text(encoding="utf-8"))["what_if_ready"]
# rng(20261230) in what-if.js: its first three numbers, from a browser.
JS_FIRST = [0.5381441935896873, 0.2580242201220244]
FORECAST = re.compile(r"\b(will|expect(?:ed)? to|forecasts?|predicts?|target)\b", re.I)


def pick(p: Path, pattern: str) -> Path:
    return p if p.is_file() else sorted(p.glob(pattern))[-1]


def check_core(bad: list) -> None:
    r = wir.mulberry32(wir.SEED)
    got = [r(), r()]
    if got != JS_FIRST:
        bad.append(f"random numbers differ from what-if.js: {got} vs {JS_FIRST}")
    for x, want in [(0.0125, "+1.3%"), (-0.0125, "\u22121.3%"), (0.0004, "0.0%"), (-0.0004, "0.0%"),
                    (-0.0005, "\u22120.1%"), (0.019, "+1.9%")]:
        if wrv.pct(x) != want:
            bad.append(f"percent text: {x} gives {wrv.pct(x)}, want {want}")
    # A tiny hand-worked run: one move of +2% every time, ordinary days 0%.
    you, ord_ = wir.run_one([0.02], [0.0], 1)
    if abs(you["mid"] - 0.02) > 1e-12 or ord_["mid"] != 0 or you["fell"] != 0:
        bad.append(f"run_one hand example wrong: {you} {ord_}")
    you, ord_ = wir.run_one([0.0], [0.01, -0.01], 2)
    if not (abs(ord_["hi"] - 0.0201) < 1e-12 or abs(ord_["hi"]) < 1e-12):
        bad.append(f"two ordinary days don't multiply up: {ord_}")


def card_texts(s: str) -> dict:
    m = re.search(r'<section class="wic"[^>]*data-wic="([a-z]+)".*?</section>', s, re.S)
    if not m:
        return {}
    sec = m.group(0)
    g = lambda pat: (re.search(pat, sec, re.S) or [None, None])[1]
    return {"key": m.group(1), "html": sec, "head": html.unescape(g(r'<h2 class="wic-t"[^>]*>(.*?)</h2>') or ""),
            "you": html.unescape(g(r"<span data-wic-you>(.*?)</span>") or ""),
            "ord": html.unescape(g(r"<span data-wic-ord>(.*?)</span>") or ""),
            "chips": re.findall(r'data-wic-chip="([a-z]+)"', sec),
            "links": re.findall(r'href="(what-if/[^"]*)"', sec)}


def vals(st: dict) -> str:
    return W["Bar values"].format(mid=wrv.pct(st["mid"]), lo=wrv.pct(st["lo"]), hi=wrv.pct(st["hi"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "raw" / "what_if")
    ap.add_argument("--built", type=Path, required=True)
    ap.add_argument("--min-pages", type=int, default=0)
    a = ap.parse_args()
    d = json.loads(pick(a.data, "what_if_*.json").read_text(encoding="utf-8"))
    sj = json.loads((a.built / "assets" / "stocks.json").read_text(encoding="utf-8"))
    bad: list[str] = []
    check_core(bad)
    ready, cards, fallbacks = {}, 0, 0
    for t, comp in d["companies"].items():
        page = a.built / "stock" / t / "index.html"
        if not page.exists():
            continue
        name = sj["stocks"][t]["n"]
        data = wiv.page_data(t, name, comp, d["groups"], d["sizes"], None, d.get("split", "2010"))
        res = wir.ready(data)
        ready[t] = (name, res)
        s = page.read_text(encoding="utf-8")
        c = card_texts(s)
        if not c:
            bad.append(f"{t}: no What if card")
            continue
        top = wir.pick(res)
        tag = f"{t} card"
        for ln in c["links"]:
            if ln != "what-if/" and not re.fullmatch(r"what-if/#v=basic&amp;(rates|inflation|tariffs|oil|war|growth)=lot", ln):
                bad.append(f"{tag}: link {ln} doesn't open What if with a change set")
        if FORECAST.search(re.sub(r"<[^>]+>", " ", c["html"]).replace("not a forecast", "")):
            bad.append(f"{tag}: forecast wording")
        if top is None:
            fallbacks += 1
            if c["key"] != "none":
                bad.append(f"{tag}: shows {c['key']} though no change passed the check")
            if "middle" in c["html"] or "%" in c["html"]:
                bad.append(f"{tag}: the no-result card shows numbers")
            if any(r["range"] for r in res.values()):
                bad.append(f"{tag}: no-result card though a change passed")
            continue
        cards += 1
        if not top["range"]:
            bad.append(f"{tag}: picked a change that didn't pass the check")
        best = max(wir.strength(r) for r in res.values() if r["range"])
        if c["key"] != top["key"] or abs(wir.strength(top) - best) > 1e-12:
            bad.append(f"{tag}: shows {c['key']}, want the checked change that swung most differently ({top['key']})")
        if c["you"] != vals(top["you"]) or c["ord"] != vals(top["ord"]):
            bad.append(f"{tag}: numbers {c['you']} / {c['ord']} vs {vals(top['you'])} / {vals(top['ord'])}")
        if c["head"] != wrv.headline(top, name, W):
            bad.append(f"{tag}: headline {c['head']!r}")
        if "leaned" in c["head"] and not top["lean_ok"]:
            bad.append(f"{tag}: says which way though the lean didn't pass")
        if ("Not proven" in c["html"]) == top["lean_ok"]:
            bad.append(f"{tag}: lean tag doesn't match the lean check")
        want_chips = {k for k, r in res.items() if r["range"] and k != top["key"]}
        if set(c["chips"]) != want_chips or len(c["chips"]) != len(set(c["chips"])):
            bad.append(f"{tag}: chips {c['chips']} vs checked changes {sorted(want_chips)}")
        # 3. My list data
        wi = sj["stocks"][t].get("wi") or {}
        for k, r in res.items():
            if wi.get(k) != wir.compact(r):
                bad.append(f"{t}: stocks.json wi.{k} {wi.get(k)} vs {wir.compact(r)}")
            elif (wi[k][7][2] == "1") != r["range"]:
                bad.append(f"{t}: stocks.json checked flag wrong for {k}")
        if set(wi) - set(res):
            bad.append(f"{t}: stocks.json has extra changes {set(wi) - set(res)}")
    if cards + fallbacks < a.min_pages:
        bad.append(f"only {cards + fallbacks} stock pages with a What if card (want {a.min_pages})")
    if sj.get("wiw", {}).get("keys") != wir.CHANGES:
        bad.append("stocks.json has no What if words for My list")

    # 4. Home
    home = (a.built / "index.html").read_text(encoding="utf-8")
    panels = dict(re.findall(r'<div class="whm-p" id="whm-([a-z]+)"[^>]*>(.*?)<p class="whm-note">', home, re.S))
    notes = dict(re.findall(r'<div class="whm-p" id="whm-([a-z]+)".*?<p class="whm-note">(.*?)</p>', home, re.S))
    keys = [k for k in wir.CHANGES if any(k in r for _, r in ready.values())]
    if keys and 'class="whm"' not in home:
        bad.append("home: no Start from a what if")
    if set(panels) != set(keys):
        bad.append(f"home: panels {sorted(panels)} vs changes {keys}")
    first = re.search(r'data-whm="([a-z]+)" aria-pressed="true"', home)
    if keys and (not first or first.group(1) != keys[0]):
        bad.append("home: the first change isn't the one picked to start")
    for k, ph in panels.items():
        seen = re.findall(r'class="whm-it" data-t="([A-Z.\-]+)"', ph)
        if len(seen) != len(set(seen)):
            bad.append(f"home {k}: a stock shows twice")
        for col in ("wider", "calmer"):
            m = re.search(rf'data-col="{col}">(.*?)</div>(?=<div class="whm-col"|</div>)', ph, re.S)
            ts = re.findall(r'class="whm-it" data-t="([A-Z.\-]+)"', m.group(1) if m else "")
            rs = [ready[t][1][k] for t in ts]
            if any(not r["range"] or r["swing"] != col for r in rs):
                bad.append(f"home {k} {col}: shows a stock not checked or not {col}")
            ratios = [r["ratio"] for r in rs]
            if ratios != sorted(ratios, reverse=(col == "wider")):
                bad.append(f"home {k} {col}: not ordered by swing")
            if len(ts) > wrv.HOME_MAX:
                bad.append(f"home {k} {col}: more than {wrv.HOME_MAX}")
            for t in ts:
                item = re.search(rf'data-t="{re.escape(t)}">(.*?)</div></div></div>', ph, re.S).group(1)
                r = ready[t][1][k]
                if ("Leaned" in item) != (r["lean"] != "none"):
                    bad.append(f"home {k} {t}: lean words don't match the lean check")
                if f"#v=basic&amp;{k}=lot" not in item:
                    bad.append(f"home {k} {t}: link doesn't open What if with {k} set")
        have = [r[k] for _, r in ready.values() if k in r]
        about = sum(1 for r in have if r["range"] and r["swing"] == "about")
        nc = sum(1 for r in have if not r["range"])
        note = html.unescape(notes.get(k, ""))
        if about and W["Home about"].format(n=about) not in note:
            bad.append(f"home {k}: about-like-usual count wrong ({note!r}, want {about})")
        if nc and str(nc) not in note.split(" swung")[-1] and not (nc == 1 and W["Home not checked 1"] in note):
            bad.append(f"home {k}: not-checked count wrong ({note!r}, want {nc})")
    print(f"Ready-made What if: {cards} cards with a result, {fallbacks} with none, "
          f"home panels {len(panels)}, stocks with list data {sum(1 for x in sj['stocks'].values() if x.get('wi'))}")
    for b in bad[:60]:
        print(f"::error::{b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
