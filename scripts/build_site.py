"""Build the Basic site (static HTML) into dist/ for Cloudflare Pages.

Reads, all on the same runner:
- the latest company results from scripts/site_scores.py
  (raw/company_results/company_scores_<date>.csv, S&P 500 rows only);
- the economy and industry readings by group (results/stock_mapping/, via
  stock_mapping.Mapper) and the card text from scripts/stock_view.py;
- the next results date per stock, if the upcoming-dates step ran
  (raw/upcoming/coming_up_<date>.csv), and the market dates it commits
  (data/upcoming/market_dates.csv);
- TradingView symbols (data/price/price_symbols.csv) for the Price card.

Writes dist/: the home page with search, one page per S&P 500 stock, How it
works, Terms, Privacy, Data sources, a 404 page, robots.txt and _headers
(Cloudflare Pages security headers). The build stops with an error, and so
publishes nothing, when fewer than --min-pages stock pages or --min-scored
scored companies come out, so a bad data week leaves the last good site up.

    python scripts/build_site.py [--scores CSV] [--out dist] [--min-pages 400]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stock_view as sv                               # noqa: E402
from price_chart import card_html, price_symbols, resolve   # noqa: E402
from stock_mapping import Mapper                      # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "raw" / "company_results"
UPCOMING_RAW = ROOT / "raw" / "upcoming"
MARKET_DATES = ROOT / "data" / "upcoming" / "market_dates.csv"
SP500 = ROOT / "config" / "sp500.csv"
ASSETS = ROOT / "site" / "assets"
LAUNCH = dt.date(2026, 12, 4)       # "Last updated" on Terms
PRIVACY_UPDATED = dt.date(2026, 12, 8)   # price tiles on the home page
MY_LIST = False   # held back until a legal read (fast follow); the page and its text stay ready
LATE_DAYS = 9                       # the page says the update is late after this

E = html.escape
FONTS = ("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&"
         "family=Instrument+Sans:wght@500;600&family=IBM+Plex+Mono:wght@400;500&display=swap")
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

FOOTER = ("Invest with AI is an educational tool. Nothing on this site is investment, financial, "
          "tax or legal advice, or a recommendation to buy, sell or hold any security. Readings "
          "come from public data and our own models, which can be wrong, late or incomplete. Past "
          "results don't predict future returns. Do your own research, and consider talking to a "
          "licensed adviser before you invest.")
POSITIONING = ("Invest with AI helps you understand how the economy, an industry and a company's "
               "own results relate to a stock. It's for learning, not a recommendation to buy or "
               "sell anything.")

# Economy and industry card lines (legal and wording doc, Dec 2).
ECON_LINES = {
    "Strong tailwind": "The economy has been clearly helpful for {g} stocks lately.",
    "Tailwind": "The economy has been somewhat helpful for {g} stocks lately.",
    "Neutral": "The economy hasn't clearly helped or hurt {g} stocks lately.",
    "Headwind": "The economy has been somewhat difficult for {g} stocks lately.",
    "Strong headwind": "The economy has been clearly difficult for {g} stocks lately.",
}
IND_LINES = {
    "Strong tailwind": "Conditions for {g} have been clearly helpful lately.",
    "Tailwind": "Conditions for {g} have been somewhat helpful lately.",
    "Neutral": "Conditions for {g} are about normal.",
    "Headwind": "Conditions for {g} have been somewhat difficult lately.",
    "Strong headwind": "Conditions for {g} have been clearly difficult lately.",
    "Not scored": "Not scored yet for {g}.",
}
IND_FACTOR_LINES = {   # factor -> (tailwind, neutral, headwind)
    "Demand cycle": ("Demand is running strong compared with its own history.",
                     "Demand is about normal for it.",
                     "Demand is running weak compared with its own history."),
    "Capacity cycle": ("Running close to full capacity, which has tended to support prices.",
                       "Capacity use is about normal.",
                       "A lot of spare capacity, which has tended to weigh on prices."),
    "Coping with shocks": ("Passing higher costs on to customers better than usual.",
                           "Passing on costs about as usual.",
                           "Passing higher costs on less well than usual."),
}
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
    return f'<span class="pill {tone(label)}">{mark}{E(label)}</span>'


def conf(level: str, reason: str = "") -> str:
    if not level:
        return ""
    bars = f'<span class="bars c{CONF_BARS.get(level, 1)}" aria-hidden="true"><i></i><i></i><i></i></span>'
    extra = f' <span class="muted">· {E(reason)}</span>' if reason else ""
    return f'<span class="conf">{bars}{E(level)} confidence{extra}</span>'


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


def src(label: str, icon: str, tip: str = "") -> str:
    t = f' title="{E(tip)}"' if tip else ""
    return f'<span class="src"{t}>{icon}{E(label)}</span>'


def nice_date(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso or ""
    return f"{d:%b} {d.day}, {d.year}"


def page(title: str, body: str, depth: int, desc: str = "", root: str | None = None,
         search: bool = True) -> str:
    """One page. depth: how many folders below the site root (relative links);
    root: an absolute base instead ("/" for the 404 page). search: the header
    search box (the home page has its own, larger one)."""
    up = root if root is not None else "../" * depth
    d = E(desc or POSITIONING)
    hsearch = (f'<form class="hsearch" role="search" action="{up}all/" method="get" data-search>'
               '<label class="vh" for="hq">Search a company or ticker</label>'
               '<input id="hq" name="q" type="search" autocomplete="off" spellcheck="false" '
               'placeholder="Search a company or ticker" aria-controls="hq-list" aria-expanded="false">'
               '<ul class="suggest" id="hq-list" role="listbox" hidden></ul></form>') if search else ""
    mylist = (f'<a class="mylist-link" href="{up}my-list/">My list<span class="count" data-list-count hidden></span></a>'
              if MY_LIST else "")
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
<link rel="stylesheet" href="{up}assets/site.css">
<link rel="stylesheet" href="{up}assets/price-chart.css">
</head>
<body data-root="{up}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-h"><div class="wrap">
<a class="brand" href="{up or './'}">{LOGO}Invest with AI</a>
{hsearch}
<nav aria-label="Site">{mylist}<a class="wide-only" href="{up}how-it-works/">How it works</a><a class="wide-only" href="{up}sources/">Data sources</a></nav>
</div></header>
<main id="main" class="wrap">
{body}
</main>
<footer class="site-f"><div class="wrap">
<p>{E(FOOTER)}</p>
<nav aria-label="Legal"><a href="{up}terms/">Terms of use</a><a href="{up}privacy/">Privacy</a><a href="{up}sources/">Data sources</a><a href="{up}how-it-works/">How it works</a></nav>
</div></footer>
<script src="{up}assets/site.js" defer></script>
<script src="{up}assets/price-chart.js" defer></script>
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


def drv(name: str, label: str, text: str, confidence: str = "") -> str:
    p = pill(label) if label else ""
    return (f'<li class="drv"><div class="top"><span class="name">{E(name)}</span>{p}</div>'
            f'<p>{E(text)}</p>{conf(confidence)}</li>')


def full(kind: str, body: str) -> str:
    """The full reading behind one part, opened in place."""
    return (f'<details class="full"><summary><span class="see">See the full {kind} reading</span>'
            f'<span class="hide">Hide the full {kind} reading</span></summary>'
            f'<div class="full-body">{body}</div></details>')


def part(kind: str, title: str, source: str, lines: str, body: str) -> str:
    return (f'<section class="part" aria-labelledby="h-{kind}"><div class="part-h">'
            f'<h3 id="h-{kind}">{E(title)}</h3>{source}</div>'
            f'<ul class="drvs">{lines}</ul>{full(kind, body)}</section>')


def economy_detail(m: dict, group: str) -> str:
    g = sv.industry_words(group)
    lab = m["label"]
    line = (f"{group} stocks haven't reacted clearly to rates, inflation, spending or the dollar."
            if m.get("note") else ECON_LINES.get(lab, "").format(g=g))
    rows = "".join(f"<li><p>{E(r['text'])}.</p></li>" for r in m.get("reactions", []))
    return f"""<div class="reading">{pill(lab)}<p class="line">{E(line)}</p>
<p class="num">{signed(m["score"])} · range {signed(m["low"])} to {signed(m["high"])}</p>{ruler(m["score"], m["low"], m["high"])}
{conf(m["confidence"])}</div>
<ul class="rows">{rows}</ul>
<p class="tiny">Based on moves over the last 6 months. A recent tilt, not a forecast.</p>"""


SUBJECT = {"rates": "Interest rates are", "inflation": "Inflation is",
           "spending": "Consumer spending is", "dollar": "The dollar is"}


def group_stocks(group: str) -> str:
    """How a broad group reads inside a sentence: "business equipment and tech stocks"."""
    return "stocks in this group" if group in ("", "Other") else f"{sv.industry_words(group)} stocks"


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def economy_part(m: dict, group: str, macro: dict) -> str:
    """The two economy drivers the stock's group has tended to react to most,
    with which way each pulls now."""
    gs = group_stocks(group)
    items = sorted((x for x in macro.values() if x["exposure"]),
                   key=lambda x: (-abs(x["effect"]), -abs(x["exposure"])))[:2]
    lines = []
    for x in items:
        now = f"{SUBJECT[x['factor']]} {x['move']}"
        if x["effect"] > 0:
            text = f"{now}, which has tended to help {gs}."
        elif x["effect"] < 0:
            text = f"{now}, which has tended to weigh on {gs}."
        else:
            text = (f"{now}. {cap(gs)} have tended to {'gain' if x['exposure'] > 0 else 'lag'} "
                    f"when {UP[x['factor']]}.")
        lines.append(drv(x["name"], wind(x["effect"]), text, x["confidence"]))
    if not lines:
        lines.append(f'<li class="drv"><p>{E(cap(gs))} haven\'t reacted clearly to rates, '
                     'inflation, spending or the dollar.</p></li>')
    source = src("Official data", OFFICIAL_ICON, "FRED and the Kenneth R. French Data Library")
    return part("economy", "Economy", source, "".join(lines), economy_detail(m, group))


def industry_detail(i: dict) -> str:
    g = i["group"]
    lab = i["label"]
    rows = []
    for f in i.get("factors", []):
        lines = IND_FACTOR_LINES.get(f["factor"])
        s = f["score"]
        text = (lines[0] if s > 0 else lines[2] if s < 0 else lines[1]) if lines else ""
        rows.append(f'<li><div class="top"><span class="name">{E(f["factor"])}</span>'
                    f'{conf(f["confidence"])}</div><p>{E(text)}</p></li>')
    n, total = len(i.get("factors", [])), len(i.get("factors", [])) + len(i.get("not_scored", []))
    missing = ", ".join(i.get("not_scored", []))
    foot = f"{n} of {total} factors scored so far." + (f" Not scored yet: {missing}." if missing else "")
    num = (f'<p class="num">{signed(i["score"])} · range {signed(i["low"])} to {signed(i["high"])}</p>'
           + ruler(i["score"], i["low"], i["high"])) if i["score"] is not None else ""
    return f"""<div class="reading">{pill(lab)}<p class="line">{E(IND_LINES.get(lab, "").format(g=g))}</p>
{num}{conf(i["confidence"])}<p class="tiny">Read for {E(g)}.</p></div>
<ul class="rows">{"".join(rows)}</ul>
<p class="tiny">{E(foot)}</p>"""


def industry_part(i: dict) -> str:
    """Only the industry factors we score are shown as drivers."""
    lines = []
    for f in i.get("factors", []):
        texts = IND_FACTOR_LINES.get(f["factor"])
        s = f["score"]
        text = (texts[0] if s > 0 else texts[2] if s < 0 else texts[1]) if texts else ""
        lines.append(drv(f["factor"], wind(s), text, f["confidence"]))
    if not lines:
        lines.append(f'<li class="drv"><p>{E(IND_LINES["Not scored"].format(g=i["group"]))}</p></li>')
    source = src("Official data", OFFICIAL_ICON, "BEA, Census Bureau, BLS and Federal Reserve")
    return part("industry", "Industry", source, "".join(lines), industry_detail(i))


def company_detail(c: dict, name: str, group: str, updated: str) -> str:
    ind = sv.industry_words(group)
    if c["state"] == "scored":
        head = (f'{pill(c["label"])}<p class="line">{E(c["headline"])}</p>'
                f'<p class="num">{signed(c["score"])} · range {signed(c["low"])} to {signed(c["high"])}</p>'
                f'{ruler(c["score"], c["low"], c["high"])}'
                f'{conf(c["confidence"], c.get("confidence_short", ""))}')
        if c.get("first_look"):
            head += f'<p class="small">{E(c["first_look"])}</p>'
    else:
        head = f'<p class="line"><strong>{E(c["headline"])}</strong></p><p class="small">{E(c["line"])}</p>'
    peers = (f'<p class="tiny">Compared with {c["peers"]} {E(ind)} companies, sized by revenue · '
             f'updated {E(nice_date(updated))}</p>' if c.get("peers") else "")
    stale = f'<p class="tiny">{E(c["stale"])}</p>' if c.get("stale") else ""
    rows = []
    for f in c["factors"]:
        rows.append(f'<li title="{E(f["tip"])}"><div class="top"><span class="name">{E(f["factor"])}</span>'
                    f'{pill(f["word"])}</div><p>{E(f["line"])}</p></li>')
    rows.append(f'<li class="muted" title="{E(c["left_out_tip"])}"><p>{E(c["left_out"])}</p></li>')
    stand = [("+", f) for f in c.get("strengths", [])][:2] + [("−", f) for f in c.get("weaknesses", [])][:1]
    if len(stand) < 3:
        rest = [("+", f) for f in c.get("strengths", [])][2:] + [("−", f) for f in c.get("weaknesses", [])][1:]
        stand += rest[:3 - len(stand)]
    if stand:
        stands = "<ul>" + "".join(f"<li>{s} <strong>{E(f['factor'])}:</strong> {E(f['line'])}</li>"
                                  for s, f in stand) + "</ul>"
    else:
        stands = (f"<p>Nothing stands out: {E(name)} is close to its {E(ind)} peers on each "
                  "factor we score.</p>")
    sure = ""
    if c.get("confidence"):
        sure = (f"<p><strong>How sure are we:</strong> {E(c['confidence'])}. {E(c['confidence_full'])} "
                f"It compares {E(name)} with its peers; it isn't a price forecast.</p>")
    range_p = f'<p>{E(c["range_line"])}</p>' if c.get("range_line") else ""
    more = f"""<details class="more-d"><summary>More on the company score</summary><div class="more">
<p><strong>What this is:</strong> how {E(name)} compares with other {E(ind)} companies on growth, profitability and what it does with spare cash, from its SEC filings.</p>
<p><strong>What it isn't:</strong> a forecast of the share price or of returns, a rating, or a suggestion to buy or sell.</p>
<div><p><strong>What stands out</strong></p>{stands}</div>
{sure}{range_p}
<p class="tiny">{E(c["left_out_tip"])}</p></div></details>"""
    return f"""<p class="kicker">{E(c["title"])}</p>
<div class="reading">{head}</div>
{peers}{stale}<p class="small">{E(c["always"])}</p>
<ul class="rows">{"".join(rows)}</ul>
{more}
<p class="disclaimer">{E(c["disclaimer"])}</p>"""


def company_part(c: dict, name: str, group: str, updated: str) -> str:
    if c["state"] == "scored":
        line = drv("Results vs. peers", c["label"], c["headline"], c["confidence"])
    else:
        line = (f'<li class="drv"><div class="top"><span class="name">{E(c["headline"])}</span></div>'
                f'<p>{E(c["line"])}</p></li>')
    tip = f"SEC filings · {nice_date(c['latest_filing'])}" if c.get("latest_filing") else "SEC filings"
    source = src("Filed data", FILED_ICON, tip)
    return part("company", "Company", source, line, company_detail(c, name, group, updated))


def drivers_card(v: dict, name: str, group: str, updated: str, macro: dict) -> str:
    i = v["cards"]["industry"]
    n, total = len(i.get("factors", [])), len(i.get("factors", [])) + len(i.get("not_scored", []))
    return f"""<section class="card drivers" aria-labelledby="h-drivers">
<div class="card-h"><h2 id="h-drivers">What can move this stock</h2></div>
<p class="small">The few things most tied to {E(name)}, which way each leans now, and how sure we are.</p>
{economy_part(v["cards"]["macro"], v["broad_group"], macro)}
{industry_part(i)}
{company_part(v["cards"]["company"], name, group, updated)}
<p class="tiny">Only drivers we've tested are shown. Industry has {n} of {total} factors scored. None of this is a price forecast.</p>
</section>"""


# Which economy driver each market date tests, and why it matters.
EVENT_TESTS = {"Fed decision": ["rates"], "CPI release": ["inflation"],
               "Jobs report": ["spending", "rates"]}
EVENT_WHY = {
    "Fed decision": "The Fed sets short-term interest rates, so a surprise here can move rates.",
    "CPI release": "The CPI report measures inflation, which feeds where rates head next.",
    "Jobs report": "The jobs report shows hiring and pay, which feed consumer spending and where rates head next.",
}
UP = {"rates": "rates rise", "inflation": "inflation runs hot", "spending": "spending runs strong",
      "dollar": "the dollar strengthens"}


def lean_now(item: dict | None) -> str:
    if not item or not item["exposure"]:
        return ""
    e = item["effect"]
    return "helping now" if e > 0 else "weighing now" if e < 0 else "no clear pull now"


def event_lines(ev: str, name: str, group: str, macro: dict, company: dict) -> tuple[str, str]:
    """(what it tests, why it matters) for one date on one stock's page."""
    if ev.startswith("Results"):
        lab = company["label"] if company["state"] == "scored" else ""
        tests = f"Tests results vs. peers{' · ' + lab[0].lower() + lab[1:] if lab else ''}"
        why = (f"{name}'s results update the growth, profitability and cash numbers we compare "
               "with peers. The date is our estimate from past filing dates, not one "
               f"{name} has announced.")
        return tests, why
    parts, notes = [], []
    for f in EVENT_TESTS.get(ev, []):
        item = macro.get(f)
        if not item:
            continue
        now = lean_now(item)
        parts.append(item["name"].lower() + (f" ({now})" if now else ""))
        if item["exposure"]:
            notes.append(f"{cap(group_stocks(group))} have tended to "
                         f"{'gain' if item['exposure'] > 0 else 'lag'} when {UP[f]}.")
        else:
            notes.append(f"{cap(group_stocks(group))} haven't reacted clearly to "
                         f"{item['name'].lower()} in the past.")
    tests = "Tests " + " and ".join(parts) if parts else ""
    why = " ".join([EVENT_WHY.get(ev, "")] + notes).strip()
    return tests, why


def coming_up_card(row: dict | None, market: list[dict], today: dt.date, name: str = "",
                   group: str = "", macro: dict | None = None, company: dict | None = None) -> str:
    items = []
    if row:
        for k in (1, 2, 3):
            d, ev = row.get(f"date_{k}"), row.get(f"event_{k}")
            if d and ev:
                items.append((d, ev))
    if not items:
        items = [(m["date"], m["label"]) for m in market if m["date"] >= today.isoformat()][:3]
    if not items:
        return ""
    macro = macro or {}
    company = company or {"state": "", "label": ""}
    lis = []
    for d, ev in items:
        tests, why = event_lines(ev, name, group, macro, company)
        shown = "Results expected" if ev.startswith("Results") else ev
        t = f'<span class="ev-tests">{E(tests)}</span>' if tests else ""
        lis.append(f'<li><details class="ev"><summary><span class="ev-top"><span class="ev-name">'
                   f'{E(shown)}</span><span class="ev-date">{E(nice_date(d))}</span></span>{t}'
                   f'</summary><p class="small">{E(why)}</p></details></li>')
    note = ('<p class="tiny">An expected results date is our estimate from past filing dates, '
            'not a date the company has announced.</p>'
            if any(ev.startswith("Results") for _, ev in items) else "")
    return f"""<section class="card coming" aria-labelledby="h-up">
<div class="card-h"><h2 id="h-up">Coming up</h2>{src("Official data", OFFICIAL_ICON, "SEC filings, Federal Reserve and BLS calendars")}</div>
<p class="small">Each date tests one of the drivers. Tap one for why it matters.</p>
<ul class="events">{"".join(lis)}</ul>{note}
</section>"""


def stock_page(v: dict, sp_name: str, updated: str, coming: str, macro: dict) -> str:
    group = v["detailed_group"] if v["detailed_group"] != "(none)" else ""
    t = v["ticker"]
    title = f"{sp_name} ({t}): what can move it · Invest with AI"
    price = card_html(dict(v, name=sp_name))
    add = (f'<button class="btn" type="button" data-add="{E(t)}" data-name="{E(sp_name)}" hidden>Add to my list</button>'
           if MY_LIST else "")
    top = f"""<div class="who"><h1>{E(sp_name)}<small>{E(t)}</small></h1>
<p class="small">{E(group or "Industry not classified")} · S&amp;P 500</p>
<p class="lead">{E(v["answer"]["line"])}</p>
<p class="late" data-updated="{E(updated)}" hidden>Last updated {E(nice_date(updated))}. This week's update is late.</p>
{add}</div>"""
    body = f"""<p class="crumbs"><a href="../../">Home</a> / {E(t)}</p>
<div class="stock-top{' no-price' if not price else ''}">{top}{price}</div>
<!-- Reserved for a possible overall stock score (future release). Build nothing here. -->
<div class="slot-overall" data-slot="overall-score" aria-hidden="true"></div>
<div class="stock-body">{drivers_card(v, sp_name, group, updated, macro)}{coming}</div>"""
    return page(title, body, 2, f"What can move {sp_name}: the economy, its industry and how it "
                                "compares with its peers, with the dates that test each. For learning only.")


# ------------------------------------------------------------- other pages --

# Well-known companies on the home page, shown A to Z, never ranked
# (Simpler Site Wireframes, Dec 3 to 4).
POPULAR = ["GOOGL", "AMZN", "AAPL", "JPM", "META", "MSFT", "NVDA", "TSLA"]


def tile(t: str, name: str, symbol: str | None, label: str) -> str:
    chart = (f'<div class="tradingview-widget-container mini-chart" data-symbol="{E(symbol)}" '
             'aria-hidden="true"><div class="tradingview-widget-container__widget"></div></div>'
             if symbol else "")
    p = pill(label) if label in MARK else ""
    return (f'<li class="tile"><a href="stock/{slug(t)}/"><span class="t-name">{E(name)}</span>'
            f'<span class="t-tk">{E(t)}</span></a>{chart}{p}</li>')


def home_page(stocks: list[tuple[str, str, str]], tiles: list[tuple]) -> str:
    n = len(stocks)
    grid = "\n".join(tile(*x) for x in tiles)
    popular = f"""<section class="popular" aria-labelledby="h-pop">
<div class="row"><h2 id="h-pop">Popular</h2><span class="tiny">A to Z, never ranked</span></div>
<ul class="tiles">
{grid}
</ul>
<p class="tiny">Prices by TradingView, delayed.</p>
</section>""" if tiles else ""
    body = f"""<section class="hero"><h1>Understand any S&amp;P 500 stock</h1>
<form class="search big" role="search" action="all/" method="get" data-search>
<label class="vh" for="q">Search a company or ticker</label>
<input id="q" name="q" type="search" autocomplete="off" spellcheck="false" placeholder="Search a company or ticker: Apple or AAPL" aria-controls="q-list" aria-expanded="false">
<ul class="suggest" id="q-list" role="listbox" hidden></ul></form></section>
{popular}
<p><a class="more-link" href="all/">Browse all {n} companies ›</a></p>{SHARE if MY_LIST else ""}"""
    return page("Invest with AI: understand any S&P 500 stock", body, 0, search=False)


SHARE = """
<section class="card share" aria-labelledby="h-share"><h2 id="h-share">Check what your stocks share</h2>
<p class="small">Add the stocks you own or follow. See which things move several at once, and the dates that test them.</p>
<a class="btn" href="my-list/">Open My list</a></section>"""


def all_page(stocks: list[tuple[str, str, str]]) -> str:
    lis = "\n".join(
        f'<li data-k="{E(sv_norm(t + " " + n))}"><a href="../stock/{slug(t)}/"><span>{E(n)}</span>'
        f'<span>{E(t)}</span></a></li>' for t, n, _ in stocks)
    body = f"""<p class="crumbs"><a href="../">Home</a> / All companies</p>
<h1>All {len(stocks)} companies, A to Z</h1>
<div class="search"><label class="vh" for="q">Filter by name or ticker</label>
<input id="q" type="search" autocomplete="off" spellcheck="false" placeholder="Filter by name or ticker">
<p id="q-count" class="tiny" aria-live="polite"></p></div>
<p class="tiny">Listed by name, never by score.</p>
<ul class="stock-list">
{lis}
</ul>"""
    return page("All companies · Invest with AI", body, 1)


def my_list_page() -> str:
    """Built in the browser from assets/stocks.json. The list lives in the
    page address (after #) and in this browser; nothing is sent to us."""
    body = """<p class="crumbs"><a href="../">Home</a> / My list</p>
<div class="who"><h1>My list</h1><p class="small">Up to 10 stocks. See the drivers they share.</p></div>
<div class="list-bar"><ul class="chips" data-chips></ul>
<button class="chip add" type="button" data-open-add>+ Add a stock</button></div>
<div data-list-view><p class="small">Loading…</p></div>
<p class="tiny">No sign-in. The list lives in this page's address and in your browser, so the link is the list. It counts shared drivers only; it doesn't weigh, rank or suggest anything to buy or sell.</p>
<noscript><p class="small">My list needs JavaScript to work.</p></noscript>
<dialog class="sheet" data-add-sheet aria-labelledby="h-add"><form method="dialog" class="sheet-in">
<h2 id="h-add">Add a stock</h2>
<label class="vh" for="aq">Search a company or ticker</label>
<input id="aq" type="search" autocomplete="off" spellcheck="false" placeholder="Search a company or ticker">
<ul class="pick" data-pick></ul>
<button class="btn ghost" value="close">Close</button></form></dialog>"""
    return page("My list · Invest with AI", body, 1)


def sv_norm(s: str) -> str:
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).split())


def how_page() -> str:
    body = f"""<div class="prose"><h1>How it works</h1>
<p>{E(POSITIONING)}</p>
<h2>What can move a stock</h2>
<p>Each stock page opens with the few things most tied to the stock: from the economy, its industry and the company's own results compared with its peers. Each says which way it leans now and how sure we are, and opens to its full reading. They're never added into one number. The line at the top sums them up in words, using only readings we're at least fairly sure of (Medium confidence or better).</p>
<h2>Company vs. peers</h2>
<ul>
<li><strong>What it is:</strong> how a company compares with others in its detailed industry group on three factors: growth, profitability and capital use (what it does with spare cash). The score runs from −3 to +3, and the peer word says where it sits, from Well below peers to Well above peers.</li>
<li><strong>What it isn't:</strong> a forecast of the share price or of returns, a rating, or a suggestion to buy or sell.</li>
<li><strong>Peers:</strong> every US-listed company in the same detailed group that files with the SEC, sized by revenue; the smallest fifth by revenue isn't used as a peer. The site shows S&amp;P 500 companies only.</li>
<li><strong>The range:</strong> where the score lands if each factor uses its weakest or strongest measure. A wide range means the measures disagree.</li>
<li><strong>Confidence:</strong> how much to lean on a reading, from three checks: complete and recent filings, enough peers, and how well this kind of comparison has held up in past data for the industry.</li>
<li><strong>Not in the Basic score yet:</strong> balance sheet, earnings surprise and owner signals.</li>
</ul>
<h2>Economy</h2>
<p>How the company's group of stocks has tended to react to interest rates, inflation, consumer spending and the US dollar, combined with which way each has moved over the last 6 months. A recent tilt, not a forecast.</p>
<h2>Industry</h2>
<p>Conditions for the company's broad industry group (one of 12) compared with that group's own history: demand, capacity use and how well it passes on higher costs. Competition, regulation and technology aren't scored yet.</p>
<h2>Price and dates</h2>
<p>The price chart is TradingView's, with delayed quotes, and sits beside the readings, not inside them. Coming up lists the next results date we expect from past filing dates, and the next Fed decision, inflation report and jobs report, and says which driver each one tests.</p>
{HOW_MY_LIST if MY_LIST else ""}<h2>How often</h2>
<p>Updated every Saturday from SEC filings and official economic data. No screen states a past return figure.</p>
</div>"""
    return page("How it works · Invest with AI", body, 1)


HOW_MY_LIST = """<h2>My list</h2>
<p>Add up to 10 stocks to see which economy drivers they share and which dates test several of them at once. It counts shared drivers only. It doesn't weigh, rank or suggest anything. The list is kept in your browser and in the page address, and isn't sent to us.</p>
"""


def terms_page() -> str:
    d = nice_date(LAUNCH.isoformat())
    items = [
        ("Who we are", "Invest with AI (\"we\", \"us\") is an independent educational project. By using this site you agree to these terms. If you don't agree, please don't use it."),
        ("What the site does", "The site shows how a company compares with others in its industry, and how its industry has tended to react to the economy, using public data and our own models. It's provided for education and general information only."),
        ("Not advice", "We are not a registered investment adviser or broker-dealer. Nothing on the site is personalized to you, and nothing is a recommendation or an offer to buy or sell any security. We don't know your finances, goals or risk tolerance. Any decision you make is yours."),
        ("No guarantee", "Scores, ranges and confidence levels are estimates. Data can be wrong, delayed, revised or missing, and our models can be wrong. The site is provided \"as is\" and \"as available\", without warranties of any kind, to the fullest extent the law allows."),
        ("Third-party data", "Some data and the price chart come from other providers (see Data sources). They belong to those providers and are shown under their terms. We can't guarantee them."),
        ("Fair use of the site", "Don't copy, scrape, resell or redistribute the site's data or scores in bulk, don't try to break or overload the site, and don't present our readings as your own advice to others."),
        ("Our content", "The site's text, design, scores and code are ours or our licensors'. You may share links and short quotes with credit."),
        ("Limit of liability", "To the fullest extent the law allows, we aren't liable for any loss from using the site or relying on it, including investment losses."),
        ("Changes", "We may change the site or these terms. The date at the top shows the latest version. Continuing to use the site means you accept the changes."),
        ("Age", "The site is meant for people 18 and over."),
    ]
    lis = "".join(f"<li><strong>{E(h)}.</strong> {E(t)}</li>" for h, t in items)
    body = f'<div class="prose"><h1>Terms of use</h1><p class="small">Last updated {d}</p><ul>{lis}</ul></div>'
    return page("Terms of use · Invest with AI", body, 1)


def privacy_page() -> str:
    d = nice_date(PRIVACY_UPDATED.isoformat())
    items = [
        ("The short version", "Basic has no accounts and no sign-in. We don't ask for your name or email, we don't use analytics or advertising trackers, and we don't sell personal information."),
        ("Hosting", "The site is hosted on Cloudflare Pages. Cloudflare keeps short-lived server logs, including IP addresses, to run and protect the site, under its own privacy policy."),
        ("Price charts and fonts", "The home page and each stock page load prices and charts from TradingView, and every page loads fonts from Google Fonts. Your browser contacts those companies directly, so they receive your IP address and may set cookies, under their own privacy policies."),
        ("Searches", "Searching for a stock happens in your browser. Nothing you type is sent to us."),
        *([("My list", "The stocks you add to My list are kept in your browser's local storage and in the page address after the # sign, which browsers don't send to websites. They aren't sent to us. Removing them, or clearing this site's data in your browser, deletes them.")] if MY_LIST else []),
        ("What we don't do", "No advertising trackers, no selling or sharing personal information for advertising, no profiles of individual visitors."),
        ("Children", "The site isn't meant for children under 13, and we don't knowingly collect their information."),
        ("Your choices", "We hold no personal information tied to you, so there is nothing to look up, download or delete."),
        ("Changes", "We'll update the date above when this policy changes."),
    ]
    lis = "".join(f"<li><strong>{E(h)}.</strong> {E(t)}</li>" for h, t in items)
    body = f'<div class="prose"><h1>Privacy</h1><p class="small">Last updated {d}</p><ul>{lis}</ul></div>'
    return page("Privacy · Invest with AI", body, 1)


def sources_page() -> str:
    rows = [
        ("SEC EDGAR", "Company financials, filing dates and industry codes; the company list",
         "Company filings from the U.S. Securities and Exchange Commission's EDGAR system."),
        ("FRED", "Interest rates, inflation, retail sales, the dollar",
         "Source: FRED, Federal Reserve Bank of St. Louis."),
        ("Kenneth R. French Data Library", "Industry groups and industry returns for the economy readings",
         "Industry definitions and returns from the Kenneth R. French Data Library, Dartmouth."),
        ("BEA, Census Bureau, BLS, Federal Reserve (G.17)", "Industry demand, factory orders, producer prices, capacity use; release calendars",
         "U.S. government data from the Bureau of Economic Analysis, Census Bureau, Bureau of Labor Statistics and Federal Reserve Board."),
        ("Wikipedia", "Which companies are in the S&P 500",
         "List of S&P 500 companies, Wikipedia, used under CC BY-SA 4.0."),
        ("TradingView", "The price chart on each stock page", "Price charts by TradingView, with delayed quotes."),
    ]
    trs = "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td><td>{E(c)}</td></tr>" for a, b, c in rows)
    body = f"""<div class="prose"><h1>Data sources</h1>
<table><thead><tr><th>Source</th><th>What we use it for</th><th>Credit</th></tr></thead><tbody>{trs}</tbody></table>
<p>These providers don't endorse Invest with AI. Their data may be delayed, revised or wrong, and how we use it is our own.</p>
<p class="small">S&amp;P 500 is a trademark of S&amp;P Dow Jones Indices LLC. Invest with AI isn't affiliated with or endorsed by S&amp;P Dow Jones Indices.</p></div>"""
    return page("Data sources · Invest with AI", body, 1)


def not_found_page() -> str:
    body = ('<div class="prose"><h1>Page not found</h1><p>That page isn\'t here. '
            '<a href="/">Find a stock</a> from the home page.</p></div>')
    return page("Page not found · Invest with AI", body, 0, root="/")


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

/assets/*
  Cache-Control: public, max-age=3600
"""


# --------------------------------------------------------------------- build --

def sgn(x) -> int:
    return 1 if x and x > 0 else -1 if x and x < 0 else 0


def stocks_json(index: dict, market: list[dict], today: dt.date) -> str:
    """What search and My list read in the browser: name, broad group,
    company peer word and, per economy driver, [has the group tended to
    react (sign), which way it pulls now (sign)]. Plus the next market dates
    and which drivers each tests."""
    ahead = [m for m in market if m["date"] >= today.isoformat()][:6]
    dates = [[m["date"], m["label"], EVENT_TESTS.get(m["label"], [])] for m in ahead]
    names = {"rates": "Interest rates", "inflation": "Inflation",
             "spending": "Consumer spending", "dollar": "The US dollar"}
    return json.dumps({"drivers": names, "dates": dates,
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
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    ap.add_argument("--min-pages", type=int, default=400)
    ap.add_argument("--min-scored", type=int, default=300)
    a = ap.parse_args()

    scores = a.scores or latest(RESULTS, "company_scores_*.csv")
    if not scores:
        raise SystemExit("No company results: run scripts/site_scores.py first.")
    rows = read_csv(scores)
    coming = {r["ticker"]: r for r in read_csv(a.coming_up or latest(UPCOMING_RAW, "coming_up_*.csv"))}
    market = read_csv(MARKET_DATES)
    sp = {r["ticker"]: r for r in read_csv(SP500)}
    symbols = price_symbols()
    m = Mapper()
    links: dict[tuple, dict] = {}
    today = dt.datetime.now(dt.timezone.utc).date()

    out = a.out
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    for name in ("site.css", "site.js", "price-chart.css", "price-chart.js"):
        shutil.copy2(ASSETS / name, out / "assets" / name)
    (out / "assets" / "logo.svg").write_text(
        LOGO.replace('aria-hidden="true"', 'xmlns="http://www.w3.org/2000/svg"')
            .replace("var(--accent)", "#C99A2E"), encoding="utf-8")

    pages, scored, listed, index, tiles = 0, 0, [], {}, []
    for c in rows:
        t = c["ticker"]
        if t not in sp:
            continue
        key = (c.get("detailed_group", ""), c.get("broad_group", ""))
        if key not in links:
            links[key] = m.link(*key)
        v = sv.build_view(c, links[key], resolve(t, c.get("exchange"), symbols))
        name = sp[t]["name"]
        updated = c.get("asof") or scores.stem.rsplit("_", 1)[-1]
        macro = {x["factor"]: x for x in links[key]["macro"]}
        co = v["cards"]["company"]
        card = coming_up_card(coming.get(t), market, today, name, v["broad_group"], macro, co)
        write(out, f"stock/{slug(t)}/index.html", stock_page(v, name, updated, card, macro))
        listed.append((t, name, v["detailed_group"]))
        index[t] = {"n": name, "g": v["broad_group"],
                    "w": co["label"] if co["state"] == "scored" else "",
                    "e": {f: [sgn(x["exposure"]), sgn(x["effect"])] for f, x in macro.items()}}
        if t in POPULAR:
            tiles.append((t, name, v["price"]["symbol"], index[t]["w"]))
        pages += 1
        scored += v["cards"]["company"]["state"] == "scored"
    listed.sort(key=lambda x: x[1].lower())
    tiles.sort(key=lambda x: x[1].lower())
    write(out, "index.html", home_page(listed, tiles))
    write(out, "all/index.html", all_page(listed))
    if MY_LIST:
        write(out, "my-list/index.html", my_list_page())
    write(out, "assets/stocks.json", stocks_json(index, market, today))
    write(out, "how-it-works/index.html", how_page())
    write(out, "terms/index.html", terms_page())
    write(out, "privacy/index.html", privacy_page())
    write(out, "sources/index.html", sources_page())
    write(out, "404.html", not_found_page())
    write(out, "robots.txt", "User-agent: *\nAllow: /\n")
    write(out, "_headers", HEADERS)
    print(f"{pages} stock pages ({scored} with a company score) from {scores.name} -> {out}")
    missing = sorted(set(sp) - {t for t, _, _ in listed})
    if missing:
        print(f"No page for {len(missing)} S&P 500 tickers: {', '.join(missing[:40])}"
              + (" ..." if len(missing) > 40 else ""))
    if pages < a.min_pages or scored < a.min_scored:
        print(f"Too few pages ({pages} < {a.min_pages}) or scores ({scored} < {a.min_scored}); "
              "not publishing.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
