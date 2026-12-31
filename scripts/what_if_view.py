"""What if page (design approved Dec 30, 2026): the HTML around the run,
the data the page's script replays, and the peer re-rank and math that the
script works out in the browser, mirrored here for the checks.

The script (site/assets/what-if.js) does the run itself: 10,000 replays of
one past day per change that is on, added up, next to ordinary days.
"""
from __future__ import annotations

import json
import math
import statistics as st
from bisect import bisect_left, bisect_right
from html import escape as _esc
from itertools import count

from site_copy import C

W = C["what_if"]
STEPS = ["little", "lot", "extreme"]
STEP_WORD = {"little": W["Step little"], "lot": W["Step lot"], "extreme": W["Step extreme"]}
BANDS = [(80, 1.0), (60, 0.5), (40, 0.0), (20, -0.5), (-1, -1.0)]
PEER_BANDS = [(2.25, "Well above peers"), (0.75, "Above peers"), (-0.75, "In line with peers"),
              (-2.25, "Below peers"), (-99, "Well below peers")]
FACTOR_WORDS = {1.0: "Well above peers", 0.5: "Above peers", 0.0: "In line with peers",
                -0.5: "Below peers", -1.0: "Well below peers"}
# The market changes on the page: key, the direction Basic uses, what a step's
# past days were (for the line under it).
MARKET = [("rates", "up"), ("inflation", "hot"), ("tariffs", "new"), ("oil", "jump"), ("war", "shock")]
WHAT = {
    ("rates", "up"): "when the 2-year yield jumped {size} on a Fed day",
    ("rates", "down"): "when the 2-year yield fell {size} on a Fed day",
    ("inflation", "hot"): "when core inflation for the month came in {size} above its trend",
    ("inflation", "cool"): "when core inflation for the month came in {size} below its trend",
    ("tariffs", "new"): "with {size}",
    ("tariffs", "deal"): "with a trade agreement",
    ("oil", "jump"): "when oil jumped {size}",
    ("oil", "drop"): "when oil fell {size}",
    ("war", "shock"): "with {size}",
}
DIR_WORD = {"rates": [("up", W["Rates up"]), ("down", W["Rates down"])],
            "inflation": [("hot", W["Inflation hot"]), ("cool", W["Inflation cool"])],
            "tariffs": [("new", W["Tariffs new"]), ("deal", W["Tariffs deal"])],
            "oil": [("jump", W["Oil jump"]), ("drop", W["Oil drop"])]}


def E(s) -> str:
    return _esc(str(s), quote=True)


# ------------------------------------------------------------- peers --

def percentile(value: float, peers: list[float]) -> float:
    lo, hi = bisect_left(peers, value), bisect_right(peers, value)
    return 100.0 * (lo + 0.5 * (hi - lo)) / max(1, len(peers))


def band(p: float) -> float:
    for cut, r in BANDS:
        if p >= cut:
            return r
    return -1.0


def peer_label(score: float) -> str:
    for cut, name in PEER_BANDS:
        if score >= cut:
            return name
    return PEER_BANDS[-1][1]


def rerank(pin: dict, g_new: float | None) -> dict | None:
    """Growth factor reading and company score with revenue growth set to
    g_new (None: as today). Mirrors company_measures.run (mean of the growth
    measures' percentiles, banded; score 3 x weighted mean of readings);
    change in revenue growth moves by the same amount. Same as
    what-if.js rerank()."""
    if not pin or pin.get("score") is None or "growth" not in pin.get("counts", []):
        return None
    gm = dict((k, v["pct"]) for k, v in pin["growth"].items())
    rg = pin["growth"].get("rev_growth")
    if g_new is not None and rg is not None:
        gm["rev_growth"] = percentile(g_new, pin["rev_growth_peers"])
        ra = pin["growth"].get("rev_accel")
        if ra is not None:
            gm["rev_accel"] = percentile(ra["value"] + (g_new - rg["value"]), pin["rev_accel_peers"])
    if not gm:
        return None
    reading = band(st.mean(gm.values()))
    reads = dict(pin["factors"])
    reads["growth"] = reading
    sw = sum(pin["weights"][f] for f in pin["counts"])
    score = 3 * sum(pin["weights"][f] * reads[f] for f in pin["counts"]) / sw
    return {"growth": FACTOR_WORDS[reading], "label": peer_label(score), "score": round(score, 4)}


def your_math(val: dict | None, g_now: float | None, g_pick: float | None,
              pe_pick: float | None, margin_scale: float = 1.0) -> dict | None:
    """Earnings next year at the picked growth, times the picked price to
    earnings, against today's market value. Same as what-if.js yourMath()."""
    if not val or not val.get("pe_now") or g_now is None:
        return None
    g = g_now if g_pick is None else g_pick
    pe = val["pe_now"] if pe_pick is None else pe_pick
    earn = val["revenue_ttm"] * (1 + g) * val["net_margin"] * margin_scale
    value = earn * pe
    return {"earnings": earn, "revenue": val["revenue_ttm"] * (1 + g), "pe": pe,
            "value": value, "pct": value / val["market_value"] - 1}


# -------------------------------------------------------------- data --

def step_out(use: dict, src: str) -> dict:
    return {"m": use["moves"], "src": src, "pooled": use["pooled"], "own": use["own_days"],
            "n": use["n"], "mid": use["mid"], "lo": use["lo"], "hi": use["hi"]}


def check_out(chk: dict) -> dict:
    return {"range": bool(chk.get("range_ok")), "lean": bool(chk.get("lean_ok")),
            "inside": chk.get("inside"), "test": chk.get("test")}


def own_total(changes: dict) -> dict | None:
    """The standard way's total over every change and direction (day of the
    news), for the picker: later days inside its ranges, weighted by days."""
    num = den = n = ok = 0
    for dirs in changes.values():
        for v in dirs.values():
            chk = v["check"]
            if chk.get("inside") is None or not chk.get("test"):
                continue
            num += chk["inside"] * chk["test"]
            den += chk["test"]
            n += 1
            ok += chk["range"]
    return {"inside": round(num / den, 3), "test": den, "changes": n, "passed": ok} if den else None


def window_out(gd: dict, od: dict) -> dict:
    """One window of one change and direction: each step's moves (the
    stock's own where it has them, else its group's), with the group's kept
    beside the stock's own, and both checks."""
    steps = {}
    for s, gs in gd["steps"].items():
        if not gs:
            continue
        os_ = (od.get("steps") or {}).get(s)
        use, src = (os_, "own") if os_ else (gs, "group")
        steps[s] = step_out(use, src)
        if src == "own":
            # The group's days too: a run that mixes in any change
            # without the stock's own days uses the group for all,
            # so every change and the ordinary days share one source.
            steps[s]["g"] = step_out(gs, "group")
    own_chk = od.get("check") if any(v["src"] == "own" for v in steps.values()) else None
    return {"steps": steps, "check": check_out(own_chk or gd["check"]),
            "gcheck": check_out(gd["check"])}


def models_out(mc: dict | None) -> dict:
    """The two tested ways (Similar stocks, Learning model; approved Dec 30)
    for the page: per change, direction and step, 200 moves to draw from,
    where they came from and each way's checks; and each way's total over
    every change (scripts/what_if_models.py)."""
    out = {}
    for m in ("similar", "model"):
        if not mc or not mc.get(m):
            continue
        changes = {}
        for c, dirs in mc[m].items():
            for d, v in dirs.items():
                steps = {s: {"m": st["m"], "src": m, "pooled": st["pooled"], "own": st["n"], "n": st["n"],
                             "mid": st["mid"], "lo": st["lo"], "hi": st["hi"]} for s, st in v["steps"].items()}
                changes.setdefault(c, {})[d] = {"steps": steps, "check": check_out(v.get("check") or {})}
        out[m] = {"changes": changes, "total": mc.get(m + "_total")}
    return out


def page_data(t: str, name: str, comp: dict, groups: dict, sizes: dict, pin: dict | None,
              split: str, models: dict | None = None, models_since: int | None = None) -> dict:
    """What the page's script needs: per change, direction and step, the past
    moves (the stock's own, else its group's), where they came from and the
    checks; ordinary days; the company numbers; expected results for the
    browser check."""
    g = groups[comp["group"]]
    changes = {}
    for c, gch in g["changes"].items():
        changes[c] = {}
        for d, gd in gch.items():
            od = (comp.get("changes") or {}).get(c, {}).get(d, {})
            changes[c][d] = window_out(gd, od)
            # Longer windows (1 month, 3 months): the same past days followed
            # further, each with its own steps, source and checks.
            changes[c][d]["w"] = {w: window_out(gw, (od.get("w") or {}).get(w, {}))
                                  for w, gw in (gd.get("w") or {}).items()}
    ordinary = comp.get("ordinary") or g["ordinary"]
    gow = g.get("ordinary_w") or {}
    ordw = {w: (comp.get("ordinary_w") or {}).get(w) or v for w, v in gow.items()}
    gr, val = comp.get("growth"), comp.get("valuation")
    data = {"t": t, "name": name, "group_name": g["name"], "own": bool(comp.get("own_prices")),
            "changes": changes, "ordinary": ordinary, "gordinary": g["ordinary"],
            "ordw": ordw, "gordw": gow, "growth": gr, "val": val,
            "peers": pin, "split": split[:4], "models": models_out(models), "models_since": models_since,
            "own_total": own_total(changes)}
    # Expected results for set picks, worked out here, checked in the browser.
    exp = {}
    if gr:
        for s in STEPS:
            exp[f"growth.{s}"] = {"peers": rerank(pin, gr["steps"][s]) if pin else None,
                                  "math": your_math(val, gr["now"], gr["steps"][s], None)}
    exp["today"] = {"peers": rerank(pin, None) if pin else None}
    data["expected"] = exp
    return data


# -------------------------------------------------------------- html --

_IDS = count(1)


def seg(name: str, opts: list[tuple[str, str]], on: str, label: str) -> str:
    cols = len(opts)
    lid = f"l{next(_IDS)}"
    b = "".join(f'<button type="button" data-v="{E(v)}" aria-pressed="{"true" if v == on else "false"}">{E(w)}</button>'
                for v, w in opts)
    return (f'<div class="ctl"><span class="ctl-l" id="{lid}">{E(label)}</span>'
            f'<div class="wseg c{cols}" role="group" aria-labelledby="{lid}" data-seg="{E(name)}">{b}</div></div>')


def switch(key: str, label: str, on: bool) -> str:
    return (f'<button class="sw" type="button" data-sw="{E(key)}" aria-pressed="{"true" if on else "false"}" '
            f'aria-label="Include: {E(label)}"><i aria-hidden="true"></i><span>{E(W["On"] if on else W["Off"])}</span></button>')


def step_line(c: str, d: str, s: str, info: dict, sizes: dict) -> str:
    size = sizes.get(c, {}).get(s, "")
    what = WHAT[(c, d)].format(size=size)
    if info["pooled"]:
        return W["Past like pooled"].format(step=STEP_WORD[s], own=info["own"], n=info["n"], what=what)
    return W["Past like"].format(step=STEP_WORD[s], n=info["n"], what=what)


def market_lever(c: str, data: dict, sizes: dict, adv: bool, on: bool, step: str) -> str:
    dirs = DIR_WORD.get(c)
    d0 = dict(MARKET)[c]
    title = W[{"rates": "Rates adv", "inflation": "Inflation adv", "tariffs": "Tariffs adv",
               "oil": "Oil adv", "war": "War"}[c]] if adv else W[c.capitalize() if c != "war" else "War"]
    desc = W[{"rates": "Rates desc", "inflation": "Inflation desc", "tariffs": "Tariffs desc",
              "oil": "Oil desc", "war": "War desc"}[c]]
    steps = data["changes"][c][d0]["steps"]
    opts = [(s, STEP_WORD[s]) for s in STEPS if s in steps]
    if step not in steps:
        step = opts[-1][0]
    lines = "".join(
        f'<p class="lv-what" data-line="{E(c)}.{E(d)}.{E(s)}"{"" if (d == d0 and s == step) else " hidden"}>'
        f'{E(step_line(c, d, s, info, sizes))}</p>'
        for d in data["changes"][c] for s, info in data["changes"][c][d]["steps"].items())
    body = ""
    if adv and dirs:
        body += seg(f"{c}-dir", dirs, d0, W["Which way"])
    body += seg(f"{c}-step", opts, step, W["How hard"]) + lines
    return (f'<div class="lv{"" if on else " off"}" data-lever="{E(c)}"><div class="lv-top">'
            f'<span class="lv-name">{E(title)}</span>{switch(c, title, on)}</div>'
            f'<p class="lv-now">{E(desc)}</p><div class="lv-body"{"" if on else " hidden"}>{body}</div></div>')


def pct_txt(x: float, nd: int = 0) -> str:
    """Signed percent; a value that rounds to zero shows as 0%, never −0% or +0%."""
    v = round(x * 100, nd)
    if v == 0:
        return f"{0:.{nd}f}%"
    return f"{v:+.{nd}f}%".replace("-", "−")


def growth_lever(data: dict, adv: bool, on: bool, step: str) -> str:
    gr, name = data["growth"], data["name"]
    title = W["Growth adv"] if adv else W["Growth"].format(name=name)
    if not gr:
        return (f'<div class="lv na" data-lever="growth"><div class="lv-top"><span class="lv-name">{E(title)}</span></div>'
                f'<p class="lv-now">{E(W["Growth unavailable"])}</p></div>')
    now = W["Growth now"].format(now=pct_txt(gr["now"])) if adv else W["Growth desc"]
    opts = [(s, STEP_WORD[s]) for s in STEPS] + ([("custom", W["Step custom"])] if adv else [])
    lines = "".join(
        f'<p class="lv-what" data-line="growth.{s}"{"" if s == step else " hidden"}>'
        + E(W[f"Growth step {s}"].format(step=STEP_WORD[s], g=pct_txt(gr["steps"][s]), name=name,
                                        since=gr["since"], year=gr["slowest_year"])) + "</p>"
        for s in STEPS)
    custom = (f'<div class="lv-custom" data-custom="growth" hidden><label for="c-growth">{E(W["Custom label"])}</label>'
              f'<input id="c-growth" type="number" step="1" inputmode="decimal" value="{round(gr["now"] * 100)}"> %</div>') if adv else ""
    body = seg("growth-step", opts, step, W["How hard"]) + lines + custom
    return (f'<div class="lv{"" if on else " off"}" data-lever="growth"><div class="lv-top">'
            f'<span class="lv-name">{E(title)}</span>{switch("growth", title, on)}</div>'
            f'<p class="lv-now">{E(now)}</p><div class="lv-body"{"" if on else " hidden"}>{body}</div></div>')


def pe_lever(data: dict, adv: bool, on: bool, step: str) -> str:
    val, name = data["val"], data["name"]
    title = W["PE adv"] if adv else W["PE"].format(name=name)
    why = None
    if not val:
        why = W["PE unavailable"]
    elif not val.get("pe_now"):
        why = W["PE no profit"]
    elif not val.get("pe_steps"):
        why = W["PE short history"]
    if why:
        return (f'<div class="lv na" data-lever="pe"><div class="lv-top"><span class="lv-name">{E(title)}</span></div>'
                f'<p class="lv-now">{E(why)}</p></div>')
    now = W["PE now"].format(now=f'{val["pe_now"]:.0f}') if adv else W["PE desc"]
    opts = [(s, STEP_WORD[s]) for s in STEPS] + ([("custom", W["Step custom"])] if adv else [])
    lines = "".join(f'<p class="lv-what" data-line="pe.{s}"{"" if s == step else " hidden"}>'
                    + E(W[f"PE step {s}"].format(step=STEP_WORD[s], pe=f'{val["pe_steps"][s]:.0f}')) + "</p>"
                    for s in STEPS)
    custom = (f'<div class="lv-custom" data-custom="pe" hidden><label for="c-pe">{E(W["Custom label"])}</label>'
              f'<input id="c-pe" type="number" step="1" min="1" inputmode="decimal" value="{round(val["pe_now"])}"> times</div>') if adv else ""
    body = seg("pe-step", opts, step, W["How hard"]) + lines + custom
    return (f'<div class="lv{"" if on else " off"}" data-lever="pe"><div class="lv-top">'
            f'<span class="lv-name">{E(title)}</span>{switch("pe", title, on)}</div>'
            f'<p class="lv-now">{E(now)}</p><div class="lv-body"{"" if on else " hidden"}>{body}</div></div>')


def na_lever(title: str, note: str) -> str:
    return (f'<div class="lv na"><div class="lv-top"><span class="lv-name">{E(title)}</span></div>'
            f'<p class="lv-now">{E(note)}</p></div>')


def group_h(title: str, src: str) -> str:
    return f'<div class="grp-h"><h2>{E(title)}</h2><span class="src">{E(src)}</span></div>'


def mode_switch() -> str:
    return (f'<div class="mode"><span class="ctl-l" id="mode-l">{E(W["Mode label"])}</span>'
            f'<div class="wseg c2" role="group" aria-labelledby="mode-l" data-mode>'
            f'<button type="button" data-v="basic" aria-pressed="true">{E(W["Basic"])}</button>'
            f'<button type="button" data-v="adv" aria-pressed="false">{E(W["Advanced"])}</button></div>'
            f'<p class="tiny basic-only">{E(W["Mode basic note"])}</p><p class="tiny adv-only" hidden>{E(W["Mode adv note"])}</p></div>')


def method_test(total: dict | None, name: str, split: str) -> tuple[str, str]:
    """(tag, sentence) for one way's total over every change."""
    if not total:
        return "no", W["Method test none"].format(name=name)
    pct = round(total["inside"] * 100)
    lo, hi = 75, 90
    if pct < lo:
        return "no", W["Method test low"].format(split=split, pct=pct, name=name)
    if pct > hi:
        return "no", W["Method test high"].format(split=split, pct=pct, name=name)
    return "ok", W["Method test"].format(split=split, pct=pct, name=name)


def method_picker(data: dict) -> str:
    """How we work it out: the standard way and the two tested ways, each with
    its test result for this stock. Day of the news only."""
    name, split = data["name"], data["split"]
    rows = []
    for key, label, desc, total in (("own", "Method own", "Method own desc", data.get("own_total")),
                                    ("similar", "Method similar", "Method similar desc", (data["models"].get("similar") or {}).get("total")),
                                    ("model", "Method model", "Method model desc", (data["models"].get("model") or {}).get("total"))):
        avail = key == "own" or key in data["models"]
        tag, test = method_test(total, name, split)
        if not avail:
            tag, test = "no", W["Method unavailable"].format(name=name)
        word = W["Method checked"] if tag == "ok" else W["Method not checked"]
        std = f' <span class="dft">{E(W["Method standard"])}</span>' if key == "own" else ""
        rows.append(f'<label class="mopt"><input type="radio" name="wi-method" value="{key}" data-method="{key}"'
                    f'{" checked" if key == "own" else ""}{"" if avail else " disabled"}>'
                    f'<span class="mn">{E(W[label])}{std}</span><span class="md">{E(W[desc].format(name=name))}</span>'
                    f'<span class="mt"><span class="tag2 {tag}">{E(word)}</span>{E(test)}</span></label>')
    return (f'<fieldset class="mpick" data-methods><legend id="wi-mp-h">{E(W["Method head"])}</legend>'
            f'<p class="msrc">{E(W["Method src"])} {E(W["Method windows"])}</p>{"".join(rows)}'
            f'<p class="mnote">{E(W["Method note"])}</p></fieldset>')


def left(data: dict, sizes: dict) -> str:
    on = {"rates": True, "growth": True}
    name = data["name"]
    since = (data.get("growth") or {}).get("since", 2011)
    basic = ('<div class="basic-only" data-view="basic"><div class="grp">' + group_h(W["Group basic"], W["Group basic src"])
             + "".join(market_lever(c, data, sizes, False, on.get(c, False), "lot") for c, _ in MARKET)
             + growth_lever(data, False, on["growth"], "lot") + pe_lever(data, False, False, "lot") + "</div></div>")
    adv = ('<div class="adv-only" data-view="adv" hidden>'
           + '<div class="grp">' + group_h(W["Group company"], W["Group company src"].format(name=name, since=since))
           + growth_lever(data, True, True, "lot") + pe_lever(data, True, False, "lot") + "</div>"
           + '<div class="grp">' + group_h(W["Group economy"], W["Group economy src"])
           + market_lever("rates", data, sizes, True, True, "lot") + market_lever("inflation", data, sizes, True, False, "lot")
           + na_lever(W["Dollar"], W["Dollar note"]) + na_lever(W["Spending"], W["Spending note"]) + "</div>"
           + '<div class="grp">' + group_h(W["Group events"], W["Group events src"])
           + market_lever("tariffs", data, sizes, True, False, "lot") + market_lever("oil", data, sizes, True, False, "lot")
           + market_lever("war", data, sizes, True, False, "lot") + "</div>"
           + '<div class="grp">' + group_h(W["Group industry"], W["Group industry src"])
           + na_lever(W["Industry"], W["Industry note"]) + "</div></div>")
    run = (f'<div class="runbar desk"><button class="btn" type="button" data-run>{E(W["Run"])}</button>'
           f'<button class="btn ghost" type="button" data-reset>{E(W["Start over"])}</button>'
           f'<p class="tiny" data-runnote></p></div>'
           f'<div class="stickrun"><p class="tiny" data-runnote-short></p>'
           f'<button class="btn" type="button" data-run>{E(W["Run"])}</button></div>')
    return f'<div class="wi-left">{mode_switch()}{basic}{adv}{method_picker(data)}{run}</div>'


def right(data: dict) -> str:
    name = data["name"]
    empty = (f'<div class="wempty" data-empty><p class="res-k">{E(W["Empty kicker"])}</p><p class="res-h">{E(W["Empty head"])}</p>'
             f'<ol><li>{E(W["Empty 1"])}</li><li>{E(W["Empty 2"])}</li><li>{E(W["Empty 3"].format(name=name))}</li></ol>'
             f'<p class="res-p mt12">{E(W["Empty note"])}</p></div>')
    res = ('<div class="res first" data-res="past" hidden aria-live="polite"></div>'
           '<div class="res" data-res="math" hidden></div>'
           '<div class="res" data-res="peers" hidden></div>'
           '<div class="res adv-only" data-res="each" hidden></div>'
           f'<div class="actions" data-actions hidden><button class="btn ghost" type="button" data-copy>{E(W["Copy link"])}</button>'
           f'<button class="btn ghost" type="button" data-save>{E(W["Save"])}</button><span class="copied" data-copied hidden></span></div>'
           f'<p class="tiny wi-foot">{E(W["Footer"])}</p>')
    return f'<div class="wi-right">{empty}{res}</div>'


def page_body(data: dict, ticker: str, sizes: dict, price_html: str = "") -> str:
    name = data["name"]
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return (f'<div class="wrap"><p class="crumbs"><a href="../../../">Home</a> / <a href="../../../all/">Tech companies</a> / '
            f'<a href="../">{E(ticker)}</a> / {E(W["Breadcrumb"])}</p>'
            f'<div class="wi-head"><div><h1>{E(W["Heading"].format(name=name))}</h1><p class="lede">{E(W["Lede"])}</p></div>{price_html}</div></div>'
            f'<div class="wrap wi-grid" data-whatif>{left(data, sizes)}{right(data)}</div>'
            f'<script type="application/json" id="wi-data">{js}</script>')
