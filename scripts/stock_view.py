"""Stock view: turn the pillars into the Stock overview's answer line and its
macro, industry and company cards (tracker, Basic launch task "Stock view").

The view logic is kept apart from where the data comes from:

  build_view(company, link)   pure: one company's row + its group link -> view
  company_rows(path)          adapter: reads a company results CSV (any source
                              that writes the company_scores columns)
  Mapper().link(...)          scripts/stock_mapping.py: macro and industry
                              readings for the company's groups

So a buyer-owned data account, or a different company source, only needs to
produce the same company columns; nothing here changes.

Pillar scores, all -3..+3:
  Macro     3 x sum(exposure x reading) / sum(|exposure|) over the four factors
            (0 when the group has no clear reaction to any of them)
  Industry  3 x sum(score) / sum(exposure) over the scored industry factors
            (the industry run's score is already exposure x reading)
  Company   the company run's score against its peers, as it is

Confidence of a pillar: the lowest confidence among its heaviest factors
(the company run's rule). Ranges: the sum of the factor ranges, same scaling.

Answer line (default, open to change): only pillars at Medium confidence or
better reach it; Low ones stay on their cards. Lean: only pillars that
reach it and point one way (at least 0.5 either side) count, so steady ones
don't pull it toward zero. All one way: "The readings lean favorable" or
"... unfavorable". Both ways: their average decides when it is at least 1
either side, otherwise "Mixed readings". None either way: "Neutral readings".
User-facing text calls the macro pillar "economy" (the wording doc).

Events: the fourth pillar is the "Upcoming dates" task, not built yet. The
view has an empty slot for it.

Price: each view carries the stock's TradingView symbol ("NASDAQ:NVDA") for
the Price card (scripts/price_chart.py). The company row's own exchange is
used when it has one, then SEC's list in data/price/. No prices are stored.

On the runner (company results stay off the public repo):
  python scripts/stock_view.py
    reads  raw/company_results/company_scores_<latest>.csv
    writes raw/stock_view/stock_view_<date>.csv and .jsonl   (per company)
           data/company/stock_view/VIEW_CHECK.md, view_summary.csv
                                                    (counts only, committed)
Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stock_mapping import BROAD_NAMES, Mapper  # noqa: E402
from price_chart import price_symbols, resolve  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COMPANY_RESULTS = ROOT / "raw" / "company_results"
RAW_OUT = ROOT / "raw" / "stock_view"
CHECK_OUT = ROOT / "data" / "company" / "stock_view"

CONF = ["Low", "Medium", "High"]
ANSWER_MIN_CONFIDENCE = "Medium"          # Low pillars stay on their cards
SHOWN = {"macro": "economy", "industry": "industry"}   # pillar names in user-facing text
WEIGHTS = {"company": 1.0, "macro": 1.0, "industry": 1.0}

COMPANY_FACTORS = {"growth": "Growth", "profitability": "Profitability",
                   "balance": "Balance sheet", "capital": "Capital use",
                   "surprise": "Earnings surprise", "owner": "Owner signals"}
# Company card (ux wording of Dec 3, Kshitij's call "Yes, peer comparison"):
# a comparison with industry peers that makes no claim to predict returns.
PEER_BANDS = [(2.25, "Well above peers"), (0.75, "Above peers"), (-0.75, "In line with peers"),
              (-2.25, "Below peers"), (-99, "Well below peers")]
# Basic scores three factors from SEC filings; the rest stay on the card,
# muted, as "Not in the Basic score yet".
BASIC_FACTORS = ["growth", "profitability", "capital"]
LEFT_OUT = ["balance", "surprise", "owner"]
MIN_FACTORS = 2                 # fewer scored factors: no overall reading
MIN_PEERS = 10                  # fewer peers in the group: not compared
STALE_FILING_DAYS = 120         # older newest filing: say newer results aren't in
FILED_DAYS = 200                # company_measures.STALE_DAYS: older filings count as missing
# Headline: the peer word's opening, then only the factors whose own rows
# point the same way (the overall score weighs factors by industry, so an
# "Above peers" company can be in line on growth or not scored on it).
HEADLINES = {
    "Well above peers": "Near the top of its {industry} peers on {factors}.",
    "Above peers": "Ahead of most of its {industry} peers on {factors}.",
    "Below peers": "Behind most of its {industry} peers on {factors}.",
    "Well below peers": "Near the bottom of its {industry} peers on {factors}.",
}
IN_LINE_MIXED = ("About average for its {industry} peers. Its strengths and weaknesses "
                 "roughly balance.")
IN_LINE_PLAIN = "About average for its {industry} peers overall."
HEADLINE_WORDS = {"growth": "growth", "profitability": "profitability", "capital": "cash use"}
FACTOR_LINES = {   # factor -> (above, in line, below)
    "growth": ("Growing faster than most {industry} peers.",
               "Growing at about the pace of its {industry} peers.",
               "Growing more slowly than most {industry} peers."),
    "profitability": ("Keeps more of each sale as profit than most {industry} peers.",
                      "Keeps about as much of each sale as profit as its {industry} peers.",
                      "Keeps less of each sale as profit than most {industry} peers."),
    "capital": ("Generates more cash than most {industry} peers, and returns some of it "
                "to shareholders.",
                "Returns about as much cash as its {industry} peers.",
                "Returns less cash than most {industry} peers, or its share count is growing."),
}
FACTOR_TIPS = {
    "growth": "How fast sales are growing, and whether that is speeding up.",
    "profitability": "How much of each sale it keeps as profit, and how steady that has been.",
    "capital": "What it does with spare cash: dividends, buying back shares, or issuing new ones.",
}
# A factor reading (-1, -0.5, 0, 0.5, 1) as a peer word.
FACTOR_WORDS = {1.0: "Well above peers", 0.5: "Above peers", 0.0: "In line with peers",
                -0.5: "Below peers", -1.0: "Well below peers"}
CONF_REASONS = {
    "High": ("All three checks pass",
             "All three of our checks pass: the filings are complete and recent, there are "
             "enough peers to compare with, and this kind of comparison has been consistent "
             "in past data for this industry."),
    "Medium": ("Two of three checks pass",
               "Two of our three checks pass. Treat it as a guide, not a settled result."),
    "Low": ("One check or none passes",
            "One check passes, or none. Treat it as a first look."),
}
LEFT_OUT_LINE = "Not in the Basic score yet: Balance sheet, Earnings surprise, Owner signals."
LEFT_OUT_TIP = ("Balance sheet is being rebuilt from SEC filings. Earnings surprise needs price "
                "data, which Basic doesn't use yet. Owner signals are under review. None of "
                "them counts toward the reading above.")
RANGE_LINE = ("The range shows where the score lands if each factor uses its weakest or "
              "strongest measure. A wide range means the measures disagree.")
UP_WORDS = {"rates": "rises", "inflation": "runs hot", "spending": "runs strong",
            "dollar": "strengthens"}
WIND_BANDS = [(1.5, "Strong tailwind"), (0.5, "Tailwind"), (-0.5, "Neutral"),
              (-1.5, "Headwind"), (-99, "Strong headwind")]


# ------------------------------------------------------------------- helpers --

def num(x) -> float | None:
    if x is None or x == "":
        return None
    return float(x)


def clamp(x: float) -> float:
    return max(-3.0, min(3.0, x))


def label(score: float, bands) -> str:
    for cut, name in bands:
        if score >= cut:
            return name
    return bands[-1][1]


def sign(score: float) -> int:
    return 1 if score >= 0.5 else -1 if score <= -0.5 else 0


def lowest(confs: list[str]) -> str:
    return min(confs, key=CONF.index) if confs else "Low"


def reaches(p: dict) -> bool:
    return (p["score"] is not None and p["confidence"] in CONF
            and CONF.index(p["confidence"]) >= CONF.index(ANSWER_MIN_CONFIDENCE))


# ------------------------------------------------------------------- pillars --

def macro_pillar(link: dict) -> dict:
    items = [m for m in link["macro"] if m["exposure"] != 0]
    if not items:
        return {"pillar": "macro", "score": 0.0, "low": 0.0, "high": 0.0,
                "confidence": "Low", "label": "Neutral",
                "reactions": [], "note": "no clear reaction to rates, inflation, "
                                         "spending or the dollar"}
    total = sum(abs(m["exposure"]) for m in items)
    score = clamp(3 * sum(m["effect"] for m in items) / total)
    low = clamp(3 * sum(m["effect_low"] for m in items) / total)
    high = clamp(3 * sum(m["effect_high"] for m in items) / total)
    top = max(abs(m["exposure"]) for m in items)
    conf = lowest([m["confidence"] for m in items if abs(m["exposure"]) == top])
    order = sorted(items, key=lambda m: (-abs(m["effect"]), -abs(m["exposure"])))
    reactions = []
    for m in order[:2]:
        if m["effect"] < 0:
            now = f"{m['move']}, which hurts this group"
        elif m["effect"] > 0:
            now = f"{m['move']}, which helps this group"
        else:
            now = f"{m['move']} now; this group {'gains' if m['exposure'] > 0 else 'lags'} " \
                  f"when it {UP_WORDS[m['factor']]}"
        reactions.append({"factor": m["name"], "exposure": m["exposure"],
                          "effect": m["effect"], "range": [m["effect_low"], m["effect_high"]],
                          "confidence": m["confidence"], "text": f"{m['name']}: {now}"})
    return {"pillar": "macro", "score": score, "low": low, "high": high, "confidence": conf,
            "label": label(score, WIND_BANDS), "reactions": reactions, "note": ""}


def industry_pillar(link: dict) -> dict:
    scored = [i for i in link["industry"] if i["scored"] and i["exposure"] > 0]
    missing = [i["factor"] for i in link["industry"] if not i["scored"]]
    group = link["broad_name"]
    if not scored:
        return {"pillar": "industry", "score": None, "low": None, "high": None,
                "confidence": "", "label": "Not scored", "group": group,
                "factors": [], "not_scored": missing}
    total = sum(i["exposure"] for i in scored)
    score = clamp(3 * sum(i["score"] for i in scored) / total)
    low = clamp(3 * sum(i["score_low"] for i in scored) / total)
    high = clamp(3 * sum(i["score_high"] for i in scored) / total)
    top = max(i["exposure"] for i in scored)
    conf = lowest([i["confidence"] for i in scored if i["exposure"] == top])
    factors = [{"factor": i["factor"], "score": i["score"],
                "range": [i["score_low"], i["score_high"]], "confidence": i["confidence"]}
               for i in sorted(scored, key=lambda i: (-abs(i["score"]), -i["exposure"]))]
    return {"pillar": "industry", "score": score, "low": low, "high": high,
            "confidence": conf, "label": label(score, WIND_BANDS), "group": group,
            "factors": factors, "not_scored": missing}


def industry_words(name: str) -> str:
    """A group name as it reads inside a sentence ("Food products" -> "food products")."""
    if not name or name == "(none)":
        return "industry"
    return name[0].lower() + name[1:] if not name[:2].isupper() else name


def factor_word(r: float) -> str:
    return FACTOR_WORDS.get(round(r * 2) / 2, "In line with peers")


def and_list(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def headline(lab: str, factors: list[dict], ind: str) -> str:
    """The card's headline line, built from the factor readings the card
    shows: it names only factors that point the same way as the peer word."""
    ups = [f for f in factors if f["reading"] is not None and f["reading"] >= 0.5]
    downs = [f for f in factors if f["reading"] is not None and f["reading"] <= -0.5]
    if lab == "In line with peers":
        return (IN_LINE_MIXED if ups and downs else IN_LINE_PLAIN).format(industry=ind)
    named = {f["key"] for f in (ups if lab in ("Above peers", "Well above peers") else downs)}
    order = [f for f in BASIC_FACTORS if f in named]
    if not order:      # can't happen with readings in half steps; no factor to name
        return f"{lab} overall, compared with its {ind} peers."
    return HEADLINES[lab].format(industry=ind,
                                 factors=and_list([HEADLINE_WORDS[f] for f in order]))


def company_pillar(c: dict, group_name: str = "") -> dict:
    """The Company vs. peers card. Basic scores growth, profitability and
    capital use only; balance sheet, earnings surprise and owner signals are
    listed as not in the Basic score yet."""
    score = num(c.get("score"))
    name = c.get("name") or c.get("ticker") or "This company"
    ind = industry_words(group_name)
    peers = num(c.get("peers_in_group"))
    lf = c.get("latest_filing") or ""
    asof = c.get("asof") or ""
    age = None
    if lf and asof:
        try:
            age = (dt.date.fromisoformat(asof) - dt.date.fromisoformat(lf)).days
        except ValueError:
            pass
    # A factor can go unscored with a recent filing (a number the filings
    # don't give, or too few peers that report it), so the "hasn't filed"
    # line is only for companies whose newest filing really is that old.
    unscored_line = (f"{name} hasn't filed the numbers this factor needs in the last "
                     f"{FILED_DAYS} days." if age is None or age > FILED_DAYS else
                     f"{name}'s recent filings don't give us enough to compare this "
                     "factor with peers yet.")
    strengths, weaknesses, missing, factors = [], [], [], []
    for f in BASIC_FACTORS:
        r = num(c.get(f"{f}_reading"))
        title = COMPANY_FACTORS[f]
        if r is None:
            missing.append(title)
            factors.append({"key": f, "factor": title, "reading": None, "word": "Not scored yet",
                            "line": unscored_line, "tip": FACTOR_TIPS[f], "confidence": ""})
            continue
        word = factor_word(r)
        above, inline, below = FACTOR_LINES[f]
        line = (above if r >= 0.5 else below if r <= -0.5 else inline).format(industry=ind)
        conf = c.get(f"{f}_confidence", "")
        item = {"key": f, "factor": title, "reading": r, "word": word, "line": line,
                "tip": FACTOR_TIPS[f], "percentile": num(c.get(f"{f}_pct")),
                "confidence": conf}
        factors.append(item)
        if conf == "Low":                   # What stands out leaves Low ones out
            continue
        if r >= 0.5:
            strengths.append(item)
        elif r <= -0.5:
            weaknesses.append(item)
    strengths.sort(key=lambda i: -(i["percentile"] or 0))
    weaknesses.sort(key=lambda i: i["percentile"] or 100)
    scored = [x for x in factors if x["reading"] is not None]
    # Strongest first, then factors not scored.
    factors = sorted(scored, key=lambda x: -x["reading"]) + \
        [x for x in factors if x["reading"] is None]
    have = len(scored)
    base = {"pillar": "company", "title": "Company vs. peers", "factors": factors,
            "strengths": strengths, "weaknesses": weaknesses, "not_scored": missing,
            "left_out": LEFT_OUT_LINE, "left_out_tip": LEFT_OUT_TIP,
            "peers": int(peers) if peers is not None else None,
            "always": f"This compares {name} with its {ind} peers. It doesn't predict "
                      "the share price or future returns.",
            "disclaimer": f"For learning only. This compares {name} with its peers; it "
                          "isn't a forecast or a recommendation to buy or sell.",
            "latest_filing": c.get("latest_filing") or "", "stale": ""}
    if age is not None and age > STALE_FILING_DAYS:
        base["stale"] = f"Based on filings up to {lf}. Newer results aren't in yet."
    empty = dict(base, score=None, low=None, high=None, confidence="")
    if lf and peers is not None and peers < MIN_PEERS:
        return dict(empty, label="Not scored", state="few_peers", headline="Not compared yet.",
                    line=f"Too few {ind} companies file comparable numbers for a fair "
                         "comparison.")
    if score is None and have == 0 and not lf:
        return dict(empty, label="Not scored", state="no_filings",
                    headline=f"No company reading for {name}.",
                    line="It doesn't file the reports we compare with, so we can't place "
                         "it against peers.")
    if have < MIN_FACTORS or score is None:
        return dict(empty, label="Not scored", state="few_factors",
                    headline="Not enough to compare yet.",
                    line=f"We could score {have} of 3 factors for {name}, so we don't give "
                         "an overall reading. Scored factors are below.")
    lab = label(score, PEER_BANDS)
    conf = c.get("confidence") or "Low"
    short, full = CONF_REASONS.get(conf, CONF_REASONS["Low"])
    return dict(base, score=score, low=num(c.get("score_low")), high=num(c.get("score_high")),
                confidence=conf, confidence_short=short, confidence_full=full,
                label=lab, state="scored", headline=headline(lab, factors, ind),
                line="", range_line=RANGE_LINE,
                first_look="Treat it as a first look." if conf == "Low" else "")


# ---------------------------------------------------------------- answer line --

def conditions(macro: dict, industry: dict) -> str:
    parts = {k: p for k, p in (("macro", macro), ("industry", industry)) if reaches(p)}
    if not parts:
        return "economy and industry conditions too uncertain to call"
    words = {k: ("tailwind" if sign(p["score"]) > 0 else "headwind" if sign(p["score"]) < 0
                 else "steady") for k, p in parts.items()}
    strong = {k: p["label"].startswith("Strong") for k, p in parts.items()}

    def wind(k: str) -> str:
        phrase = f"{'strong ' if strong[k] else ''}{SHOWN[k]} {words[k]}"
        return ("an " if phrase[0] in "aeiou" else "a ") + phrase

    if len(parts) == 1:
        (k,) = parts
        return f"steady {SHOWN[k]} conditions" if words[k] == "steady" else wind(k)
    m, i = words["macro"], words["industry"]
    if m == i == "steady":
        return "steady economy and industry conditions"
    if m == i:
        adj = "strong " if strong["macro"] and strong["industry"] else ""
        return f"{adj}economy and industry {m}s"
    if "steady" in (m, i):
        k = "macro" if m != "steady" else "industry"
        other = "industry" if k == "macro" else "macro"
        return f"{wind(k)} and a steady {SHOWN[other]}"
    return f"{wind('macro')} but {wind('industry')}"


def answer(company: dict, macro: dict, industry: dict) -> dict:
    pillars = {"company": company, "macro": macro, "industry": industry}
    used = {k: p for k, p in pillars.items() if reaches(p)}
    moving = {k: p for k, p in used.items() if sign(p["score"]) != 0}
    signs = {sign(p["score"]) for p in moving.values()}
    lean_score = None
    if not used:
        lean = "Not enough to call"
    elif not moving:
        lean = "Neutral readings"
    else:
        w = sum(WEIGHTS[k] for k in moving)
        lean_score = sum(WEIGHTS[k] * p["score"] for k, p in moving.items()) / w
        if len(signs) == 1 or abs(lean_score) >= 1.0:
            lean = ("The readings lean favorable" if lean_score > 0
                    else "The readings lean unfavorable")
        else:
            lean = "Mixed readings"
    if reaches(company):
        who = company["label"].replace("peers", "its peers")
    elif company["score"] is None:
        who = "Not compared with peers"
    else:
        who = "Too little reliable data to compare with its peers"
    cond = conditions(macro, industry)
    if lean == "Not enough to call":
        line = f"{who}, with {cond}."
    else:
        line = f"{lean}: {who[0].lower() + who[1:]}, with {cond}."
    return {"lean": lean, "lean_score": lean_score, "line": line,
            "pillars_used": sorted(used), "pillars_held_back":
                sorted(k for k, p in pillars.items() if p["score"] is not None and k not in used)}


# ---------------------------------------------------------------------- view --

def build_view(c: dict, link: dict, price_symbol: str | None = None) -> dict:
    """One company's view: the answer line, the three cards and the Price
    card's TradingView symbol (None: no chart). Pure."""
    company = company_pillar(c, link["detailed_name"])
    macro = macro_pillar(link)
    industry = industry_pillar(link)
    return {
        "ticker": c.get("ticker", ""), "name": c.get("name", ""),
        "detailed_group": link["detailed_name"] or "(none)",
        "broad_group": link["broad_name"],
        "answer": answer(company, macro, industry),
        "cards": {"macro": macro, "industry": industry, "company": company},
        "events": None,                     # "Upcoming dates" task fills this
        "price": {"symbol": price_symbol, "source": "TradingView widget"},
    }


def company_rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def latest(folder: Path) -> Path:
    files = sorted(folder.glob("company_scores_*.csv"))
    if not files:
        raise SystemExit(f"No company results in {folder}: run scripts/company_measures.py first.")
    return files[-1]


def fmt(x) -> str:
    return "" if x is None else f"{x:+.2f}"


def flat(v: dict) -> dict:
    cards = v["cards"]
    row = {"ticker": v["ticker"], "name": v["name"], "detailed_group": v["detailed_group"],
           "broad_group": v["broad_group"], "lean": v["answer"]["lean"],
           "answer_line": v["answer"]["line"],
           "pillars_used": " ".join(v["answer"]["pillars_used"]),
           "price_symbol": (v.get("price") or {}).get("symbol") or ""}
    for k in ("company", "macro", "industry"):
        p = cards[k]
        row.update({f"{k}_label": p["label"], f"{k}_score": fmt(p["score"]),
                    f"{k}_low": fmt(p["low"]), f"{k}_high": fmt(p["high"]),
                    f"{k}_confidence": p["confidence"]})
    row["macro_reactions"] = "; ".join(r["text"] for r in cards["macro"]["reactions"])
    row["company_strengths"] = ", ".join(s["factor"] for s in cards["company"]["strengths"])
    row["company_weaknesses"] = ", ".join(s["factor"] for s in cards["company"]["weaknesses"])
    return row


def write_check(views: list[dict], source: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    n = len(views)
    counts = {
        "lean": Counter(v["answer"]["lean"] for v in views),
        "company": Counter(v["cards"]["company"]["label"] for v in views),
        "macro": Counter(v["cards"]["macro"]["label"] for v in views),
        "industry": Counter(v["cards"]["industry"]["label"] for v in views),
        "used": Counter(" + ".join(v["answer"]["pillars_used"]) or "none" for v in views),
        "conf": Counter(f"{k}: {v['cards'][k]['confidence'] or 'not scored'}"
                        for v in views for k in ("company", "macro", "industry")),
        "price": Counter("TradingView symbol" if (v.get("price") or {}).get("symbol")
                         else "no symbol (no chart)" for v in views),
    }
    rows = [{"what": w, "value": k, "companies": c, "share": f"{100 * c / n:.1f}"}
            for w, cnt in counts.items() for k, c in cnt.most_common()]
    with (out / "view_summary.csv").open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["what", "value", "companies", "share"])
        wr.writeheader()
        wr.writerows(rows)

    def table(title: str, key: str) -> list[str]:
        lines = [f"### {title}", "", "| | Companies | Share |", "|---|---|---|"]
        lines += [f"| {k} | {c:,} | {100 * c / n:.0f}% |" for k, c in counts[key].most_common()]
        return lines + [""]

    by_group = Counter((v["broad_group"], v["cards"]["macro"]["label"]) for v in views)
    lines = [
        "# Stock view check", "",
        f"Built from `{source.name}` (company results stay on the runner). "
        f"{n:,} companies. Counts only; no company is named here.", "",
        f"Answer line rule: pillars at {ANSWER_MIN_CONFIDENCE} confidence or better reach it; "
        "Low ones stay on their cards.", "",
    ]
    lines += table("Lean", "lean") + table("Pillars that reach the answer line", "used")
    lines += table("Company card", "company") + table("Economy card", "macro")
    lines += table("Industry card", "industry") + table("Confidence by pillar", "conf")
    lines += table("Price card", "price")
    lines += ["### Economy card by broad group", "", "| Group | Labels |", "|---|---|"]
    for g in BROAD_NAMES.values():
        labs = [(lab, c) for (gg, lab), c in by_group.items() if gg == g]
        if labs:
            lines.append(f"| {g} | " + ", ".join(f"{lab} {c:,}" for lab, c in
                                                   sorted(labs, key=lambda x: -x[1])) + " |")
    (out / "VIEW_CHECK.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--company-results", type=Path, help="a company results CSV "
                    "(default: the latest in raw/company_results/)")
    ap.add_argument("--out", type=Path, default=RAW_OUT)
    ap.add_argument("--check", type=Path, default=CHECK_OUT)
    a = ap.parse_args()
    src = a.company_results or latest(COMPANY_RESULTS)
    m = Mapper()
    symbols = price_symbols()
    links: dict[tuple, dict] = {}
    views = []
    for c in company_rows(src):
        key = (c.get("detailed_group", ""), c.get("broad_group", ""))
        if key not in links:
            links[key] = m.link(*key)
        views.append(build_view(c, links[key],
                                resolve(c.get("ticker", ""), c.get("exchange"), symbols)))
    a.out.mkdir(parents=True, exist_ok=True)
    stem = src.stem.replace("company_scores", "stock_view")
    flats = [flat(v) for v in views]
    with (a.out / f"{stem}.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(flats[0].keys()))
        w.writeheader()
        w.writerows(flats)
    with (a.out / f"{stem}.jsonl").open("w") as f:
        for v in views:
            f.write(json.dumps(v) + "\n")
    write_check(views, src, a.check)
    print(f"{len(views)} stock views from {src.name}; check in {a.check}")


if __name__ == "__main__":
    main()
