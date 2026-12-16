"""HTML for the stock page's Business outlook, Product strategy and Financials
(design canvas, stock page, approved Dec 16; Max added the same day), from
one company's entry in raw/sections/sections_<date>.json
(scripts/stock_sections.py).

Charts are drawn here as inline SVG with classes only (the site's content
security policy allows no inline styles). The period switch (8 quarters,
5 years, Max) shows one of three server-drawn sets; site.js flips them.
"""
from __future__ import annotations

import datetime as dt
import html

from site_copy import C

S = C["sections"]
FILED_ICON = ('<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.3" aria-hidden="true">'
              '<path d="M3 1h4l2 2v8H3z"></path><path d="M5 6h3M5 8h3"></path></svg>')
PERIODS = ("q8", "y5", "max")
DEFAULT = "y5"


def E(s) -> str:
    return html.escape(str(s), quote=True)


def src(tip: str) -> str:
    return f'<span class="src" title="{E(tip)}">{FILED_ICON}{E(S["Filed source"])}</span>'


def nice(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso[:10])
    except (TypeError, ValueError):
        return iso or ""
    return f"{d:%b} {d.day}, {d.year}"


def money(x, short: bool = False) -> str:
    if x is None:
        return "–"
    sign = "−" if x < 0 else ""
    a = abs(x)
    if a >= 1e12:
        s = f"{a / 1e12:.2f}T"
    elif a >= 1e11:
        s = f"{a / 1e9:.0f}B"
    elif a >= 1e9:
        s = f"{a / 1e9:.1f}B"
    elif a >= 1e6:
        s = f"{a / 1e6:.0f}M"
    else:
        s = f"{a:,.0f}"
    return f"{sign}${s}"


def count(x) -> str:
    if x is None:
        return "–"
    return f"{x / 1e9:.2f}B" if x >= 1e9 else f"{x / 1e6:.0f}M"


def pct(x, signed: bool = True, nd: int = 0) -> str:
    if x is None:
        return "–"
    s = f"{x:+.{nd}f}%" if signed else f"{x:.{nd}f}%"
    return s.replace("-", "−")


def pts(x) -> str:
    return f"{x:+.0f} pts".replace("-", "−")


def pill(word: str, band: int) -> str:
    t = "pos" if band > 0 else "neg" if band < 0 else "neu"
    return f'<span class="pill {t}">{E(word)}</span>', t


def nums(parts: list[tuple[str, str]]) -> str:
    bits = []
    for strong, rest in parts:
        s = f"<strong>{E(strong)}</strong> " if strong else ""
        bits.append(f"{s}{E(rest)}")
    return f'<div class="nums"><span>{" · ".join(bits)}</span></div>'


def details(see: str, body: str) -> str:
    return (f'<details class="full"><summary><span class="see">{E(see)}</span>'
            f'<span class="hide">{E(C["stock"]["Show less"])}</span></summary>'
            f'<div class="full-body">{body}</div></details>')


def head(kind: str, title: str, tip: str) -> str:
    return (f'<div class="part-h"><h3 id="h-{kind}">{E(title)}</h3>{src(tip)}</div>')


def link(text: str, url: str) -> str:
    return f'<a href="{E(url)}" rel="noopener nofollow" target="_blank">{E(text)}</a>' if url else E(text)


def joined(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


# --------------------------------------------------------------- outlook --

def outlook_reading(o: dict) -> tuple[int | None, str]:
    """The reading (+1, 0, -1 or None) and its word, for the lead and summary."""
    if not o or o.get("reading") is None:
        return None, ""
    return o["reading"], o.get("confidence", "")


def outlook_part(sec: dict | None, name: str) -> str:
    o = (sec or {}).get("outlook") or {}
    seg = (sec or {}).get("segments") or {}
    st = (sec or {}).get("strategy") or {}
    lines = []
    m = o.get("momentum")
    if m:
        p, t = pill(S[f"Momentum: {m['band']}"], m["band"])
        lines.append(f'<li class="drv {t}"><div class="top"><span class="name">{E(S["Momentum name"])}</span>{p}</div>'
                     + nums([(pct(m["latest"]), S["Momentum nums"]), (pts(m["diff"]), S["Momentum pace"])]) + "</li>")
    else:
        lines.append(f'<li class="drv none"><div class="top"><span class="name">{E(S["Momentum name"])}</span></div>'
                     f'<p>{E(S["No momentum"])}</p></li>')
    b, inv = o.get("booked"), o.get("inventory")
    second_line = ""
    if b and b.get("review"):
        lines.append(f'<li class="drv neu"><div class="top"><span class="name">{E(S["Booked name"])}</span>'
                     f'<span class="pill none">{E(S["Booked held"])}</span></div><p>{E(S["Booked held text"])}</p></li>')
    elif b:
        p, t = pill(S[f"Booked: {b['band']}"], b["band"])
        lines.append(f'<li class="drv {t}"><div class="top"><span class="name">{E(S["Booked name"])}</span>{p}</div>'
                     + nums([(pct(b["growth"]), S["Booked nums"]), (pts(b["diff"]), S["Booked vs"])]) + "</li>")
        second_line = S[f"Line booked: {b['band']}"]
    elif inv:
        p, t = pill(S[f"Stock: {inv['band']}"], inv["band"])
        lines.append(f'<li class="drv {t}"><div class="top"><span class="name">{E(S["Stock name"])}</span>{p}</div>'
                     + nums([(f"{inv['days']} days", f"{S['Stock nums']} {inv['days_before']} {S['Stock nums tail']}")])
                     + "</li>")
        second_line = S[f"Line stock: {inv['band']}"]

    body = []
    if o.get("reading") is not None:
        r = o["reading"]
        p, _ = pill(S[f"Reading: {r}"], r)
        first = S[f"Line momentum: {m['band']}"] if m["band"] or m["latest"] >= 0 else S["Line momentum: 0 down"]
        text = S["Line join"].format(a=first, b=second_line) if second_line else first + "."
        if second_line:
            c_text, bars = (S["Conf agree"], 2) if o.get("agree") else (S["Conf differ"], 1)
        else:
            c_text, bars = S["Conf one"], 1
        body.append(f'<div class="reading">{p}<p class="line">{E(text)}</p>'
                    f'<span class="conf"><span class="bars c{bars}" aria-hidden="true"><i></i><i></i><i></i></span>'
                    f'{E(c_text)}</span></div>')
    rules = [S["Rule momentum"], S["Rule booked"] if b else S["Rule stock"]]
    body.append('<ul class="rows">' + "".join(f"<li><p>{E(x)}</p></li>" for x in rules) + "</ul>")

    rows = ((seg.get("lines") or {}).get("rows")) or []
    if rows:
        span_days = _span_days(seg["lines"])
        growth_h = S["Lines growth year"] if span_days >= 300 else S["Lines growth quarter"]
        quotes = {x["name"]: x for x in st.get("lines", []) if x.get("fresh")}
        shown = rows[:5]
        rest = rows[5:]
        out = [f'<li class="hd"><span>{E(S["Lines business"])}</span><span>{E(S["Lines share"])}</span>'
               f'<span>{E(growth_h)}</span><span>{E(S["Lines words"].format(name=name))}</span></li>']
        for r in shown:
            q = quotes.get(r["name"])
            words = (f'&ldquo;{E(q["quote"])}&rdquo; ' + link("· " + _from(q), q["url"])) if q else "–"
            out.append(f'<li><span class="n">{E(r["name"])}</span><span class="d" data-h="{E(S["Lines share"])}">'
                       f'{pct(r["share"], False)}</span><span class="d" data-h="{E(growth_h)}">{pct(r["growth"])}</span>'
                       f'<span class="o">{words}</span></li>')
        if rest:
            share = sum(r["share"] for r in rest)
            out.append(f'<li><span class="n">{E(S["Lines other"])}</span><span class="d" data-h="{E(S["Lines share"])}">'
                       f'{pct(share, False)}</span><span class="d" data-h="{E(growth_h)}">–</span><span class="o">–</span></li>')
        body.append(f'<div class="lines"><h4>{E(S["Lines heading"])}</h4><ul>{"".join(out)}</ul></div>')
    else:
        body.append(f'<p class="small">{E(S["No lines"])}</p>')
    regions = ((seg.get("regions") or {}).get("rows")) or []
    if regions:
        chips = "".join(f"<span>{E(r['name'])} {pct(r['share'], False)}</span>" for r in regions[:6])
        body.append(f'<div class="where"><b>{E(S["Where"])}</b>{chips}</div>')
    note = S["Outlook note"].format(name=name)
    if seg.get("filed"):
        note += " " + S["Outlook note segments"].format(form=seg.get("form", ""), date=nice(seg["filed"]))
    body.append(f'<p class="tiny">{E(note)}</p>')
    return (f'<section class="part" aria-labelledby="h-outlook">{head("outlook", S["Outlook heading"], S["Outlook tip"])}'
            f'<ul class="drvs">{"".join(lines)}</ul>{details(S["Read more outlook"], "".join(body))}</section>')


def _span_days(t: dict) -> int:
    try:
        return (dt.date.fromisoformat(t["end"]) - dt.date.fromisoformat(t["start"])).days
    except (KeyError, ValueError):
        return 0


def _from(q: dict) -> str:
    k = q.get("kind", "")
    key = "From release" if k == "release" else "From 10-Q" if k == "10-Q" else "From 10-K"
    return S[key].format(date=nice(q.get("filed", "")))


# -------------------------------------------------------------- strategy --

def product_part(sec: dict | None, name: str) -> str:
    st = (sec or {}).get("strategy") or {}
    fresh = [x for x in st.get("lines", []) if x.get("fresh")]
    push = st.get("push")
    top = []
    if push:
        top.append('<p class="push">' + S["Main push"].format(line=E(push["name"]),
                                                              direction=E(S["Push: " + push["tag"]])) + "</p>")
    else:
        top.append(f'<p class="push">{E(S["No push"].format(name=name))}</p>')
    cards = []
    for x in fresh[:4]:
        cards.append(_card(x))
    if cards:
        top.append(f'<ul class="pl">{"".join(cards)}</ul>')

    body = []
    co = st.get("company")
    if co:
        body.append(f'<p class="kicker">{E(S["Company words"].format(name=name))}</p>'
                    f'<p>&ldquo;{E(co["quote"])}&rdquo; <span class="muted">'
                    f'{link("· " + S["Company words source"], co["url"])}</span></p>')
    rows = []
    for x in fresh[4:]:
        who = (S["Serves"].format(who=joined(x["serves"])) + ". ") if x.get("serves") else ""
        rows.append(f'<li><div class="top"><span class="name">{E(x["name"])}</span><span class="tag">{E(x["tag"])}</span></div>'
                    f'<p>{E(who)}&ldquo;{E(x["quote"])}&rdquo; <span class="muted">{link("· " + _from(x), x["url"])}</span></p></li>')
    for x in fresh:
        if x.get("before"):
            rows.append(f'<li><div class="top"><span class="name">{E(S["What changed"].format(line=x["name"]))}</span></div>'
                        f'<p>{E(S["A year ago"])} &ldquo;{E(x["before"])}&rdquo; '
                        f'<span class="muted">{link("· " + S["From 10-K"].format(date=nice(x.get("before_filed", ""))), x.get("before_url", ""))}</span> '
                        f'{E(S["Now"])} &ldquo;{E(x["quote"])}&rdquo;</p></li>')
    if rows:
        body.append(f'<ul class="rows">{"".join(rows)}</ul>')
    body.append(f'<p class="tiny">{E(S["Product rule"])}</p>')
    return (f'<section class="part" aria-labelledby="h-product">{head("product", S["Product heading"], S["Product tip"])}'
            f'{"".join(top)}{details(S["Read more product"], "".join(body))}</section>')


def _card(x: dict) -> str:
    who = f'<span class="who">{E(S["Serves"].format(who=joined(x["serves"])))}</span>' if x.get("serves") else ""
    change = S.get("Change: " + x.get("change", ""), "") if x.get("change") else ""
    fr = link(_from(x), x["url"]) + (f" · {E(change)}" if change else "")
    return (f'<li><div class="pt"><span class="pn">{E(x["name"])}</span><span class="tag">{E(x["tag"])}</span></div>'
            f'{who}<p class="q">&ldquo;{E(x["quote"])}&rdquo;</p><span class="fr">{fr}</span></li>')


# ------------------------------------------------------------ financials --

def bars(values: list, labels: list[str], what: str, light_last: bool = False,
         tops: list[str] | None = None, last_top: str = "") -> str:
    """A bar chart (viewBox 240 x 118, as in the design) that copes with
    negative values: bars go down from the zero line."""
    n = len(values)
    if not n:
        return ""
    vals = [v for v in values if v is not None]
    hi, lo = max(vals + [0]), min(vals + [0])
    top_y, bot_y = (24 if tops else 18), 92
    span = (hi - lo) or 1
    scale = (bot_y - top_y) / span
    zero = top_y + hi * scale
    slot = 220 / n
    w = slot * 0.74
    thin = n > 10
    out = [f'<line class="base" x1="0" y1="{zero:.1f}" x2="240" y2="{zero:.1f}"></line>']
    for i, (v, lab) in enumerate(zip(values, labels)):
        x = 10 + i * slot + (slot - w) / 2
        cx = x + w / 2
        if v is not None:
            h = abs(v) * scale
            y = zero - h if v >= 0 else zero
            cls = "bar light" if light_last and i == n - 1 else "bar"
            out.append(f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{max(h, 0.5):.1f}" rx="2"></rect>')
        if lab and (not thin or i % 2 == (n - 1) % 2):
            out.append(f'<text class="lab" x="{cx:.1f}" y="106" text-anchor="middle">{E(lab)}</text>')
        if tops and tops[i]:
            out.append(f'<text class="top" x="{cx:.1f}" y="{top_y - 6}" text-anchor="middle">{E(tops[i])}</text>')
    if last_top and values[-1] is not None:
        cx = 10 + (n - 1) * slot + slot / 2
        out.append(f'<text class="val" x="{cx:.1f}" y="12" text-anchor="middle">{E(last_top)}</text>')
    points = ", ".join(f"{lab} {money(v)}" for v, lab in zip(values, labels))
    label = S["Bars label"].format(what=what.lower(), points=points)
    return f'<svg class="bars" viewBox="0 0 240 118" role="img" aria-label="{E(label)}">{"".join(out)}</svg>'


def spark(values: list[float]) -> str:
    vals = [v for v in values if v is not None]
    if len(vals) < 2:
        return ""
    hi, lo = max(vals), min(vals)
    span = (hi - lo) or 1
    step = 152 / (len(vals) - 1)
    pts_ = " ".join(f"{4 + i * step:.0f},{24 - (v - lo) / span * 18:.0f}" for i, v in enumerate(vals))
    return (f'<svg class="spark" viewBox="0 0 160 28" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{pts_}" fill="none"></polyline></svg>')


def qlabel(end: str) -> str:
    """Calendar quarter of a quarter's end date: "Q3 '26"."""
    d = dt.date.fromisoformat(end)
    d = d - dt.timedelta(days=10) if d.day <= 10 else d     # 52-53 week years end early in a month
    return f"Q{(d.month - 1) // 3 + 1} '{d.year % 100:02d}"


def cagr(a, b, years: int):
    if a is None or b is None or a <= 0 or b <= 0 or years <= 0:
        return None
    return ((b / a) ** (1 / years) - 1) * 100


def margin(op, rev):
    return None if op is None or not rev else op / rev * 100


def chart(title: str, big: str, big_s: str, svg: str, note: str) -> str:
    return (f'<div class="chart"><h4>{E(title)}</h4><span class="big">{E(big)}</span> <span class="ch-s">{E(big_s)}</span>'
            f'{svg}<p class="ch-s">{E(note)}</p></div>')


def period_sets(f: dict) -> dict[str, str]:
    years, q, ttm = f.get("years", []), f.get("quarters", []), f.get("ttm")
    out = {}
    # 5 years: last 5 fiscal years plus the last 12 months when newer.
    y5 = years[-5:]
    if y5:
        rows = [(f"FY{y['fy'] % 100:02d}", y) for y in y5]
        if ttm and ttm.get("revenue") is not None:
            rows.append((S["Bar 12 mo"], ttm))
        last, lbl = rows[-1][1], (S["Last 12 months"] if ttm and ttm.get("revenue") is not None
                                  else S["Fiscal year"].format(fy=y5[-1]["fy"]))
        light = bool(ttm and ttm.get("revenue") is not None)
        labs = [r[0] for r in rows]
        g = cagr(y5[0]["revenue"], y5[-1]["revenue"], len(y5) - 1)
        lq = q[-1]["revenue_yoy"] if q else None
        rnote = (S["Growth note"].format(cagr=pct(g, False), q=pct(lq), n=len(y5) - 1) if lq is not None
                 else S["Growth note y"].format(cagr=pct(g, False), n=len(y5) - 1))
        m0, m1 = margin(y5[0]["opinc"], y5[0]["revenue"]), margin(last.get("opinc"), last.get("revenue"))
        out["y5"] = "".join([
            chart(S["Revenue"], money(last["revenue"]), lbl,
                  bars([r[1]["revenue"] for r in rows], labs, S["Revenue"], light, last_top=money(last["revenue"])), rnote),
            chart(S["Operating income"], money(last.get("opinc")), S["Margin"].format(m=pct(m1, False)),
                  bars([r[1].get("opinc") for r in rows], labs, S["Operating income"], light,
                       last_top=money(last.get("opinc"))),
                  S["Margin note"].format(a=pct(m0, False), b=pct(m1, False), fy=y5[0]["fy"])),
            chart(S["Free cash flow"], money(last.get("fcf")), lbl,
                  bars([r[1].get("fcf") for r in rows], labs, S["Free cash flow"], light, last_top=money(last.get("fcf"))),
                  S["FCF note"]),
        ])
    if q:
        labs = [qlabel(x["end"]) for x in q]
        last = q[-1]
        yoy = [pct(x["revenue_yoy"]) if x.get("revenue_yoy") is not None else "" for x in q]
        out["q8"] = "".join([
            chart(S["Revenue"], money(last["revenue"]), S["Latest quarter"],
                  bars([x["revenue"] for x in q], labs, S["Revenue"], tops=yoy),
                  S["Growth note q"].format(q=pct(last.get("revenue_yoy")))),
            chart(S["Operating income"], money(last.get("opinc")),
                  S["Margin"].format(m=pct(margin(last.get("opinc"), last["revenue"]), False)),
                  bars([x.get("opinc") for x in q], labs, S["Operating income"], last_top=money(last.get("opinc"))),
                  S["Margin note q"].format(m=pct(margin(last.get("opinc"), last["revenue"]), False))),
            chart(S["Free cash flow"], money(last.get("fcf")), S["Latest quarter"],
                  bars([x.get("fcf") for x in q], labs, S["Free cash flow"], last_top=money(last.get("fcf"))),
                  S["FCF note"]),
        ])
    if years:
        labs = [f"'{y['fy'] % 100:02d}" for y in years]
        last = years[-1]
        since = S["Since"].format(fy=years[0]["fy"])
        fy = S["Fiscal year"].format(fy=last["fy"])
        out["max"] = "".join([
            chart(S["Revenue"], money(last["revenue"]), fy,
                  bars([y["revenue"] for y in years], labs, S["Revenue"], last_top=money(last["revenue"])), since),
            chart(S["Operating income"], money(last.get("opinc")),
                  S["Margin"].format(m=pct(margin(last.get("opinc"), last["revenue"]), False)),
                  bars([y.get("opinc") for y in years], labs, S["Operating income"],
                       last_top=money(last.get("opinc"))), since),
            chart(S["Free cash flow"], money(last.get("fcf")), fy,
                  bars([y.get("fcf") for y in years], labs, S["Free cash flow"], last_top=money(last.get("fcf"))), since),
        ])
    return out


def full_table(f: dict, period: str) -> str:
    """Every period the switch picks, as a table that scrolls sideways."""
    years, q, ttm = f.get("years", []), f.get("quarters", []), f.get("ttm")
    if period == "q8":
        cols = [(qlabel(x["end"]), x) for x in q]
    elif period == "y5":
        cols = [(S["Fiscal year"].format(fy=y["fy"]), y) for y in years[-5:]]
        if ttm and ttm.get("revenue") is not None:
            cols.append((S["Last 12 months"], ttm))
    else:
        cols = [(S["Fiscal year"].format(fy=y["fy"]), y) for y in years]
    if not cols:
        return ""
    head_ = "".join(f"<th scope=\"col\">{E(c)}</th>" for c, _ in cols)
    body = []
    for key, name in (("revenue", S["Revenue"]), ("opinc", S["Operating income"]), ("fcf", S["Free cash flow"])):
        body.append(f'<tr><th scope="row">{E(name)}</th>' + "".join(f"<td>{money(r.get(key))}</td>" for _, r in cols) + "</tr>")
    return (f'<div class="fin-table" data-period="{period}"{"" if period == DEFAULT else " hidden"}>'
            f'<table><thead><tr><th scope="col">{E(S["Measure"])}</th>{head_}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def numbers_table(f: dict) -> str:
    years = f.get("years", [])
    if len(years) < 2:
        return ""
    a, b = years[-2], years[-1]
    first = years[-5] if len(years) >= 5 else years[0]
    span = b["fy"] - first["fy"]
    net = {x["end"]: x["net_cash"] for x in f.get("net_cash", [])}
    sh = {x["end"]: x["shares"] for x in f.get("shares", [])}
    ttm_fcf = (f.get("ttm") or {}).get("fcf") or b.get("fcf")
    latest_net = f["net_cash"][-1]["net_cash"] if f.get("net_cash") else None
    if latest_net is None:
        net_word = "–"
    elif latest_net >= 0:
        net_word = S["Net cash ok"]
    elif ttm_fcf and ttm_fcf > 0 and -latest_net <= 3 * ttm_fcf:
        net_word = S["Not stretched"]
    else:
        net_word = S["Stretched"]
    sh_a, sh_b, sh_0 = sh.get(a["end"]), sh.get(b["end"]), sh.get(first["end"])
    sh_word = S["Fewer shares"] if sh_b and sh_0 and sh_b < sh_0 else S["More shares"] if sh_b and sh_0 else "–"
    la, lb = S["Fiscal year"].format(fy=a["fy"]), S["Fiscal year"].format(fy=b["fy"])
    rows = [
        (S["Revenue"], money(a["revenue"]), money(b["revenue"]),
         S["A year"].format(x=pct(cagr(first["revenue"], b["revenue"], span), False))),
        (S["Operating income"], money(a.get("opinc")), money(b.get("opinc")),
         S["Margin from"].format(a=pct(margin(first.get("opinc"), first["revenue"]), False),
                                 b=pct(margin(b.get("opinc"), b["revenue"]), False))),
        (S["Free cash flow"], money(a.get("fcf")), money(b.get("fcf")),
         S["A year"].format(x=pct(cagr(first.get("fcf"), b.get("fcf"), span), False))),
        (S["Row net"], money(net.get(a["end"])), money(net.get(b["end"])), net_word),
        (S["Shares"], count(sh_a), count(sh_b), sh_word),
    ]
    out = [f'<li class="hd"><span>{E(S["Measure"])}</span><span>{E(la)}</span><span>{E(lb)}</span>'
           f'<span>{E(S["Five years"])}</span></li>']
    for n, x, y, z in rows:
        out.append(f'<li><span class="n">{E(n)}</span><span class="d" data-h="{E(la)}">{E(x)}</span>'
                   f'<span class="d" data-h="{E(lb)}">{E(y)}</span><span class="o">{E(z)}</span></li>')
    return f'<div class="lines"><ul>{"".join(out)}</ul></div>'


def trend_boxes(f: dict) -> str:
    boxes = []
    net = f.get("net_cash", [])
    if net:
        v = net[-1]["net_cash"]
        word = S["Net cash"] if v >= 0 else S["Net debt"]
        boxes.append(f'<div><strong>{E(word)}</strong> {money(abs(v))} <span class="muted">· {E(S["Net cash tail"])}</span>'
                     f'{spark([x["net_cash"] for x in net])}</div>')
    sh = f.get("shares", [])
    if len(sh) >= 2:
        recent = sh[-6:]
        a, b = recent[0]["shares"], recent[-1]["shares"]
        years_ = len(recent) - 1
        ch = (b / a - 1) * 100 if a else None
        n = count(b)
        if ch is None:
            text = n
        elif years_ == 5:
            text = (S["Shares flat"].format(n=n) if abs(ch) < 1 else
                    S["Shares down" if ch < 0 else "Shares up"].format(n=n, p=pct(abs(ch), False)))
        else:
            text = S["Shares years"].format(n=n, dir="down" if ch < 0 else "up", p=pct(abs(ch), False), y=years_)
        boxes.append(f'<div><strong>{E(S["Shares"])}</strong> {E(text)}{spark([x["shares"] for x in recent])}</div>')
    return f'<div class="trend">{"".join(boxes)}</div>' if boxes else ""


def financials_part(sec: dict | None, peers_line: str, compared: str, updated_tip: str) -> str:
    f = (sec or {}).get("financials") or {}
    sets = period_sets(f) if f else {}
    top = [f'<ul class="drvs">{peers_line}</ul>']
    body = []
    if sets:
        btns = "".join(
            f'<button type="button" data-period="{p}" aria-pressed="{"true" if p == DEFAULT else "false"}"'
            f'{" disabled" if p not in sets else ""}>{E(S["Period " + p])}</button>' for p in PERIODS)
        top.append(f'<div class="fin-top"><span class="seg" role="group" aria-label="{E(S["Period"])}">{btns}</span>'
                   f'<span class="tiny">{E(S["Period note"])}</span></div>')
        shown = DEFAULT if DEFAULT in sets else next(iter(sets))
        for p in PERIODS:
            if p in sets:
                top.append(f'<div class="charts" data-period="{p}"{"" if p == shown else " hidden"}>{sets[p]}</div>')
        top.append(trend_boxes(f))
        q = f.get("quarters", [])
        if q:
            yoy = [pct(x["revenue_yoy"]) if x.get("revenue_yoy") is not None else "" for x in q]
            body.append(f'<p class="kicker">{E(S["Quarterly view"])}</p>'
                        f'<div class="chart"><h4>{E(S["Quarterly chart"])}</h4>'
                        f'<span class="ch-s">{E(S["Quarterly chart note"])}</span>'
                        + bars([x["revenue"] for x in q], [qlabel(x["end"]) for x in q], S["Revenue"], tops=yoy)
                        + "</div>")
        nt = numbers_table(f)
        if nt:
            body.append(f'<p class="kicker">{E(S["See numbers"])}</p>{nt}')
        tables = "".join(full_table(f, p) for p in PERIODS if p in sets)
        if tables:
            body.append(tables + f'<p class="tiny">{E(S["Table note"])}</p>')
    else:
        top.append(f'<p class="small">{E(S["No financials"])}</p>')
    body.append(f'<p class="kicker">{E(S["Compared"])}</p>{compared}')
    return (f'<section class="part" aria-labelledby="h-company">{head("company", S["Financials heading"], updated_tip)}'
            f'{"".join(top)}{details(S["Read more financials"], "".join(body))}</section>')
