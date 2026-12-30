"""HTML for the ready-made What if results (design approved Dec 30: "Go with
both"): the card on each stock page and Start from a what if on the home page.
My list draws the same thing in the browser (site/assets/site.js) from
assets/stocks.json. Bars are inline SVG, since the site's content policy
doesn't allow inline styles."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from html import escape

import what_if_ready as wir

SCALES = [3, 6, 9, 12, 15, 20, 30, 50]
HOME_MAX = 5


def E(s) -> str:
    return escape(str(s), quote=True)


def pct(x: float, nd: int = 1) -> str:
    """Same text as pct() in what-if.js: toFixed rounding (a tie goes away
    from zero), 0.0% for anything that rounds to zero, a real minus sign."""
    v = Decimal(x * 100)
    v = v.quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)   # ties away from zero, as toFixed does
    if v == 0:
        return f"{0:.{nd}f}%"
    s = f"{v:.{nd}f}"
    return ("+" + s if v > 0 else s.replace("-", "\u2212")) + "%"


def scale(vals: list[float]) -> int:
    m = max((abs(v) for v in vals), default=0) * 100 * 1.05
    return next((s for s in SCALES if s >= m), SCALES[-1])


def _x(v: float, s: int) -> float:
    return round(10 + (max(-s, min(s, v * 100)) + s) / (2 * s) * 280, 2)


def bar(mid: float, lo: float, hi: float, s: int, ordinary: bool = False) -> str:
    """One 8-in-10 range with its middle run, on a scale of ±s percent."""
    a, b, m, z = _x(lo, s), _x(hi, s), _x(mid, s), _x(0, s)
    cls = "rb o" if ordinary else "rb"
    return (f'<svg class="{cls}" viewBox="0 0 300 14" aria-hidden="true" focusable="false">'
            f'<line class="tr" x1="10" y1="7" x2="290" y2="7"/><line class="z" x1="{z}" y1="1" x2="{z}" y2="13"/>'
            f'<rect class="s" x="{a}" y="3" width="{max(b - a, 1):.2f}" height="8" rx="4"/>'
            f'<circle class="d" cx="{m}" cy="7" r="5"/></svg>')


def axis(s: int) -> str:
    ticks = [-s, -s / 2, 0, s / 2, s]
    txt = "".join(f'<text x="{_x(t / 100, s)}" y="11" text-anchor="middle">'
                  f'{("+" if t > 0 else "\u2212" if t < 0 else "")}{abs(t):g}%</text>' for t in ticks)
    return f'<svg class="rbax" viewBox="0 0 300 14" aria-hidden="true" focusable="false">{txt}</svg>'


def headline(r: dict, name: str, w: dict) -> str:
    lean = {"up": w["Lean up"], "down": w["Lean down"]}.get(r["lean"], "")
    return w["Headline"].format(phrase=w["Phrase " + r["key"]], name=name, swing=w["Swing " + r["swing"]], lean=lean)


def link(key: str) -> str:
    return f"what-if/#v=basic&amp;{key}={wir.STEP}"


def card(name: str, results: dict[str, dict], group: str, w: dict, quick: str) -> str:
    """The What if card on a stock page: the checked change that swung most
    differently from usual, else a card with no result and quick starts."""
    top = wir.pick(results)
    if top is None:
        return (f'<section class="wic" aria-labelledby="wic-t" data-wic="none">'
                f'<div class="wic-top"><p class="k">{E(w["Kicker"])}</p><p class="src">{E(w["Fallback source"])}</p></div>'
                f'<div class="wic-body two"><div><h2 class="wic-t" id="wic-t">{E(w["Fallback question"].format(name=name))}</h2>'
                f'<p class="wic-s">{E(w["Fallback text"].format(name=name))}</p></div>'
                f'<div class="wic-act"><a class="btn" href="what-if/">{E(w["Fallback button"])}</a></div></div>'
                f'<div class="wic-more"><span class="lbl">{E(w["Fallback label"])}</span>{quick}</div></section>')
    y, o = top["you"], top["ord"]
    s = scale([y["lo"], y["hi"], o["lo"], o["hi"]])
    src = w["Source own"].format(name=name) if top["src"] == "own" else w["Source group"].format(group=group)
    tags = f'<span class="it"><span class="tag2 ok">{E(w["Checked"])}</span>{E(w["Range checked"])}</span>'
    tags += (f'<span class="it"><span class="tag2 ok">{E(w["Checked"])}</span>{E(w["Lean checked"])}</span>' if top["lean_ok"]
             else f'<span class="it"><span class="tag2 no">{E(w["Not proven"])}</span>{E(w["Lean not proven"])}</span>')
    vals = lambda st: E(w["Bar values"].format(mid=pct(st["mid"]), lo=pct(st["lo"]), hi=pct(st["hi"])))
    others = [r for r in results.values() if r["range"] and r["key"] != top["key"]]
    others.sort(key=lambda r: (-wir.strength(r), wir.CHANGES.index(r["key"])))
    chips = "".join(f'<a class="qchip" href="{link(r["key"])}" data-wic-chip="{r["key"]}">{E(w["Name " + r["key"]])} '
                    f'<i>\u00b7 {E(w["Chip " + r["swing"]])}</i></a>' for r in others)
    more = (f'<div class="wic-more"><span class="lbl">{E(w["More label"])}</span>{chips}</div>' if chips else "")
    return (f'<section class="wic" aria-labelledby="wic-t" data-wic="{top["key"]}">'
            f'<div class="wic-top"><p class="k">{E(w["Kicker"])}</p><p class="src">{E(src)}</p></div>'
            f'<div class="wic-body"><div><h2 class="wic-t" id="wic-t">{E(headline(top, name, w))}</h2>'
            f'<p class="wic-s">{E(w["Sub %d" % top["days"]])}</p><p class="wic-tags">{tags}</p></div>'
            f'<div class="wic-viz" role="img" aria-label="{E(w["Bar " + top["key"]])}: {vals(y)}. {E(w["Bar ordinary"])}: {vals(o)}.">'
            f'<div class="rbl"><b>{E(w["Bar " + top["key"]])}</b><span data-wic-you>{vals(y)}</span></div>{bar(y["mid"], y["lo"], y["hi"], s)}'
            f'<div class="rbl"><b>{E(w["Bar ordinary"])}</b><span data-wic-ord>{vals(o)}</span></div>{bar(o["mid"], o["lo"], o["hi"], s, True)}'
            f'{axis(s)}<p class="wic-cap">{E(w["Bar caption"])}</p></div>'
            f'<div class="wic-act"><a class="btn" href="{link(top["key"])}" data-wic-open>{E(w["Button"])}</a>'
            f'<a class="l" href="what-if/">{E(w["Own link"])}</a></div></div>{more}</section>')


def home(rows: list[tuple[str, str, dict]], w: dict) -> str:
    """Start from a what if on home: for each change, the checked stocks that
    swung wider than usual and those that were calmer, most first; stocks not
    checked for that change are left out and counted. rows: (ticker, name,
    ready results)."""
    keys = [c for c in wir.CHANGES if any(c in r for _, _, r in rows)]
    if not keys:
        return ""
    chips = "".join(f'<button type="button" class="qchip" data-whm="{c}" aria-pressed="{"true" if i == 0 else "false"}" '
                    f'aria-controls="whm-{c}">{E(w["Name " + c])}</button>' for i, c in enumerate(keys))
    panels = []
    for i, c in enumerate(keys):
        have = [(t, n, r[c]) for t, n, r in rows if c in r]
        ok = [x for x in have if x[2]["range"]]
        wider = sorted([x for x in ok if x[2]["swing"] == "wider"], key=lambda x: (-x[2]["ratio"], x[1].lower()))[:HOME_MAX]
        calmer = sorted([x for x in ok if x[2]["swing"] == "calmer"], key=lambda x: (x[2]["ratio"], x[1].lower()))[:HOME_MAX]
        s = scale([v for _, _, r in wider + calmer for v in (r["you"]["lo"], r["you"]["hi"], r["ord"]["lo"], r["ord"]["hi"])])

        def item(x):
            t, n, r = x
            lean = {"up": w["Leaned up"], "down": w["Leaned down"]}.get(r["lean"], w["No direction"])
            y, o = r["you"], r["ord"]
            return (f'<div class="whm-it" data-t="{E(t)}"><div><a href="stock/{E(t)}/{link(c)}">{E(n)}</a> '
                    f'<span class="t">{E(t)}</span><div class="v">{E(lean)}</div></div><div>'
                    f'{bar(y["mid"], y["lo"], y["hi"], s)}{bar(o["mid"], o["lo"], o["hi"], s, True)}'
                    f'<div class="rbl"><span>{E(pct(y["lo"]))} to {E(pct(y["hi"]))}</span>'
                    f'<span>{E(w["Usual"].format(lo=pct(o["lo"]), hi=pct(o["hi"])))}</span></div></div></div>')
        col = lambda h, xs, k: (f'<div class="whm-col" data-col="{k}"><h3>{E(h)}</h3>'
                                + ("".join(item(x) for x in xs) or f'<p class="whm-empty">{E(w["Home none"])}</p>') + "</div>")
        about = sum(1 for x in ok if x[2]["swing"] == "about")
        nc = len(have) - len(ok)
        notes = []
        if about:
            notes.append(w["Home about"].format(n=about))
        if nc:
            notes.append(w["Home not checked 1"] if nc == 1 else w["Home not checked"].format(n=nc))
        panels.append(f'<div class="whm-p" id="whm-{c}" data-whm-p="{c}"{"" if i == 0 else " hidden"}>'
                      f'<div class="whm-cols">{col(w["Home wider"], wider, "wider")}{col(w["Home calmer"], calmer, "calmer")}</div>'
                      f'<p class="whm-note">{E(" ".join(notes))}</p></div>')
    return (f'<section class="whm" aria-labelledby="h-whm"><h2 id="h-whm">{E(w["Home heading"])}</h2>'
            f'<p class="sub">{E(w["Home sub"])}</p>'
            f'<div class="wsx-chips" role="group" aria-label="{E(w["Home chips label"])}">{chips}'
            f'<span class="wsx-hard">{E(w["How hard"])}<b>{E(w["How hard value"])}</b></span></div>'
            + "".join(panels) + f'<p class="whm-foot">{E(w["Home foot"])}</p></section>')
