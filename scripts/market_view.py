"""Analysts and investors on the stock page (design approved Dec 17).

Reads one company's entry from raw/market/market_<date>.json (written by
scripts/market_data.py on the runner) and returns the section's HTML:
- analyst ratings: rating counts (Finnhub) and the average target (Alpha
  Vantage) when the build shows them (private site, config/site_flags.json),
  clearly labelled made-up numbers on preview builds, and otherwise a link out;
- who is betting which way: short sellers (FINRA short interest), company
  insiders (SEC Form 4, open-market buys and sales, past 90 days) and large
  funds (SEC 13F holdings, latest quarter).

A missing piece says "Not available this week" instead of leaving a gap.
Every visible word comes from site/copy.json (the "market" group).
"""
from __future__ import annotations

import datetime as dt
import html

from site_copy import C

E = html.escape
M = C["market"]
ANALYSTS_URL = "https://stockanalysis.com/stocks/{t}/forecast/"


def nice(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso or ""
    return f"{d:%b} {d.day}, {d.year}"


def big(n: float) -> str:
    """1234567 -> "1.2 million"."""
    n = float(n)
    for unit, size in (("trillion", 1e12), ("billion", 1e9), ("million", 1e6)):
        if abs(n) >= size:
            return f"{n / size:.1f} {unit}"
    return f"{n:,.0f}"


def money(n: float) -> str:
    return "$" + big(n)


def pct(x: float) -> str:
    return f"{x:.1f}%"


def _short(s: dict | None) -> tuple[str, str]:
    if not s or not s.get("shares"):
        return E(M["Missing"]), E(M["Missing source"])
    main = (M["Short pct"].format(pct=pct(s["pct"])) if s.get("pct") is not None
            else M["Short shares"].format(shares=big(s["shares"])))
    extra = []
    if s.get("prev"):
        ch = (s["shares"] - s["prev"]) / s["prev"] * 100
        extra.append(M["Short flat"] if abs(ch) < 2 else
                     M["Short up" if ch > 0 else "Short down"].format(p=pct(abs(ch))))
    if s.get("days") is not None:
        extra.append(M["Short days"].format(days=f"{s['days']:.1f}"))
    text = f"<strong>{E(main)}</strong>" + "".join(f'<span class="fr">{E(x)}</span>' for x in extra)
    return text, E(M["Short source"].format(date=nice(s.get("date", ""))))


def _insiders(i: dict | None) -> tuple[str, str]:
    if not i or i.get("sellers") is None:
        return E(M["Missing"]), E(M["Missing source"])
    src = E(M["Insiders source"].format(date=nice(i.get("to", ""))))
    if not i["sellers"] and not i["buyers"]:
        return f"<strong>{E(M['Insiders none'])}</strong>", src
    who = lambda n: "1 person" if n == 1 else f"{n} people"      # noqa: E731
    text = M["Insiders text"].format(sellers=who(i["sellers"]), buyers=who(i["buyers"]))
    net = (i.get("sold") or 0) - (i.get("bought") or 0)
    extra = []
    if net:
        extra.append(M["Insiders net sold" if net > 0 else "Insiders net bought"].format(amount=money(abs(net))))
    if i.get("planned"):
        extra.append(M["Insiders planned"].format(n=i["planned"]))
    return (f"<strong>{E(text)}</strong>" + "".join(f'<span class="fr">{E(x)}</span>' for x in extra), src)


def _funds(f: dict | None) -> tuple[str, str]:
    if not f or not f.get("shares"):
        return E(M["Missing"]), E(M["Missing source"])
    main = (M["Funds pct"].format(pct=pct(f["pct"])) if f.get("pct") is not None
            else M["Funds shares"].format(shares=big(f["shares"])))
    extra = []
    if f.get("pct") is not None and f.get("pct_before") is not None:
        d = f["pct"] - f["pct_before"]
        # Big swings usually mean the two quarters' filing sets don't line up, so leave them out.
        if abs(d) <= 10:
            extra.append(M["Funds flat"] if abs(d) < 0.5 else
                         M["Funds up" if d > 0 else "Funds down"].format(p=f"{abs(d):.1f}"))
    text = f"<strong>{E(main)}</strong>" + "".join(f'<span class="fr">{E(x)}</span>' for x in extra)
    return text, E(M["Funds source"].format(date=nice(f.get("period", ""))))


NOW = ' class="now"'
# Navy to pale grey, matching .r1 to .r5 in site.css (the legend swatches).
SHADES = {"r1": "#0E1A2B", "r2": "#3B4859", "r3": "#8A95A3", "r4": "#C5CDD6", "r5": "#EEF1F4"}
RATINGS = (("strongBuy", "Rating strong buy", "r1"), ("buy", "Rating buy", "r2"),
           ("hold", "Rating hold", "r3"), ("sell", "Rating sell", "r4"),
           ("strongSell", "Rating strong sell", "r5"))


def _month(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso)
    return f"{d:%b} {d.year}"


def _total(r: dict) -> int:
    return sum(int(r.get(k) or 0) for k, _, _ in RATINGS)


def ratings_rows(a: dict | None) -> list[dict]:
    """Monthly rows with at least one rating, newest first, at most four."""
    rows = [r for r in (a or {}).get("recs") or [] if isinstance(r, dict) and r.get("period") and _total(r) > 0]
    return sorted(rows, key=lambda r: str(r["period"]), reverse=True)[:4]


def bar_widths(r: dict) -> list[float]:
    """Each rating's share of the bar, in percent, adding up to 100."""
    n = _total(r)
    w = [round(100 * int(r.get(k) or 0) / n, 1) for k, _, _ in RATINGS]
    w[max(range(5), key=lambda i: w[i])] += round(100 - sum(w), 1)
    return w


def analysts_block(a: dict | None, name: str, sample: bool = False) -> str | None:
    """The Analyst ratings column as approved, or None when there is nothing to show."""
    rows = ratings_rows(a)
    if not rows:
        return None
    now = rows[0]
    n = _total(now)
    month = _month(now["period"])
    counts = [int(now.get(k) or 0) for k, _, _ in RATINGS]
    label = M["Ratings bar label"].format(
        **{c: n_ for (_, _, c), n_ in zip(RATINGS, counts)}, month=month)
    # An SVG bar: the site's Content-Security-Policy drops inline style
    # attributes, so widths go in SVG attributes, as in the other charts.
    x, rects = 0.0, []
    for (_, _, c), w in zip(RATINGS, bar_widths(now)):
        if w > 0:
            rects.append(f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="10" fill="{SHADES[c]}"/>')
            x += w
    legend = "".join(f'<li><i class="{c}" aria-hidden="true"></i>{E(M[k])} <b>{v}</b></li>'
                     for (_, k, c), v in zip(RATINGS, counts))
    trs = "".join(
        f'<tr{NOW if i == 0 else ""}><td>{E(_month(r["period"]))}</td>'
        f'<td>{int(r.get("strongBuy") or 0) + int(r.get("buy") or 0)}</td><td>{int(r.get("hold") or 0)}</td>'
        f'<td>{int(r.get("sell") or 0) + int(r.get("strongSell") or 0)}</td></tr>'
        for i, r in enumerate(rows))
    trend = (f'<p class="kicker">{E(M["Ratings trend kicker"])}</p>'
             f'<table class="rtr" aria-label="{E(M["Ratings trend label"])}"><thead><tr>'
             f'<th scope="col">{E(M["Ratings col month"])}</th><th scope="col">{E(M["Ratings col buy"])}</th>'
             f'<th scope="col">{E(M["Ratings col hold"])}</th><th scope="col">{E(M["Ratings col sell"])}</th>'
             f'</tr></thead><tbody>{trs}</tbody></table>')
    t = (a or {}).get("target") or {}
    with_target = has_target(a)
    if sample:
        cap = M["Ratings caption sample"]
    elif with_target:
        cap = M["Ratings caption"].format(month=month, date=nice(t.get("date", "")))
    else:
        cap = M["Ratings caption no target"].format(month=month)
    cap = M["Ratings combine"] + " " + cap
    if with_target:
        tail = (f'<table class="kv"><caption>{E(cap)}</caption><tbody><tr>'
                f'<th scope="row">{E(M["Ratings target"])}</th><td>${t["value"]:,.2f}</td></tr></tbody></table>')
    else:
        tail = f'<p class="tiny">{E(cap)}</p>'
    note = f'<p class="rsample">{E(M["Ratings sample note"])}</p>' if sample else ""
    return (f'<div class="mkt-a"><p class="kicker">{E(M["Analysts kicker"])}</p>{note}'
            f'<p class="rlead"><strong>{E(M["Ratings lead count"].format(n=n))}</strong> '
            f'{E(M["Ratings lead rest"].format(name=name, month=month))}</p>'
            f'<svg class="rbar5" viewBox="0 0 100 10" preserveAspectRatio="none" role="img" '
            f'aria-label="{E(label)}">{"".join(rects)}</svg>'
            f'<ul class="rleg">{legend}</ul>{trend}{tail}</div>')


def has_target(a: dict | None) -> bool:
    t = (a or {}).get("target") or {}
    return isinstance(t, dict) and isinstance(t.get("value"), (int, float)) and t["value"] > 0


def sample_ratings(ticker: str, today: dt.date) -> dict:
    """Made-up counts for preview builds, steady per ticker, so the layout can be seen.
    They are labelled as sample numbers on the page and never come from a source."""
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(ticker))
    first = today.replace(day=1)
    recs = []
    for i in range(4):
        y, m = divmod(first.month - 1 - i, 12)
        period = dt.date(first.year + y, m + 1, 1)
        k = seed + 7 * i
        recs.append({"period": period.isoformat(), "strongBuy": 4 + k % 9, "buy": 8 + k % 13,
                     "hold": 5 + k % 11, "sell": k % 4, "strongSell": k % 3 // 2})
    return {"recs": recs, "target": {"value": 50 + seed % 400 + 0.25, "date": today.isoformat()}}


def market_part(m: dict | None, ticker: str, name: str, analysts: dict | None = None,
                sample: bool = False) -> str:
    """analysts: this company's entry from raw/analysts/analysts_<date>.json, passed only
    when the build shows real ratings; sample: show made-up, labelled counts instead."""
    m = m or {}
    rows = [(M["Short who"], *_short(m.get("short"))),
            (M["Insiders who"], *_insiders(m.get("insiders"))),
            (M["Funds who"], *_funds(m.get("funds")))]
    trs = "".join(f'<tr><td class="n">{E(w)}</td><td>{what}</td><td class="s">{s}</td></tr>'
                  for w, what, s in rows)
    url = ANALYSTS_URL.format(t=E(ticker.lower().replace("-", ".")))
    shown = analysts_block(analysts, name, sample=sample)
    link_out = (f'<div class="mkt-a"><p class="kicker">{E(M["Analysts kicker"])}</p>'
                f'<p class="small">{E(M["Analysts text"])}</p>'
                f'<p><a class="ext" href="{url}" rel="noopener nofollow" target="_blank">'
                f'{E(M["Analysts link"].format(ticker=ticker))}</a></p>'
                f'<p class="tiny">{E(M["Analysts link note"])}</p></div>')
    real = bool(shown) and not sample
    tgt = "" if has_target(analysts) else " counts"
    bets = (f'<div class="mkt-b"><p class="kicker">{E(M["Bets kicker"])}</p><div class="tblwrap">'
            f'<table class="dt pos"><thead><tr><th scope="col">{E(M["Column who"])}</th>'
            f'<th scope="col">{E(M["Column what"])}</th><th scope="col">{E(M["Column source"])}</th></tr></thead>'
            f'<tbody>{trs}</tbody></table></div></div>')
    how = "".join(f"<p>{M[k]}</p>" for k in ("How short", "How insiders", "How funds",
                                              f"How analysts shown{tgt}" if real else "How analysts"))
    st = C["stock"]
    details = (f'<details class="full"><summary><span class="see">{E(M["How heading"])}</span>'
               f'<span class="hide">{E(st["Show less"])}</span></summary><div class="full-body">'
               f'{how}<p class="disclaimer">{E(M["Disclaimer"])}</p></div></details>')
    return (f'<section class="sec part" id="market" aria-labelledby="h-market">'
            f'<div class="ph"><h2 id="h-market">{E(M["Heading"])}</h2>'
            f'<span class="src" title="{E(M[f"Source tip shown{tgt}" if real else "Source tip"])}">'
            f'{E(M[f"Source shown{tgt}" if real else "Source"])}</span></div>'
            f'<p class="small">{E(M["Caption"].format(name=name.rstrip(".")))}</p>'
            f'<div class="mkt">{shown or link_out}{bets}</div>{details}</section>')
