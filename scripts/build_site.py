"""Build the Basic site (static HTML) into dist/ for Cloudflare Pages.

Reads, all on the same runner:
- the latest company results from scripts/site_scores.py
  (raw/company_results/company_scores_<date>.csv, MVP list rows only);
- the MVP list (config/mvp_list.csv): the tech companies in the S&P 500 and
  Nasdaq-100 that the site covers, with the indexes each is in;
- the latest economy numbers (data/fred/) and industry readings
  (results/industry_run/readings.csv) for the stock page's short lines;
- the economy and industry readings by group (results/stock_mapping/, via
  stock_mapping.Mapper) and the card text from scripts/stock_view.py;
- the next results date per stock, if the upcoming-dates step ran
  (raw/upcoming/coming_up_<date>.csv), and the market dates it commits
  (data/upcoming/market_dates.csv);
- TradingView symbols (data/price/price_symbols.csv) for the Price card.

Writes dist/: the home page with search, one page per company on the MVP list, How it
works, Terms, Privacy, Data sources, a 404 page, robots.txt and _headers
(Cloudflare Pages security headers). The build stops with an error, and so
publishes nothing, when fewer than --min-pages stock pages or --min-scored
scored companies come out, so a bad data week leaves the last good site up.

    python scripts/build_site.py [--scores CSV] [--out dist] [--min-pages 70]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stock_view as sv
import what_if_view as wiv                               # noqa: E402
import what_if_ready as wir                              # noqa: E402
import what_if_ready_view as wrv                         # noqa: E402
from price_chart import card_html, price_symbols, resolve   # noqa: E402
from stock_mapping import Mapper                      # noqa: E402
from site_copy import C, say, cap   # noqa: E402
import sections_view as secv                          # noqa: E402
import market_view as mv                              # noqa: E402
import rethink_view as rv                             # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "raw" / "company_results"
UPCOMING_RAW = ROOT / "raw" / "upcoming"
MARKET_DATES = ROOT / "data" / "upcoming" / "market_dates.csv"
MVP_LIST = ROOT / "config" / "mvp_list.csv"
FRED = ROOT / "data" / "fred"
INDUSTRY_READINGS = ROOT / "results" / "industry_run" / "readings.csv"
ASSETS = ROOT / "site" / "assets"
SECTIONS = ROOT / "raw" / "sections"
MARKET = ROOT / "raw" / "market"
SECTION_DATA: dict[str, dict] = {}      # ticker -> its entry in sections_<date>.json
MARKET_DATA: dict[str, dict] = {}       # ticker -> its entry in market_<date>.json
ANALYSTS = ROOT / "raw" / "analysts"
WHAT_IF = ROOT / "raw" / "what_if"
WI_DATA: dict = {}       # what_if_<date>.json, when the What if data step ran
WI_MODELS: dict = {}     # models_<date>.json: Similar stocks and Learning model (approved Dec 30)
READY: dict = {}         # ticker -> ready-made What if results (what_if_ready.py)
PEER_IN: dict = {}       # peer_inputs_<date>.json from site_scores.py
SITE_FLAGS = ROOT / "config" / "site_flags.json"
ANALYST_DATA: dict[str, dict] = {}      # ticker -> its entry in analysts_<date>.json (real ratings only)
PEERS: dict[str, dict] = {}             # ticker -> its movement against its group (rethink_view.peer_table)
MOONSHOTS: dict[str, list] = {}         # ticker -> long-range bets (config/moonshots.json)
# "off": link out. "real": Finnhub and Alpha Vantage data, only when site_flags.json
# turns analyst_ratings on, or on a preview build (ANALYST_PREVIEW=1, private behind
# Cloudflare Access) that has a ratings file. "sample": made-up, labelled numbers,
# on a preview build without a ratings file (or ANALYST_SAMPLE=1 in tests).
RATINGS_MODE = ["off"]
BUILD_DAY = [dt.datetime.now(dt.timezone.utc).date()]


def analysts_for(ticker: str) -> tuple[dict | None, bool]:
    """This company's ratings entry for the page, and whether it is sample data."""
    if RATINGS_MODE[0] == "real":
        return ANALYST_DATA.get(ticker), False
    if RATINGS_MODE[0] == "sample":
        return mv.sample_ratings(ticker, BUILD_DAY[0]), True
    return None, False


def ver(name):
    """A short content hash for an asset, added to its address so a browser
    fetches the new file as soon as it changes (assets are cached an hour)."""
    return hashlib.sha256((ASSETS / name).read_bytes()).hexdigest()[:10]
LAUNCH = dt.date(2026, 12, 4)       # "Last updated" on Terms
PRIVACY_UPDATED = dt.date(2026, 12, 23)  # My list (kept in the browser)
MY_LIST = True    # design approved Dec 23 (private site, so the legal-read hold is lifted)
LATE_DAYS = 9                       # the page says the update is late after this

E = html.escape
FONTS = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"
SEARCH_ICON = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" '
               'aria-hidden="true"><circle cx="7" cy="7" r="5"/><path d="M11 11l3.5 3.5"/></svg>')
PLUS_ICON = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" '
             'aria-hidden="true"><path d="M8 3v10M3 8h10"></path></svg>')
LINK_ICON = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">'
             '<path d="M6.5 9.5l3-3"></path><path d="M7 4.5l1.2-1.2a2.8 2.8 0 0 1 4 4L11 8.5"></path>'
             '<path d="M9 11.5l-1.2 1.2a2.8 2.8 0 0 1-4-4L5 7.5"></path></svg>')
X_ICON = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">'
          '<path d="M4 4l8 8M12 4l-8 8"></path></svg>')
LOGO = ('<svg viewBox="0 0 28 28" aria-hidden="true"><rect x="2" y="11" width="24" height="6" '
        'rx="3" fill="currentColor" opacity=".18"/><rect x="2" y="11" width="24" height="6" rx="3" '
        'fill="none" stroke="currentColor" stroke-opacity=".5"/><circle cx="18" cy="14" r="4.5" '
        'fill="var(--accent)"/></svg>')
FILED_ICON = ('<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.3" '
              'aria-hidden="true"><path d="M3 1h4l2 2v8H3z"/><path d="M5 6h3M5 8h3"/></svg>')
OFFICIAL_ICON = ('<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.3" '
                 'aria-hidden="true"><path d="M1 4l5-3 5 3M2 5v5M5 5v5M7 5v5M10 5v5M1 11h10"/></svg>')
MODEL_ICON = ('<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.3" '
              'aria-hidden="true"><circle cx="6" cy="6" r="4.5"/><path d="M6 3.5V6l2 1.5"/></svg>')

# Every visible word comes from site/copy.json (scripts/site_copy.py).
FOOTER = C["every_page"]["Footer note"]
POSITIONING = C["every_page"]["Site description"]
WINDS = ["Strong tailwind", "Tailwind", "Neutral", "Headwind", "Strong headwind"]
ECON_LINES = {k: C["economy"][k] for k in WINDS}
CONF_BARS = {"High": 3, "Medium": 2, "Low": 1}
MARK = {"Well above peers": 5, "Above peers": 4, "In line with peers": 3, "Below peers": 2,
        "Well below peers": 1, "Strong tailwind": 5, "Tailwind": 4, "Neutral": 3,
        "Headwind": 2, "Strong headwind": 1}


# ------------------------------------------------------------------ helpers --

def tone(label: str) -> str:
    n = MARK.get(label)
    return "none" if n is None else "pos" if n > 3 else "neg" if n < 3 else "neu"


def pill(label: str) -> str:
    n = MARK.get(label)
    mark = (f'<span class="mark pos{n}" aria-hidden="true">' + "<i></i>" * 5 + "</span>"
            if n else "")
    plain = "" if n else " plain"
    return f'<span class="rd {tone(label)}{plain}">{mark}{E(C["labels"].get(label, label))}</span>'


def conf(level: str, reason: str = "") -> str:
    if not level:
        return ""
    bars = f'<span class="bars c{CONF_BARS.get(level, 1)}" aria-hidden="true"><i></i><i></i><i></i></span>'
    extra = f' <span class="muted">· {E(reason)}</span>' if reason else ""
    shown = C["labels"].get(f"{level} confidence", f"{level} confidence")
    return f'<span class="conf">{bars}{E(shown)}{extra}</span>'


def signed(x) -> str:
    if x is None:
        return ""
    return f"{x:+.1f}".replace("-", "−")


def ruler(score, low, high) -> str:
    if score is None:
        return ""
    lo = "" if low is None else f"{low:.2f}"
    hi = "" if high is None else f"{high:.2f}"
    return (f'<div class="ruler" data-score="{score:.2f}" data-low="{lo}" data-high="{hi}" '
            'aria-hidden="true"><span class="rng"></span><span class="dot"></span></div>')


def src(label: str, icon: str = "", tip: str = "") -> str:
    t = f' title="{E(tip)}"' if tip else ""
    return f'<span class="src"{t}>{E(label)}</span>'


def nice_date(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso or ""
    return f"{d:%b} {d.day}, {d.year}"


def page(title: str, body: str, depth: int, desc: str = "", root: str | None = None,
         search: bool = True, bleed: bool = False, scripts: tuple = ()) -> str:
    """One page. depth: how many folders below the site root (relative links);
    root: an absolute base instead ("/" for the 404 page). search: the header
    search box (the home page has its own, larger one)."""
    up = root if root is not None else "../" * depth
    EP = C["every_page"]
    d = E(desc or POSITIONING)
    msgs = (f'data-msg-none="{E(EP["Search: no match"])}" data-msg-one="{E(EP["Filter: one match"])}" '
            f'data-msg-many="{E(EP["Filter: many matches"])}"')
    hsearch = (f'<form class="hsearch" role="search" action="{up}all/" method="get" data-search>'
               f'<label class="vh" for="hq">{E(EP["Search label"])}</label>{SEARCH_ICON}'
               '<input id="hq" name="q" type="search" autocomplete="off" spellcheck="false" '
               f'placeholder="{E(EP["Search placeholder"])}" aria-controls="hq-list" aria-expanded="false">'
               '<ul class="suggest" id="hq-list" role="listbox" hidden></ul></form>') if search else ""
    mylist = (f'<a class="mylist-link" href="{up}my-list/">My list<span class="count" data-list-count hidden></span></a>'
              if MY_LIST else "")
    menu_b, menu_p = rv.menu(up)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{d}">
<link rel="icon" href="{up}assets/logo.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{up}assets/site.css?v={ver("site.css")}">
<link rel="stylesheet" href="{up}assets/price-chart.css?v={ver("price-chart.css")}">
</head>
<body data-root="{up}" {msgs}>
<a class="skip" href="#main">{E(EP["Skip link"])}</a>
<div class="topband"><div class="wrap"><span>{E(EP["Top band: coverage"])}</span><span>{E(EP["Top band: learning"])}</span></div></div>
<header class="site-h"><div class="wrap">
<a class="brand" href="{up or './'}">{LOGO}{E(EP["Site name"])}</a>
{hsearch}
<nav aria-label="Site">{mylist}<a class="wide-only" href="{up}how-it-works/">{E(EP["Nav: how it works"])}</a><a class="wide-only" href="{up}sources/">{E(EP["Nav: data sources"])}</a>{menu_b}</nav>
</div>{menu_p}</header>
<main id="main"{'' if bleed else ' class="wrap"'}>
{body}
</main>
<footer class="site-f"><div class="wrap">
<p>{E(FOOTER)}</p>
<nav aria-label="Legal"><a href="{up}terms/">{E(EP["Footer: terms"])}</a><a href="{up}privacy/">{E(EP["Footer: privacy"])}</a><a href="{up}sources/">{E(EP["Footer: data sources"])}</a><a href="{up}how-it-works/">{E(EP["Footer: how it works"])}</a></nav>
</div></footer>
<script src="{up}assets/site.js?v={ver("site.js")}" defer></script>
<script src="{up}assets/price-chart.js?v={ver("price-chart.js")}" defer></script>
{"".join(f'<script src="{up}assets/{n}?v={ver(n)}" defer></script>' for n in scripts)}
</body>
</html>
"""


def write(out: Path, rel: str, text: str) -> None:
    p = out / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def slug(ticker: str) -> str:
    return "".join(ch for ch in ticker.upper() if ch.isalnum() or ch == "-")


# -------------------------------------------------------------------- cards --
# The stock page opens with "What can move this stock" (Site Flow Map, built
# Dec 8 on Kshitij's "Build it"): the few economy, industry and company
# drivers most tied to the stock, each with which way it leans now and how
# sure we are. Each part opens in place to the full reading that used to be
# its own card, so nothing from the three cards is lost.

def wind(x) -> str:
    """A factor's pull now as a wind word (sign only)."""
    if x is None:
        return ""
    return "Tailwind" if x > 0 else "Headwind" if x < 0 else "Neutral"


def nums(strong: str, rest: str) -> str:
    """A driver's latest number (redesign, Dec 13): the figure, then what it is,
    when and from whom."""
    s = f"<strong>{E(strong)}</strong> " if strong else ""
    return f'<span class="nums">{s}{E(rest)}</span>'


def drv(name: str, label: str, text: str, confidence: str = "", num: str = "",
        shown_pill: str = "") -> str:
    """One driver line. With a latest number (num, from nums()) the line shows
    that instead of a sentence; the sentence stays behind the part's More link."""
    p = shown_pill or (pill(label) if label else "")
    t = tone(label) if label else "none"
    shown = num or f'<span class="nums">{E(text)}</span>'
    return f'<li class="drv {t}"><span class="name">{E(name)}</span>{shown}{p}</li>'


def full(kind: str, body: str) -> str:
    """The full reading behind one part, opened in place."""
    st = C["stock"]
    return (f'<details class="full"><summary><span class="see">{E(st["Read more: " + kind])}</span>'
            f'<span class="hide">{E(st["Show less"])}</span></summary>'
            f'<div class="full-body">{body}</div></details>')


def part(kind: str, title: str, source: str, lines: str, body: str, sid: str = "") -> str:
    i = f' id="{sid}"' if sid else ""
    return (f'<section class="sec part"{i} aria-labelledby="h-{kind}"><div class="ph">'
            f'<h2 id="h-{kind}">{E(title)}</h2>{source}</div>'
            f'<ul class="drvs">{lines}</ul>{full(kind, body)}</section>')


# ------------------------------------------------------ latest numbers --
# The stock page's first view shows each driver's latest official number
# (design canvas, approved Dec 13). Read once per build from data/fred/.

def fred(series: str) -> list[tuple[dt.date, float]]:
    path = FRED / f"{series}.csv"
    out = []
    for r in read_csv(path):
        try:
            out.append((dt.date.fromisoformat(r["date"]), float(r["value"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def year_change(rows: list[tuple[dt.date, float]]) -> tuple[float, dt.date] | None:
    """Percent change over 12 months for a monthly series, at its latest month."""
    if not rows:
        return None
    d, v = rows[-1]
    by = dict(rows)
    ago = d.replace(year=d.year - 1)
    back = by.get(ago)
    if back is None:
        # A month the agency never published (Oct 2025, during the shutdown):
        # use the midpoint of the months either side.
        before = by.get((ago.replace(day=1) - dt.timedelta(days=1)).replace(day=1))
        after = by.get((ago.replace(day=28) + dt.timedelta(days=4)).replace(day=1))
        back = (before + after) / 2 if before and after else None
    return ((v / back - 1) * 100, d) if back else None


def day(d: dt.date) -> str:
    return f"{d:%b} {d.day}"


def fmt_signed(x: float, nd: int = 1) -> str:
    return f"{x:+.{nd}f}".replace("-", "−")


def latest_numbers() -> dict[str, str]:
    """{economy factor: nums() html}, for the factors with data on hand."""
    ec = C["economy"]
    out = {}
    cpi = year_change(fred("CPIAUCSL"))
    if cpi:
        out["inflation"] = nums(f"{cpi[0]:.1f}%".replace("-", "−"),
                                ec["Latest: inflation"].format(when=f"{cpi[1]:%B}"))
    dollar = fred("DTWEXBGS")
    if dollar:
        d, v = dollar[-1]
        out["dollar"] = nums(f"{v:.2f}", ec["Latest: dollar"].format(when=day(d)))
    two = fred("DGS2")
    if two:
        d, v = two[-1]
        out["rates"] = nums(f"{v:.2f}%", ec["Latest: rates"].format(when=day(d)))
    sales = year_change(fred("RSAFS"))
    if sales:
        out["spending"] = nums(fmt_signed(sales[0]) + "%",
                               ec["Latest: spending"].format(when=f"{sales[1]:%B}"))
    return out


def outlook_readings() -> dict[str, dict[str, dict]]:
    """{broad group: {"Demand cycle" | "Coping with shocks": row}} for the
    scored industry readings (the ones the industry score uses)."""
    out: dict[str, dict[str, dict]] = {}
    for r in read_csv(INDUSTRY_READINGS):
        if r.get("scored") == "yes" and r.get("factor") in ("Demand cycle", "Coping with shocks"):
            for g in (r["group"], r.get("name", "")):   # code (BusEq) and name
                out.setdefault(g, {})[r["factor"]] = r
    return out


LATEST: dict[str, str] = {}
OUTLOOK: dict[str, dict[str, dict]] = {}


def score_line(score, low, high) -> str:
    return E(say("economy", "Score line", score=signed(score), low=signed(low), high=signed(high)))


def economy_detail(m: dict, group: str) -> str:
    g = sv.industry_words(group)
    lab = m["label"]
    line = (say("economy", "Detail: no reaction", group=group)
            if m.get("note") else ECON_LINES.get(lab, "").format(g=g))
    rows = "".join(f"<li><p>{E(r['text'])}.</p></li>" for r in m.get("reactions", []))
    return f"""<div class="reading">{pill(lab)}<p class="line">{E(line)}</p>
<p class="num">{score_line(m["score"], m["low"], m["high"])}</p>{ruler(m["score"], m["low"], m["high"])}
{conf(m["confidence"])}</div>
<ul class="rows">{rows}</ul>
<p class="tiny">{E(say("economy", "Detail footnote"))}</p>"""


def group_stocks(group: str) -> str:
    """How a broad group reads inside a sentence: "business equipment and tech stocks"."""
    if group in ("", "Other"):
        return say("economy", "Group fallback")
    return say("economy", "Group stocks", g=sv.industry_words(group))


def up_words(f: str) -> str:
    return C["economy"][f"{f} up"]


def gain_or_lag(exposure) -> str:
    return C["economy"]["Gain" if exposure > 0 else "Lag"]


def economy_items(macro: dict) -> list[dict]:
    """The two economy drivers the stock's group has tended to react to most."""
    return sorted((x for x in macro.values() if x["exposure"]),
                  key=lambda x: (-abs(x["effect"]), -abs(x["exposure"])))[:2]


def economy_part(m: dict, group: str, macro: dict, name: str) -> str:
    """The two economy drivers the stock's group has tended to react to most,
    with which way each pulls now, said for this stock."""
    ec = C["economy"]
    gs = group_stocks(group)
    lines = []
    for x in economy_items(macro):
        now = f"{ec[x['factor'] + ' now']} {x['move']}"
        key = ("Driver: helping" if x["effect"] > 0 else "Driver: holding back" if x["effect"] < 0
               else "Driver: no pull")
        text = ec[key].format(now=now, group_stocks=gs, Group_stocks=cap(gs), name=name,
                              gain_or_lag=gain_or_lag(x["exposure"]), up=up_words(x["factor"]))
        lines.append(drv(x["name"], wind(x["effect"]), text, x["confidence"],
                         num=LATEST.get(x["factor"], "")))
    if not lines:
        lines.append(f'<li class="drv none"><span class="nums">{E(ec["No clear reaction"].format(Group_stocks=cap(gs), name=name))}</span></li>')
    source = src(say("stock", "Official data"), OFFICIAL_ICON, "FRED and the Kenneth R. French Data Library")
    return part("economy", say("stock", "Economy heading"), source, "".join(lines), economy_detail(m, group),
                "economy")


def quarter(period: str) -> str:
    """"2026 Q2" -> "Q2 2026"."""
    bits = (period or "").split()
    return f"{bits[1]} {bits[0]}" if len(bits) == 2 and bits[1].startswith("Q") else period or ""


def outlook_pill(word: str, reading: int) -> str:
    t = "pos" if reading > 0 else "neg" if reading < 0 else "neu"
    return f'<span class="pill {t}">{E(word)}</span>', t


def outlook_part(i: dict) -> str:
    """Business outlook (replaces Industry on the redesign, Dec 13): demand
    for the company's industry and its pricing power, each with the latest
    official number. Business lines and regions come later, from the annual
    report; until then the More link says so instead of showing blanks."""
    ou = C["outlook"]
    g = i["group"]
    gw = sv.industry_words(g)
    rows = OUTLOOK.get(g, {})
    lines, notes = [], []
    for factor, key, unit_key in (("Demand cycle", "Demand", "Demand number"),
                                  ("Coping with shocks", "Pricing", "Pricing number")):
        r = rows.get(factor)
        if not r:
            continue
        try:
            reading, value = int(r["reading"]), float(r["value"])
        except (TypeError, ValueError):
            continue
        p, t = outlook_pill(ou[f"{key}: {reading}"], reading)
        figure = fmt_signed(value) + ("%" if r.get("unit") == "%" else " pts")
        lines.append(f'<li class="drv {t}"><div class="top"><span class="name">{E(ou[key + " name"])}</span>'
                     f'{p}</div>{nums(figure, ou[unit_key])}</li>')
        notes.append(ou[f"{key} source"].format(g=gw, period=quarter(r.get("latest_period", ""))))
    if not lines:
        lines.append(f'<li class="drv none"><p>{E(ou["Not scored"])}</p></li>')
    body = (f'<p class="small">{E(ou["Lines coming"])}</p>'
            + "".join(f'<p class="tiny">{E(n)}</p>' for n in notes)
            + f'<p class="tiny">{E(ou["Covers all"].format(g=gw))}</p>')
    st = C["stock"]
    source = src(st["Outlook source"], OFFICIAL_ICON, st["Outlook source tip"])
    return part("outlook", st["Industry heading"], source, "".join(lines), body)


def company_detail(c: dict, name: str, group: str, updated: str) -> str:
    co = C["company"]
    ind = sv.industry_words(group)
    if c["state"] == "scored":
        head = (f'{pill(c["label"])}<p class="line">{E(c["headline"])}</p>'
                f'<p class="num">{score_line(c["score"], c["low"], c["high"])}</p>'
                f'{ruler(c["score"], c["low"], c["high"])}'
                f'{conf(c["confidence"], c.get("confidence_short", ""))}')
        if c.get("first_look"):
            head += f'<p class="small">{E(c["first_look"])}</p>'
    else:
        head = f'<p class="line"><strong>{E(c["headline"])}</strong></p><p class="small">{E(c["line"])}</p>'
    peers = (f'<p class="tiny">{E(co["Peers line"].format(n=c["peers"], industry=ind, date=nice_date(updated)))}</p>'
             if c.get("peers") else "")
    stale = f'<p class="tiny">{E(c["stale"])}</p>' if c.get("stale") else ""
    rows = []
    for f in c["factors"]:
        fact = f' {f["fact"]}' if f.get("fact") else ""
        rows.append(f'<li title="{E(f["tip"])}"><div class="top"><span class="name">{E(f["factor"])}</span>'
                    f'{pill(f["word"])}</div><p>{E(f["line"] + fact)}</p></li>')
    rows.append(f'<li class="muted" title="{E(c["left_out_tip"])}"><p>{E(c["left_out"])}</p></li>')
    stand = [("+", f) for f in c.get("strengths", [])][:2] + [("−", f) for f in c.get("weaknesses", [])][:1]
    if len(stand) < 3:
        rest = [("+", f) for f in c.get("strengths", [])][2:] + [("−", f) for f in c.get("weaknesses", [])][1:]
        stand += rest[:3 - len(stand)]
    if stand:
        stands = "<ul>" + "".join(f"<li>{s} <strong>{E(f['factor'])}:</strong> {E(f['line'])}</li>"
                                  for s, f in stand) + "</ul>"
    else:
        stands = f"<p>{E(co['Nothing stands out'].format(name=name, industry=ind))}</p>"
    sure = ""
    if c.get("confidence"):
        level = C["labels"].get(f"{c['confidence']} confidence", c["confidence"])
        sure = (f"<p><strong>{E(co['How sure'])}</strong> "
                f"{E(co['How sure text'].format(level=level, reason=c['confidence_full'], name=name))}</p>")
    range_p = f'<p>{E(c["range_line"])}</p>' if c.get("range_line") else ""
    more = f"""<details class="more-d"><summary>{E(co["More summary"])}</summary><div class="more">
<p><strong>{E(co["What this is"])}</strong> {E(co["What this is text"].format(name=name, industry=ind))}</p>
<p><strong>{E(co["What it isn't"])}</strong> {E(co["What it isn't text"])}</p>
<div><p><strong>{E(co["What stands out"])}</strong></p>{stands}</div>
{sure}{range_p}
<p class="tiny">{E(c["left_out_tip"])}</p></div></details>"""
    return f"""<p class="kicker">{E(c["title"])}</p>
<div class="reading">{head}</div>
{peers}{stale}<p class="small">{E(c["always"])}</p>
<ul class="rows">{"".join(rows)}</ul>
{more}
<p class="disclaimer">{E(c["disclaimer"])}</p>"""


def company_text(c: dict) -> str:
    """The headline, then the filed number behind the first factor it names."""
    if c["state"] != "scored":
        return c["headline"]
    named = [f for f in c["factors"] if f.get("fact") and f["reading"] is not None
             and (f["reading"] >= 0.5 if c["label"] in ("Above peers", "Well above peers") else
                  f["reading"] <= -0.5 if c["label"] in ("Below peers", "Well below peers") else True)]
    named.sort(key=lambda f: -abs(f["reading"]))     # the factor that stands out most
    return c["headline"] + (" " + named[0]["fact"] if named else "")


def short_headline(headline: str, group: str) -> str:
    """The company headline for the first view: no trailing full stop and no
    "in <industry>" (the industry is named under the company's name)."""
    h = headline.rstrip(". ")
    words = sv.industry_words(group) if group else ""
    return h.replace(f" in {words}", "") if words else h


def company_part(c: dict, name: str, group: str, updated: str) -> str:
    co = C["company"]
    if c["state"] == "scored":
        line = drv(co["Driver name"], c["label"], company_text(c), c["confidence"],
                   num=nums("", short_headline(c["headline"], group)))
    else:
        line = (f'<li class="drv none"><div class="top"><span class="name">{E(c["headline"])}</span></div>'
                f'<p>{E(c["line"])}</p></li>')
    tip = (co["Source tip dated"].format(date=nice_date(c["latest_filing"])) if c.get("latest_filing")
           else co["Source tip"])
    source = src(say("stock", "Filed data"), FILED_ICON, tip)
    return part("company", say("stock", "Company heading"), source, line,
                company_detail(c, name, group, updated))


SURE = ("High", "Medium")      # the summary uses only readings we're at least somewhat sure of


def summary_line(v: dict, macro: dict, name: str) -> str:
    """One or two lines: what is working for and against the stock now, from the
    drivers shown below it (Medium confidence or better)."""
    sn = C["summary_names"]
    gw = sv.industry_words(v["cards"]["industry"]["group"])
    plus, minus = [], []
    for x in economy_items(macro):
        if x["confidence"] in SURE and x["effect"]:
            (plus if x["effect"] > 0 else minus).append(sn[x["factor"]])
    sec = v.get("sections")
    if sec is not None:
        r, level = secv.outlook_reading(sec.get("outlook") or {})
        if r and level in SURE:
            (plus if r > 0 else minus).append(C["sections"]["Summary outlook"])
    else:
        for f in v["cards"]["industry"].get("factors", []):
            if f["confidence"] in SURE and f["score"] and f["factor"] in sn:
                (plus if f["score"] > 0 else minus).append(sn[f["factor"]].format(group=gw))
    co = v["cards"]["company"]
    if co["state"] == "scored" and co["confidence"] in SURE and co["label"] != "In line with peers":
        (plus if "above" in co["label"].lower() else minus).append(sn["company"])

    def join(xs):
        return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + sn["Joiner"] + xs[-1]

    def verb(xs):
        return sn["Is"] if len(xs) == 1 else sn["Are"]

    st = C["stock"]
    if plus and minus:
        text = st["Summary: both"].format(plus=join(plus), plus_verb=verb(plus), minus=join(minus),
                                          minus_verb=verb(minus), name=name)
    elif plus:
        text = st["Summary: only helping"].format(plus=join(plus), plus_verb=verb(plus), name=name)
    elif minus:
        text = st["Summary: only holding back"].format(minus=join(minus), minus_verb=verb(minus), name=name)
    else:
        text = st["Summary: nothing"].format(name=name)
    return cap(text)


def peers_line(c: dict, group: str) -> str:
    """The Financials part's first line: results vs similar companies, with the peer pill."""
    S = C["sections"]
    if c["state"] == "scored":
        what = (S["Peers nums"].format(n=c["peers"], industry=sv.industry_words(group))
                if c.get("peers") and group else S["Peers nums undated"])
        return drv(S["Peers name"], c["label"], "", num=nums("", what))
    return (f'<li class="drv none"><span class="name">{E(c["headline"])}</span>'
            f'<span class="nums">{E(c["line"])}</span></li>')


def sections_parts(v: dict, name: str, group: str, updated: str) -> str:
    """Business outlook, Product strategy and Financials (design approved Dec 16)."""
    sec = v.get("sections") or {}
    co = v["cards"]["company"]
    compared = company_detail(co, name, group, updated).split("</p>", 1)[1]   # drop the old kicker
    when = co.get("latest_filing") or (sec.get("strategy") or {}).get("updated", "")
    tip = (C["sections"]["Financials tip dated"].format(date=nice_date(when)) if when
           else C["sections"]["Financials tip"])
    return (secv.financials_part(sec, peers_line(co, group), compared, tip, name, tip) + "\n"
            + secv.product_part(sec, name))


def summary_table(v: dict, name: str, macro: dict) -> str:
    """Summary (design approved Dec 17): one line on what is working for and
    against the stock, then one row per section with its reading and what it
    is based on. Product strategy and Analysts and investors carry no rating."""
    st = C["stock"]
    real_ratings = RATINGS_MODE[0] == "real" and bool(mv.ratings_rows(ANALYST_DATA.get(v["ticker"])))
    tgt = "" if mv.has_target(ANALYST_DATA.get(v["ticker"])) else " counts"
    m = v["cards"]["macro"]
    co = v["cards"]["company"]
    items = economy_items(macro)
    econ_based = (" and ".join(x["name"] for x in items) if items
                  else st["Row economy based on none"])
    econ_reading = pill(m["label"]) if items else pill("Neutral")
    fin_reading = (pill(co["label"]) if co["state"] == "scored"
                   else f'<span class="rd plain">{E(co["headline"])}</span>')
    rows = [(st["Nav: economy"], econ_reading, cap(econ_based), "FRED", "#economy"),
            (st["Nav: financials"], fin_reading, st["Row financials based on"], "SEC filings", "#financials"),
            (st["Nav: product"], f'<span class="rd plain">{E(st["Row product reading"])}</span>',
             st["Row product based on"].format(name=name), "SEC filings", "#product"),
            (st["Nav: market"], f'<span class="rd plain">{E(st["Row market reading"])}</span>',
             st["Row market based on shown" if real_ratings else "Row market based on"],
             st[f"Row market source shown{tgt}" if real_ratings else "Row market source"], "#market")]
    trs = "".join(f'<tr><td><a href="{h}">{E(a)}</a></td><td>{r}</td><td>{E(b)}</td><td class="src">{E(c)}</td></tr>'
                  for a, r, b, c, h in rows)
    return f"""<section class="sec part" id="summary" aria-labelledby="h-summary">
<div class="ph"><h2 id="h-summary">{E(st["Summary heading"])}</h2></div>
<p class="small">{E(summary_line(v, macro, name))}</p>
<div class="tblwrap"><table class="score"><thead><tr><th scope="col">{E(st["Column: area"])}</th><th scope="col">{E(st["Column: reading"])}</th><th scope="col">{E(st["Column: based on"])}</th><th scope="col" class="src">{E(st["Column: source"])}</th></tr></thead>
<tbody>{trs}</tbody></table></div>
</section>"""


def keys_panel(v: dict) -> str:
    """Key numbers beside the price chart: the latest filed figures."""
    st = C["stock"]
    f = (v.get("sections") or {}).get("financials") or {}
    co = v["cards"]["company"]
    rows = []
    ttm = f.get("ttm") or {}
    fy = None
    if not ttm.get("revenue") and (f.get("years") or []):
        # No separate last-12-months figure when the latest fiscal year just
        # ended: show that year, labelled as such.
        ttm, fy = f["years"][-1], f["years"][-1].get("fy")
    if ttm.get("revenue"):
        rows.append((st["Key revenue fy"].format(fy=fy) if fy else st["Key revenue"], secv.money(ttm["revenue"])))
    q = [x.get("revenue") for x in f.get("quarters") or []]
    if len(q) >= 8 and all(q[-8:]) and sum(q[-8:-4]) > 0:
        rows.append((st["Key growth"], secv.pct((sum(q[-4:]) / sum(q[-8:-4]) - 1) * 100)))
    if ttm.get("revenue") and ttm.get("opinc") is not None:
        rows.append((st["Key margin"], secv.pct(ttm["opinc"] / ttm["revenue"] * 100, False)))
    if ttm.get("fcf") is not None:
        rows.append((st["Key fcf fy"].format(fy=fy) if fy else st["Key fcf"], secv.money(ttm["fcf"])))
    nc = (f.get("net_cash") or [{}])[-1].get("net_cash")
    if nc is not None:
        rows.append((st["Key net cash"] if nc >= 0 else st["Key net debt"], secv.money(abs(nc))))
    sh = (f.get("shares") or [{}])[-1].get("shares")
    if sh:
        rows.append((st["Key shares"], secv.count(sh)))
    if co.get("peers"):
        rows.append((st["Key peers"], st["Key peers value"].format(n=co["peers"])))
    if not rows:
        return ""
    when = co.get("latest_filing") or ""
    cap_ = st["Keys caption"].format(date=nice_date(when)) if when else st["Keys caption undated"]
    trs = "".join(f'<tr><th scope="row">{E(a)}</th><td>{E(b)}</td></tr>' for a, b in rows)
    return f"""<aside class="a-keys panel" aria-labelledby="h-keys">
<div class="ph"><h3 id="h-keys">{E(st["Keys heading"])}</h3></div>
<table class="kv"><caption>{E(cap_)}</caption><tbody>{trs}</tbody></table>
</aside>"""


def drivers_card(v: dict, name: str, group: str, updated: str, macro: dict) -> str:
    """The stock page sections, in the order of the rethink approved Dec 30:
    Your experts and Wall Street, Business and strategy, Moonshots, Economy.
    Without the new sections data (older runs), the older parts stay."""
    i = v["cards"]["industry"]
    co = v["cards"]["company"]
    t = v["ticker"]
    analysts, sample = analysts_for(t)
    market_html = mv.market_part(MARKET_DATA.get(t), t, name, analysts, sample)
    sec = v.get("sections")
    if sec is None:
        return (economy_part(v["cards"]["macro"], v["broad_group"], macro, name) + "\n"
                + f"{outlook_part(i)}\n{company_part(co, name, group, updated)}\n" + market_html)
    inner, msrc = rv.split_market(market_html)
    compared = company_detail(co, name, group, updated).split("</p>", 1)[1]   # drop the old kicker
    when = co.get("latest_filing") or (sec.get("strategy") or {}).get("updated", "")
    tip = (C["sections"]["Financials tip dated"].format(date=nice_date(when)) if when
           else C["sections"]["Financials tip"])
    return (rv.experts_part(t, name, sec, BUILD_DAY[0], sec.get("ceo_check"), inner, msrc) + "\n"
            + rv.business_part(sec, name, PEERS.get(t), compared, tip) + "\n"
            + rv.moonshots_part(t, name, MOONSHOTS.get(t)) + "\n"
            + economy_part(v["cards"]["macro"], v["broad_group"], macro, name))


EVENT_TESTS = {"Fed decision": ["rates"], "CPI release": ["inflation"],
               "Jobs report": ["spending", "rates"]}


def lean_now(item: dict | None) -> str:
    if not item or not item["exposure"]:
        return ""
    e = item["effect"]
    cu = C["coming_up"]
    return cu["Helping now"] if e > 0 else cu["Weighing now"] if e < 0 else cu["No pull now"]


def event_lines(ev: str, name: str, group: str, macro: dict, company: dict) -> tuple[str, str]:
    """(what it tests, why it matters) for one date on one stock's page."""
    cu = C["coming_up"]
    if ev.startswith("Results"):
        lab = company["label"] if company["state"] == "scored" else ""
        shown = C["labels"].get(lab, lab)
        tests = cu["Results tests"] + (f" · {shown[0].lower() + shown[1:]}" if shown else "")
        return tests, cu["Results why"].format(name=name)
    parts, notes = [], []
    gs = group_stocks(group)
    for f in EVENT_TESTS.get(ev, []):
        item = macro.get(f)
        if not item:
            continue
        now = lean_now(item)
        parts.append(item["name"].lower() + (f" ({now})" if now else ""))
        if item["exposure"]:
            notes.append(cu["Tended to"].format(Group_stocks=cap(gs), gain_or_lag=gain_or_lag(item["exposure"]),
                                                up=up_words(f)))
        else:
            notes.append(cu["No reaction"].format(Group_stocks=cap(gs), driver=item["name"].lower()))
    tests = cu["Tests"].format(what=" and ".join(parts)) if parts else ""
    why = " ".join([cu.get(f"{ev} why", "")] + notes).strip()
    return tests, why


SHOW_DATES, MORE_DATES = 2, 4     # dates in the first view, and behind "See all dates"


def coming_up_card(row: dict | None, market: list[dict], today: dt.date, name: str = "",
                   group: str = "", macro: dict | None = None, company: dict | None = None,
                   what_if: bool = False) -> str:
    cu = C["coming_up"]
    items = []
    if row:
        for k in (1, 2, 3):
            d, ev = row.get(f"date_{k}"), row.get(f"event_{k}")
            if d and ev:
                items.append((d, ev))
    # The redesign (Dec 13) shows the next two dates and keeps the rest one
    # tap away: the company's own dates plus the market dates, soonest first.
    seen = set(items)
    for m in market:
        if m["date"] >= today.isoformat() and (m["date"], m["label"]) not in seen:
            items.append((m["date"], m["label"]))
    items = sorted(items)[:SHOW_DATES + MORE_DATES]
    if not items:
        return ""
    macro = macro or {}
    company = company or {"state": "", "label": ""}
    lis = []
    for d, ev in items:
        tests, why = event_lines(ev, name, group, macro, company)
        shown = cu["Results expected"] if ev.startswith("Results") else ev
        t = f'<span class="ev-tests">{E(tests)}</span>' if tests else ""
        tr = ""
        if what_if and ev in TRY_LINKS:
            k, label = TRY_LINKS[ev]
            tr = f'<a class="try" href="what-if/?try={k}">{E(C["what_if"][label])}</a>'
        lis.append(f'<li><details class="ev"><summary><span class="ev-top"><span class="ev-name">'
                   f'{E(shown)}</span><span class="ev-date">{E(nice_date(d))}</span></span>{t}'
                   f'</summary><p class="small">{E(why)}</p></details>{tr}</li>')
    note = (f'<p class="tiny">{E(cu["Estimate note"])}</p>'
            if any(ev.startswith("Results") for _, ev in items) else "")
    first, rest = lis[:SHOW_DATES], lis[SHOW_DATES:]
    more = (f'<details class="all-dates"><summary class="tiny"><span class="see">{E(cu["See all"])}</span>'
            f'<span class="hide">{E(cu["Show fewer"])}</span></summary>'
            f'<ul class="events">{"".join(rest)}</ul></details>') if rest else ""
    return f"""<section class="panel coming" id="coming" aria-labelledby="h-up">
<div class="ph"><h3 id="h-up">{E(cu["Heading"])}</h3>{src(say("stock", "Official data"), "", cu["Source tip"])}</div>
<ul class="events">{"".join(first)}</ul>{more}{note}
</section>"""


# Coming up dates that open What if with that change on (design approved Dec 30).
TRY_LINKS = {"Fed decision": ("rates", "Try rates"), "CPI release": ("inflation", "Try inflation")}


def what_if_card(name: str, t: str) -> str:
    """The What if card under the tiles (design approved Dec 30: "Go with
    both"): a ready-made result for the stock's checked change that swung
    most differently from usual, else quick starts and no result."""
    w = C["what_if"]
    quick = "".join(f'<a class="qchip" href="what-if/#v=basic&amp;{k}=lot">{E(w[lab])}</a>'
                    for k, lab in (("rates", "Quick rates"), ("inflation", "Quick inflation"), ("growth", "Quick growth")))
    group = WI_DATA["groups"][WI_DATA["companies"][t]["group"]]["name"]
    return wrv.card(name, READY.get(t, {}), group, C["what_if_ready"], quick)


def ready_for(t: str, name: str) -> dict:
    """Ready-made results from the very data the What if page gets."""
    data = wiv.page_data(t, name, WI_DATA["companies"][t], WI_DATA["groups"], WI_DATA["sizes"],
                         PEER_IN.get(t), WI_DATA.get("split", "2010"))
    return wir.ready(data)


def index_note(entry: dict) -> str:
    """"S&P 500 · Nasdaq-100": the indexes the company is in, from the MVP list."""
    names = [x.strip() for x in (entry.get("indexes") or "").split(";") if x.strip()]
    return C["stock"]["Index separator"].join(names)


def lead_line(v: dict) -> str:
    """The answer under the name. With the new sections, the business outlook
    (the company's own filings) stands in for the government industry data."""
    sec = v.get("sections")
    if sec is None:
        return v["answer"]["line"]
    an = C["answer"]
    co = v["cards"]["company"]
    r, level = secv.outlook_reading(sec.get("outlook") or {})
    company_score = co.get("score") if sv.reaches(co) else None
    macro_score = v["cards"]["macro"]["score"] if sv.reaches(v["cards"]["macro"]) else None
    parts = {k: x for k, x in (("company", company_score), ("macro", macro_score),
                               ("industry", r if level in SURE else None)) if x is not None}
    moving = {k: x for k, x in parts.items() if sv.sign(x) != 0}
    if not parts:
        lean = None
    elif not moving:
        lean = an["Neutral"]
    else:
        w = sum(sv.WEIGHTS[k] for k in moving)
        score = sum(sv.WEIGHTS[k] * x for k, x in moving.items()) / w
        signs = {sv.sign(x) for x in moving.values()}
        lean = (an["Favorable"] if score > 0 else an["Unfavorable"]) if len(signs) == 1 or abs(score) >= 1.0 \
            else an["Mixed"]
    if sv.reaches(co):
        who = an[co["label"]]
    else:
        who = an["Not compared"] if co.get("score") is None else an["Too little data"]
    cond = C["sections"]["Lead cond: none" if r is None else f"Lead cond: {r}"]
    if lean is None:
        return an["Line: not enough"].format(who=who, cond=cond)
    return an["Line"].format(lean=lean, who=who, cond=cond)


NAV = [("summary", "Nav: summary"), ("economy", "Nav: economy"), ("financials", "Nav: financials"),
       ("product", "Nav: product"), ("market", "Nav: market"), ("coming", "Nav: coming")]


def stock_page(v: dict, sp_name: str, updated: str, coming: str, macro: dict,
               entry: dict | None = None, what_if: bool = False) -> str:
    """The stock page (stock page rethink, design approved Dec 30): quote
    header, three tiles (Your score, Business vs peers, Wall Street), the
    What if box, the pinned stock bar shared with What if, then the price
    chart and key numbers, the sections and the coming-up dates on the side."""
    entry = entry or {}
    st = C["stock"]
    group = v["detailed_group"] if v["detailed_group"] != "(none)" else ""
    t = v["ticker"]
    title = st["Page title"].format(name=sp_name, ticker=t)
    symbol = (v.get("price") or {}).get("symbol") or ""
    price = card_html(dict(v, name=sp_name))
    low = (f'<p class="small low-conf">{E(st["Low confidence list"])}</p>'
           if entry.get("confidence") == "Low" else "")
    exchange = symbol.split(":", 1)[0] if ":" in symbol else ""
    tk = "".join(f"<span>{E(x)}</span>" for x in (exchange, group or st["No industry"], index_note(entry)) if x)
    quote = (f'<div class="px"><div class="tradingview-widget-container quote-tv" data-symbol="{E(symbol)}">'
             f'<div class="tradingview-widget-container__widget"></div></div>'
             f'<p class="via">{E(st["Quote via"])}</p></div>') if symbol else ""
    has_sections = v.get("sections") is not None
    keys = keys_panel(v) if has_sections else ""
    add = (f'<div class="addrow"><button class="btn ghost" type="button" data-add="{E(t)}" '
           f'aria-pressed="false" hidden>Add to My list</button></div>') if MY_LIST else ""
    analysts, sample = analysts_for(t)
    tiles = rv.glance(sp_name, t, PEERS.get(t), analysts, sample, mv._month, mv._total, mv.ratings_rows)
    body = f"""<div class="wrap">
<p class="crumbs"><a href="../../">{E(st["Breadcrumb home"])}</a> / <a href="../../all/">{E(st["Breadcrumb list"])}</a> / {E(sp_name)}</p>
<div class="quote"><div class="who"><h1>{E(sp_name)}</h1>
<p class="tk"><span class="chip">{E(t)}</span>{tk}</p>{add}</div>{quote}</div>{low}
<p class="late" data-updated="{E(updated)}" hidden>{E(st["Late update"].format(date=nice_date(updated)))}</p>
</div>
{tiles}
{('<div class="wrap">' + what_if_card(sp_name, t) + '</div>') if what_if else ""}
{rv.stock_bar(sp_name, t, "stock", what_if, bool(coming))}
<!-- Reserved for a possible overall stock score (future release). Build nothing here. -->
<div class="slot-overall" data-slot="overall-score" aria-hidden="true"></div>
<div class="wrap sgrid{'' if keys else ' no-keys'}">
<div class="a-chart">{price}</div>
{keys}
<div class="a-body">{drivers_card(v, sp_name, group, updated, macro)}</div>
<aside class="a-side">{coming}</aside>
</div>"""
    return page(title, body, 2, st["Page description"].format(name=sp_name), bleed=True,
                scripts=("experts.js",) if has_sections else ())


def what_if_page(t: str, name: str, symbol: str, entry: dict | None) -> str:
    """stock/<T>/what-if/: pick changes, set how hard, run (design approved Dec 30)."""
    comp = WI_DATA["companies"][t]
    data = wiv.page_data(t, name, comp, WI_DATA["groups"], WI_DATA["sizes"],
                         PEER_IN.get(t), WI_DATA.get("split", "2010"),
                         (WI_MODELS.get("companies") or {}).get(t), WI_MODELS.get("since"))
    quote = (f'<div class="px"><div class="tradingview-widget-container quote-tv" data-symbol="{E(symbol)}">'
             f'<div class="tradingview-widget-container__widget"></div></div>'
             f'<p class="via">{E(C["stock"]["Quote via"])}</p></div>') if symbol else ""
    body = wiv.page_body(data, t, WI_DATA["sizes"], quote)
    # Navigation only (design approved Dec 30): the stock's pinned bar with
    # the way back on top, the crumb names the company, and Back to the
    # stock page under the results.
    body = body.replace(f'<a href="../">{E(t)}</a> / ', f'<a href="../">{E(name)}</a> / ', 1)
    rt = C["rethink"]
    back = (f'<div class="wrap"><div class="wi-back"><p>{E(rt["Back note"])}</p>'
            f'<a class="btn ghost" href="../" data-back>&larr; {E(rt["Back link"].format(name=name))}</a></div></div>')
    body = rv.stock_bar(name, t, "whatif") + body + back
    w = C["what_if"]
    return page(w["Page title"].format(name=name, ticker=t), body, 3, w["Lede"], bleed=True,
                scripts=("what-if.js",))


# ------------------------------------------------------------- other pages --

# Well-known companies on the home page, shown A to Z, never ranked
# (Simpler Site Wireframes, Dec 3 to 4).
POPULAR = ["GOOGL", "AMZN", "AAPL", "AVGO", "META", "MSFT", "NFLX", "NVDA"]   # tech only (Dec 12)


def tile(t: str, name: str, symbol: str | None, label: str) -> str:
    """A row of the home table: the company and ticker, TradingView's mini
    chart of the past year, then the peer reading."""
    chart = (f'<div class="tradingview-widget-container mini-chart" data-symbol="{E(symbol)}" '
             'aria-hidden="true"><div class="tradingview-widget-container__widget"></div></div>'
             if symbol else "")
    p = pill(label) if label in MARK else f'<span class="rd plain">{E(C["labels"].get("Not compared", "–"))}</span>'
    return (f'<tr><td class="co"><a href="stock/{slug(t)}/">{E(name)}</a><span>{E(t)}</span></td>'
            f'<td class="spark">{chart}</td><td class="r">{p}</td></tr>')


def home_page(stocks: list[tuple[str, str, str]], tiles: list[tuple], ready: list[tuple] | None = None) -> str:
    h = C["home"]
    # Start from a what if, right under search (design approved Dec 30).
    whm = wrv.home(ready or [], C["what_if_ready"])
    EP = C["every_page"]
    n = len(stocks)
    rows = "\n".join(tile(*x) for x in tiles)
    popular = f"""<section class="pop" aria-labelledby="h-pop">
<div class="ph"><h2 id="h-pop">{E(h["Popular heading"])}</h2><span class="src">{E(h["Popular note"])}</span></div>
<div class="tblwrap"><table class="wl"><thead><tr><th scope="col">{E(h["Column: company"])}</th><th scope="col">{E(h["Column: price"])}</th><th scope="col" class="r">{E(h["Column: peers"])}</th></tr></thead>
<tbody>
{rows}
</tbody></table></div>
<p class="tiny">{E(h["Prices note"])}</p>
</section>""" if tiles else ""
    body = f"""<section class="hero"><h1>{E(h["Heading"])}</h1>
<p class="intro">{E(h["Intro"])}</p>
<form class="search big" role="search" action="all/" method="get" data-search>
<label class="vh" for="q">{E(EP["Search label"])}</label>{SEARCH_ICON}
<input id="q" name="q" type="search" autocomplete="off" spellcheck="false" placeholder="{E(h["Search placeholder"])}" aria-controls="q-list" aria-expanded="false">
<button type="submit">{E(h["Search button"])}</button>
<ul class="suggest" id="q-list" role="listbox" hidden></ul></form></section>
{whm}
{popular}
<p><a class="morelink" href="all/">{E(h["Browse link"].format(n=n))}</a></p>"""
    return page(h["Page title"], body, 0, search=False)


SHARE = """
<section class="card share" aria-labelledby="h-share"><h2 id="h-share">Check what your stocks share</h2>
<p class="small">Add the stocks you own or follow. See which things move several at once, and the dates that test them.</p>
<a class="btn" href="my-list/">Open My list</a></section>"""


def all_page(stocks: list[tuple[str, str, str]]) -> str:
    a = C["all"]
    lis = "\n".join(
        f'<li data-k="{E(sv_norm(t + " " + n))}"><a href="../stock/{slug(t)}/"><span>{E(n)}</span>'
        f'<span>{E(t)}</span></a></li>' for t, n, _ in stocks)
    body = f"""<p class="crumbs"><a href="../">{E(C["stock"]["Breadcrumb home"])}</a> / {E(a["Breadcrumb"])}</p>
<h1>{E(a["Heading"].format(n=len(stocks)))}</h1>
<div class="search"><label class="vh" for="q">{E(a["Filter label"])}</label>
<input id="q" type="search" autocomplete="off" spellcheck="false" placeholder="{E(a["Filter placeholder"])}">
<p id="q-count" class="tiny" aria-live="polite"></p></div>
<p class="tiny">{E(a["Note"])}</p>
<ul class="stock-list">
{lis}
</ul>"""
    return page(a["Page title"], body, 1)


def my_list_page() -> str:
    """My list (design approved Dec 23): up to 10 stocks, what moves them
    together and the dates coming up for them. Built in the browser from
    assets/stocks.json. The list lives in the page address (after #) and in
    this browser; nothing is sent to us."""
    body = f"""<p class="crumbs"><a href="../">Home</a> / My list</p>
<div class="lhead"><div><h1>My list</h1><p class="sub" data-list-sub>Up to 10 stocks</p></div>
<div class="acts"><button class="btn" type="button" data-open-add hidden>{PLUS_ICON}Add a stock</button>
<button class="btn ghost" type="button" data-copy-link hidden>{LINK_ICON}<span>Copy link</span></button></div></div>
<p class="tiny list-msg" data-list-msg aria-live="polite"></p>
<div class="lgrid"><div class="main" data-list-view><p class="small loading">Loading…</p></div>
<aside class="rail" data-list-rail aria-label="Coming up for your list"></aside></div>
<noscript><p class="small">My list needs JavaScript to work.</p></noscript>
<dialog class="sheet" data-add-sheet aria-labelledby="h-add"><form method="dialog" class="sheet-in">
<div class="sh-top"><h2 id="h-add">Add a stock</h2><button class="xbtn" value="close" aria-label="Close">{X_ICON}</button></div>
<div class="field"><label class="vh" for="aq">Search a company or ticker</label>{SEARCH_ICON}
<input id="aq" type="search" autocomplete="off" spellcheck="false" placeholder="Search a company or ticker"></div>
<ul class="pick" data-pick></ul>
<p class="tiny" data-pick-note></p></form></dialog>"""
    return page("My list · Invest with AI", body, 1)


def sv_norm(s: str) -> str:
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).split())


def how_page() -> str:
    h = C["how"]
    company = "".join(f"<li>{h[k]}</li>" for k in (
        "Company: what it is", "Company: what it isn't", "Company: peers", "Company: range",
        "Company: confidence", "Company: left out"))
    # The how-it-works text may hold <strong> and &amp; (from the copy file), so it isn't escaped.
    body = f"""<div class="prose"><h1>{E(h["Heading"])}</h1>
<p>{E(POSITIONING)}</p>
<h2>{E(h["What can move a stock heading"])}</h2>
<p>{h["What can move a stock"]}</p>
<h2>{E(h["Company heading"])}</h2>
<ul>{company}</ul>
<h2>{E(h["Economy heading"])}</h2>
<p>{h["Economy"]}</p>
<h2>{E(h["Industry heading"])}</h2>
<p>{h["Industry"]}</p>
<h2>{E(h["Price heading"])}</h2>
<p>{h["Price"]}</p>
{HOW_MY_LIST if MY_LIST else ""}<h2>{E(h["How often heading"])}</h2>
<p>{h["How often"]}</p>
</div>"""
    return page(h["Page title"], body, 1)


HOW_MY_LIST = """<h2>My list</h2>
<p>Add up to 10 stocks to see which economy drivers they share, which way each is pulling now, and the dates coming up for them. What if, across your list replays one change for each of your stocks and orders them by how much they swung next to their usual days, not by which is better to own. It doesn't suggest anything to buy or sell. The list is kept in your browser and in the page address, and isn't sent to us. The small price charts come from TradingView, which sees each company it draws.</p>
"""


def legal_page(key: str, updated: dt.date, sections: list[dict]) -> str:
    c = C[key]
    d = nice_date(updated.isoformat())
    lis = "".join(f"<li><strong>{E(x['Heading'])}.</strong> {E(x['Text'])}</li>" for x in sections)
    body = (f'<div class="prose"><h1>{E(c["Heading"])}</h1><p class="small">'
            f'{E(c["Last updated"].format(date=d))}</p><ul>{lis}</ul></div>')
    return page(c["Page title"], body, 1)


def terms_page() -> str:
    return legal_page("terms", LAUNCH, C["terms"]["Sections"])


def privacy_page() -> str:
    sections = list(C["privacy"]["Sections"])
    if MY_LIST:
        sections.insert(4, C["privacy"]["My list section (hidden for now)"])
    return legal_page("privacy", PRIVACY_UPDATED, sections)


def sources_page() -> str:
    c = C["sources"]
    trs = "".join(f"<tr><td>{E(r['Source'])}</td><td>{E(r['Use'])}</td><td>{E(r['Credit'])}</td></tr>"
                  for r in c["Rows"])
    body = f"""<div class="prose"><h1>{E(c["Heading"])}</h1>
<table><thead><tr><th>{E(c["Column: source"])}</th><th>{E(c["Column: use"])}</th><th>{E(c["Column: credit"])}</th></tr></thead><tbody>{trs}</tbody></table>
<p>{E(c["Not endorsed"])}</p>
<p class="small">{c["Trademark"]}</p></div>"""
    return page(c["Page title"], body, 1)


def not_found_page() -> str:
    c = C["not_found"]
    EP = C["every_page"]
    body = (f'<div class="prose"><h1>{E(c["Heading"])}</h1><p>{E(c["Text"])} '
            f'<a href="/">{E(c["Link"])}</a> {E(c["After link"])}</p>'
            f'<form class="search nf" role="search" action="/all/" method="get" data-search>'
            f'<label class="vh" for="nq">{E(EP["Search label"])}</label>{SEARCH_ICON}'
            f'<input id="nq" name="q" type="search" autocomplete="off" spellcheck="false" '
            f'placeholder="{E(C["home"]["Search placeholder"])}" aria-controls="nq-list" aria-expanded="false">'
            f'<button type="submit">{E(C["home"]["Search button"])}</button>'
            f'<ul class="suggest" id="nq-list" role="listbox" hidden></ul></form>'
            f'<p><a class="morelink" href="/all/">{E(c["All link"])}</a></p></div>')
    return page(c["Page title"], body, 0, root="/")


CSP = ("default-src 'self'; script-src 'self' https://s3.tradingview.com; "
       "style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
       "img-src 'self' data:; frame-src https://*.tradingview.com https://*.tradingview-widget.com; "
       "connect-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; "
       "object-src 'none'; upgrade-insecure-requests")
HEADERS = f"""/*
  Content-Security-Policy: {CSP}
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()
  Strict-Transport-Security: max-age=31536000
  Cross-Origin-Opener-Policy: same-origin
  X-Robots-Tag: noindex, nofollow

/assets/*
  Cache-Control: public, max-age=3600
"""


# --------------------------------------------------------------------- build --

def sgn(x) -> int:
    return 1 if x and x > 0 else -1 if x and x < 0 else 0


def next_results(row: dict | None, today: dt.date) -> str:
    """The company's next expected results date from the coming-up file, or ""."""
    for k in (1, 2, 3):
        d, ev = (row or {}).get(f"date_{k}"), (row or {}).get(f"event_{k}")
        if d and ev and ev.startswith("Results") and d >= today.isoformat():
            return d
    return ""


def stocks_json(index: dict, market: list[dict], today: dt.date, now: dict | None = None) -> str:
    """What search and My list read in the browser. Per stock: name (n),
    broad group (g), the MVP list group (p), TradingView symbol (s), company
    peer word (w), next expected results date (r) and, per economy driver,
    [has the group tended to react (sign), which way it pulls now (sign)] (e).
    Plus the next market dates and which drivers each tests, each driver's
    name, and how each stands now ("Interest rates are rising")."""
    ahead = [m for m in market if m["date"] >= today.isoformat()][:6]
    dates = [[m["date"], m["label"], EVENT_TESTS.get(m["label"], [])] for m in ahead]
    names = {"rates": "Interest rates", "inflation": "Inflation",
             "spending": "Consumer spending", "dollar": "US dollar"}
    ec = C["economy"]
    up = {f: ec[f"{f} up"] for f in names}
    w = C["what_if_ready"]
    # Words for What if, across your list (each stock's numbers are under "wi").
    wiw = {"keys": wir.CHANGES, "heading": w["List heading"], "src": w["List src"],
           "pick": w["Home chips label"], "hard": w["How hard"], "lot": w["How hard value"],
           "names": {c: w["Name " + c] for c in wir.CHANGES}, "phrases": {c: w["Phrase " + c] for c in wir.CHANGES},
           "bars": {c: w["Bar " + c] for c in wir.CHANGES}, "days": wir.DAYS,
           "swing": {"w": w["Row wider"], "c": w["Row calmer"], "a": w["Row about"]},
           "lean": {"u": w["Row up"], "d": w["Row down"], "n": w["Row none"]},
           "foot": w["List foot"]}
    return json.dumps({"drivers": names, "dates": dates, "now": now or {}, "up": up, "wiw": wiw,
                       "stocks": dict(sorted(index.items(), key=lambda kv: kv[1]["n"].lower()))},
                      separators=(",", ":"))


def latest(folder: Path, pattern: str) -> Path | None:
    files = sorted(folder.glob(pattern))
    return files[-1] if files else None


def read_csv(path: Path | None) -> list[dict]:
    if not path or not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, help="company results CSV (default: latest in raw/company_results/)")
    ap.add_argument("--coming-up", type=Path, help="coming-up CSV (default: latest in raw/upcoming/)")
    ap.add_argument("--sections", type=Path, help="sections JSON or its folder (default: latest in raw/sections/)")
    ap.add_argument("--market", type=Path, help="analysts and investors JSON or its folder (default: latest in raw/market/)")
    ap.add_argument("--analysts", type=Path, help="analyst ratings JSON or its folder (default: latest in raw/analysts/); "
                    "used only when config/site_flags.json turns analyst_ratings on")
    ap.add_argument("--flags", type=Path, default=SITE_FLAGS,
                    help="site switches file (default: config/site_flags.json; PR checks pass others)")
    ap.add_argument("--show-ratings", action="store_true",
                    help="show analyst ratings whatever site_flags.json says (PR checks on made-up data only)")
    ap.add_argument("--what-if", type=Path, help="What if JSON or its folder (default: latest in raw/what_if/); "
                    "without one, pages carry no What if")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    # The MVP list has 81 companies (82 pages: Alphabet has two share
    # classes). A few may lack recent filings in a given week.
    ap.add_argument("--min-pages", type=int, default=70)
    ap.add_argument("--min-scored", type=int, default=55)
    a = ap.parse_args()

    scores = a.scores or latest(RESULTS, "company_scores_*.csv")
    if not scores:
        raise SystemExit("No company results: run scripts/site_scores.py first.")
    rows = read_csv(scores)
    coming = {r["ticker"]: r for r in read_csv(a.coming_up or latest(UPCOMING_RAW, "coming_up_*.csv"))}
    market = read_csv(MARKET_DATES)
    sp = {r["ticker"]: r for r in read_csv(MVP_LIST)}
    LATEST.update(latest_numbers())
    OUTLOOK.update(outlook_readings())
    sec_file = latest(a.sections, "sections_*.json") if a.sections and a.sections.is_dir() else \
        a.sections or latest(SECTIONS, "sections_*.json")
    if sec_file and sec_file.exists():
        SECTION_DATA.update(json.loads(sec_file.read_text(encoding="utf-8")).get("companies", {}))
        print(f"Stock page sections from {sec_file.name}: {len(SECTION_DATA)} companies")
    else:
        print("No stock page sections file: pages keep the older Business outlook and Company parts.")
    mk_file = latest(a.market, "market_*.json") if a.market and a.market.is_dir() else \
        a.market or latest(MARKET, "market_*.json")
    if mk_file and mk_file.exists():
        MARKET_DATA.update(json.loads(mk_file.read_text(encoding="utf-8")).get("companies", {}))
        print(f"Analysts and investors from {mk_file.name}: {len(MARKET_DATA)} companies")
    else:
        print("No analysts and investors file: that section says the data isn't available this week.")
    wi_file = latest(a.what_if, "what_if_*.json") if a.what_if and a.what_if.is_dir() else \
        a.what_if or latest(WHAT_IF, "what_if_*.json")
    if wi_file and wi_file.exists():
        WI_DATA.update(json.loads(wi_file.read_text(encoding="utf-8")))
        pin_file = latest(scores.parent, "peer_inputs_*.json")
        if pin_file:
            PEER_IN.update(json.loads(pin_file.read_text(encoding="utf-8")).get("companies", {}))
        print(f"What if from {wi_file.name} (prices: {WI_DATA.get('sharadar')}); "
              f"peer inputs for {len(PEER_IN)} companies")
        mod_file = latest(wi_file.parent, "models_*.json")
        if mod_file:
            WI_MODELS.update(json.loads(mod_file.read_text(encoding="utf-8")))
            print(f"What if ways from {mod_file.name}: Similar stocks and Learning model for "
                  f"{len(WI_MODELS.get('companies', {}))} companies; test {WI_MODELS.get('test')}")
        else:
            print("No What if models file: the page offers the standard way only.")
    else:
        print("No What if file: stock pages carry no What if.")
    MOONSHOTS.update(rv.load_moonshots())
    if SECTION_DATA:
        by_t = {t: SECTION_DATA.get(t) or SECTION_DATA.get(t.replace("-", ".")) for t in sp}
        PEERS.update(rv.peer_table(by_t, sp, {t: r["name"] for t, r in sp.items()}))
        recs, _, over = rv.load_ceo()
        named, left = [], []
        for t in sp:
            n, how = rv.ceo_name(t, recs, over, (by_t.get(t) or {}).get("ceo_check"))
            (named if n else left).append(f"{t} ({how})" if not n else f"{t} {n} ({how})")
        print(f"::notice title=Chief executive names::{len(named)} named: {'; '.join(named)}%0A"
              f"{len(left)} left out: {'; '.join(left)}")
        print(f"Peer movement for {sum(1 for x in PEERS.values() if x.get('state') != 'none')} companies "
              f"({sum(1 for x in PEERS.values() if x.get('state') == 'named')} against peers named one by one)")
    flags = json.loads(a.flags.read_text(encoding="utf-8")) if a.flags.exists() else {}
    an_file = latest(a.analysts, "analysts_*.json") if a.analysts and a.analysts.is_dir() else \
        a.analysts or latest(ANALYSTS, "analysts_*.json")
    an_data = json.loads(an_file.read_text(encoding="utf-8")).get("companies", {}) \
        if an_file and an_file.exists() else {}
    preview = os.environ.get("ANALYST_PREVIEW") == "1"
    if flags.get("analyst_ratings") is True or a.show_ratings or (preview and an_data):
        # Real ratings: the switch is on, or a preview build (the private site
        # behind Cloudflare Access) has a ratings file to show.
        ANALYST_DATA.update(an_data)
        RATINGS_MODE[0] = "real"
        print(f"Analyst ratings on{' (preview)' if preview else ''}: {len(ANALYST_DATA)} companies"
              + (f" from {an_file.name}" if an_data else " (no ratings file: pages link out)"))
    elif preview or os.environ.get("ANALYST_SAMPLE") == "1":
        RATINGS_MODE[0] = "sample"
        print("Analyst ratings: labelled sample numbers (preview build, no ratings file); no real ratings shown.")
    else:
        print("Analyst ratings off: pages link out (config/site_flags.json).")
    symbols = price_symbols()
    m = Mapper()
    links: dict[tuple, dict] = {}
    today = dt.datetime.now(dt.timezone.utc).date()

    out = a.out
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    for name in ("site.css", "site.js", "price-chart.css", "price-chart.js", "what-if.js", "experts.js"):
        shutil.copy2(ASSETS / name, out / "assets" / name)
    (out / "assets" / "logo.svg").write_text(
        LOGO.replace('aria-hidden="true"', 'xmlns="http://www.w3.org/2000/svg"')
            .replace("var(--accent)", "#C99A2E"), encoding="utf-8")

    pages, scored, listed, index, tiles, now = 0, 0, [], {}, [], {}
    for c in rows:
        t = c["ticker"]
        if t not in sp:
            continue
        key = (c.get("detailed_group", ""), c.get("broad_group", ""))
        if key not in links:
            links[key] = m.link(*key)
        v = sv.build_view(c, links[key], resolve(t, c.get("exchange"), symbols))
        if SECTION_DATA:
            v["sections"] = SECTION_DATA.get(t) or SECTION_DATA.get(t.replace("-", ".")) or {}
        name = sp[t]["name"]
        updated = c.get("asof") or scores.stem.rsplit("_", 1)[-1]
        macro = {x["factor"]: x for x in links[key]["macro"]}
        co = v["cards"]["company"]
        has_wi = t in WI_DATA.get("companies", {})
        if has_wi:
            READY[t] = ready_for(t, name)
        card = coming_up_card(coming.get(t), market, today, name, v["broad_group"], macro, co, has_wi)
        write(out, f"stock/{slug(t)}/index.html", stock_page(v, name, updated, card, macro, sp[t], has_wi))
        if has_wi:
            write(out, f"stock/{slug(t)}/what-if/index.html",
                  what_if_page(t, name, (v.get("price") or {}).get("symbol") or "", sp[t]))
        listed.append((t, name, v["detailed_group"]))
        index[t] = {"n": name, "g": v["broad_group"], "p": sp[t].get("group", ""),
                    "s": (v.get("price") or {}).get("symbol") or "",
                    "w": co["label"] if co["state"] == "scored" else "",
                    "r": next_results(coming.get(t), today),
                    "e": {f: [sgn(x["exposure"]), sgn(x["effect"])] for f, x in macro.items()}}
        if READY.get(t):
            # What if, across your list (My list): each change's ready-made result.
            index[t]["wi"] = {c: wir.compact(r) for c, r in READY[t].items()}
        for f, x in macro.items():
            if x.get("move") and f not in now:
                now[f] = [f'{C["economy"][f + " now"]} {x["move"]}', x["move"]]
        if t in POPULAR:
            tiles.append((t, name, v["price"]["symbol"], index[t]["w"]))
        pages += 1
        scored += v["cards"]["company"]["state"] == "scored"
    listed.sort(key=lambda x: x[1].lower())
    tiles.sort(key=lambda x: x[1].lower())
    write(out, "index.html", home_page(listed, tiles, [(t, n, READY[t]) for t, n, _ in listed if READY.get(t)]))
    write(out, "all/index.html", all_page(listed))
    if MY_LIST:
        write(out, "my-list/index.html", my_list_page())
    write(out, "assets/stocks.json", stocks_json(index, market, today, now))
    write(out, "how-it-works/index.html", how_page())
    write(out, "terms/index.html", terms_page())
    write(out, "privacy/index.html", privacy_page())
    write(out, "sources/index.html", sources_page())
    write(out, "404.html", not_found_page())
    write(out, "robots.txt", "User-agent: *\nDisallow: /\n")  # private site: no crawling
    write(out, "_headers", HEADERS)
    print(f"{pages} stock pages ({scored} with a company score) from {scores.name} -> {out}")
    missing = sorted(set(sp) - {t for t, _, _ in listed})
    if missing:
        print(f"No page for {len(missing)} MVP list tickers: {', '.join(missing)}")
    if pages < a.min_pages or scored < a.min_scored:
        print(f"Too few pages ({pages} < {a.min_pages}) or scores ({scored} < {a.min_scored}); "
              "not publishing.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
