"""Analysts and investors on the stock page (design approved Dec 17).

Reads one company's entry from raw/market/market_<date>.json (written by
scripts/market_data.py on the runner) and returns the section's HTML:
- analyst ratings link out (no free source allows showing them yet);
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


def market_part(m: dict | None, ticker: str, name: str) -> str:
    m = m or {}
    rows = [(M["Short who"], *_short(m.get("short"))),
            (M["Insiders who"], *_insiders(m.get("insiders"))),
            (M["Funds who"], *_funds(m.get("funds")))]
    trs = "".join(f'<tr><td class="n">{E(w)}</td><td>{what}</td><td class="s">{s}</td></tr>'
                  for w, what, s in rows)
    url = ANALYSTS_URL.format(t=E(ticker.lower().replace("-", ".")))
    analysts = (f'<div class="mkt-a"><p class="kicker">{E(M["Analysts kicker"])}</p>'
                f'<p class="small">{E(M["Analysts text"])}</p>'
                f'<p><a class="ext" href="{url}" rel="noopener nofollow" target="_blank">'
                f'{E(M["Analysts link"].format(ticker=ticker))}</a></p>'
                f'<p class="tiny">{E(M["Analysts link note"])}</p></div>')
    bets = (f'<div class="mkt-b"><p class="kicker">{E(M["Bets kicker"])}</p><div class="tblwrap">'
            f'<table class="dt pos"><thead><tr><th scope="col">{E(M["Column who"])}</th>'
            f'<th scope="col">{E(M["Column what"])}</th><th scope="col">{E(M["Column source"])}</th></tr></thead>'
            f'<tbody>{trs}</tbody></table></div></div>')
    how = "".join(f"<p>{M[k]}</p>" for k in ("How short", "How insiders", "How funds", "How analysts"))
    st = C["stock"]
    details = (f'<details class="full"><summary><span class="see">{E(M["How heading"])}</span>'
               f'<span class="hide">{E(st["Show less"])}</span></summary><div class="full-body">'
               f'{how}<p class="disclaimer">{E(M["Disclaimer"])}</p></div></details>')
    return (f'<section class="sec part" id="market" aria-labelledby="h-market">'
            f'<div class="ph"><h2 id="h-market">{E(M["Heading"])}</h2>'
            f'<span class="src" title="{E(M["Source tip"])}">{E(M["Source"])}</span></div>'
            f'<p class="small">{E(M["Caption"].format(name=name.rstrip(".")))}</p>'
            f'<div class="mkt">{analysts}{bets}</div>{details}</section>')
