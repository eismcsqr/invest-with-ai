"""Measured check for the Basic company score: no price feed.

Basic shows the company score without a paid price source, so everything
that needs a share price drops out:

- earnings change ÷ market value, total payout yield and free cash flow yield
  (market value), earnings surprise (results-day move) and owner signals;
- the balance sheet factor, left out until EDGAR's debt lines match;
- peers are sized by revenue instead of market value (smallest fifth out).

Free cash flow yield is swapped for free cash flow ÷ revenue, so capital use
still has a cash-flow measure. What's left: growth, profitability and capital
use, from EDGAR fundamentals (scripts/edgar_fundamentals.py).

The check itself still needs prices for next-quarter returns; the Sharadar
price table on the runner stands in for that, as in docs/company-check.md.
It is run for all US filers (top fifth minus bottom fifth inside each
detailed group) and for S&P 500 members (scores still ranked against all US
peers; top fifth minus bottom fifth of members by score, returns relative to
each member's group). The full Sharadar score is shown alongside.

Writes aggregate results only to data/company/basic/. Per-company results
stay on the runner (public repository).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_check as cc        # noqa: E402
import company_measures as cm     # noqa: E402
import edgar_compare as ec        # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "company" / "basic"
SP500_NAMES = ["sp500", "SP500"]
FIRST_DATE = dt.date(2011, 12, 31)

PRICE_MEASURES = {"earn_growth", "payout_yield", "fcf_yield", "results_move",
                  "insider_buying", "inst_change"}
BASIC_FACTORS = ["growth", "profitability", "capital"]
SP_MIN_TAIL = 30            # S&P 500 members per tail for a quarter to count


def m_fcf_margin(c, lag):
    f, r = c.v(lag, "fcf"), c.v(lag, "revenue")
    return None if f is None or not r or r <= 0 else f / r


FCF_MARGIN = cm.M("fcf_margin", "capital", "Free cash flow ÷ revenue", m_fcf_margin,
                  where=cm.std)
FULL_MEASURES = list(cm.MEASURES)
BASIC_MEASURES = [m for m in FULL_MEASURES
                  if m.key not in PRICE_MEASURES and m.factor in BASIC_FACTORS] + [FCF_MARGIN]
REAL_MCAP = cm.Ctx.mcap
REAL_MOVES = cm.results_moves


def revenue_size(self, lag):
    return self.v(lag, "revenue")


class basic_mode:
    """Swap in the Basic measures and revenue sizing for the length of a run."""

    def __enter__(self):
        cm.MEASURES[:] = BASIC_MEASURES
        cm.Ctx.mcap = revenue_size
        cm.results_moves = lambda *a, **k: {}
        return self

    def __exit__(self, *exc):
        cm.MEASURES[:] = FULL_MEASURES
        cm.Ctx.mcap = REAL_MCAP
        cm.results_moves = REAL_MOVES
        return False


# ------------------------------------------------------------- S&P 500 list --

def load_sp500():
    """{ticker: [(from, to)]} from Sharadar's S&P 500 table, or None."""
    import fetch_company_data as fcd
    p = None
    for ext in (".zip", ".csv"):
        q = fcd.RAW / f"sp500{ext}"
        if q.exists():
            p = q
    if p is None:
        try:
            key = fcd._api_key()
        except (SystemExit, fcd.SourceError):
            key = ""
        errs = []
        for name in SP500_NAMES if key else []:
            try:
                p = fcd.download_table(name, key, years="full", dest_name="sp500")
                break
            except fcd.SourceError as e:
                errs.append(str(e))
        del key
        if p is None:
            print(f"S&P 500 table not downloaded: {'; '.join(errs) or 'no key'}")
            return None, "; ".join(errs) or "no key"
    header, rows = fcd.open_rows(p)
    ix = {h: i for i, h in enumerate(header)}
    ev = defaultdict(list)
    current = set()
    for r in rows:
        if len(r) < len(header):
            continue
        t, a = r[ix["ticker"]].strip(), r[ix["action"]].strip().lower()
        d = fcd.to_date(r[ix["date"]])
        if not t or not d:
            continue
        if a in ("added", "removed"):
            ev[t].append((d.toordinal(), a))
        elif a == "current":
            current.add(t)
    spans = {}
    start = dt.date(1990, 1, 1).toordinal()
    end = dt.date(2100, 1, 1).toordinal()
    for t in set(ev) | current:
        es = sorted(ev.get(t, []))
        out, since = [], None
        # A first event of "removed" means a member from before the table starts.
        if es and es[0][1] == "removed":
            since = start
        if not es and t in current:
            since = start
        for d, a in es:
            if a == "added" and since is None:
                since = d
            elif a == "removed" and since is not None:
                out.append((since, d))
                since = None
        if since is not None:
            out.append((since, end))
        if out:
            spans[t] = out
    return spans, ""


def members_on(spans, asof):
    return {t for t, ss in spans.items() if any(a <= asof < b for a, b in ss)}


# --------------------------------------------------------------- one quarter --

def quarter_rows(data, res, asof):
    """[(ticker, group, broad, rel return, {item: value})] for peer-set companies."""
    rets = {}
    for t, c in res["companies"].items():
        if not c["info"]["peer"]:
            continue
        r = cc.forward_return(data, t, asof)
        if r is not None:
            rets[t] = r
    by_group = defaultdict(list)
    for t, r in rets.items():
        by_group[res["companies"][t]["info"]["group"]].append(r)
    med = {g: statistics.median(v) for g, v in by_group.items() if len(v) >= 5}
    keep = [t for t in rets if res["companies"][t]["info"]["group"] in med]
    rel = dict(zip(keep, cc.winsorize([rets[t] - med[res["companies"][t]["info"]["group"]]
                                       for t in keep]))) if keep else {}
    rows = []
    for t, x in rel.items():
        c = res["companies"][t]
        items = {}
        for f in cm.FACTORS:
            fa = c["factors"][f]
            if fa["reading"] is not None:
                items[f] = fa["pct"]
        if c["score"] is not None:
            items["score"] = c["score"]
        for k, p in res["pct"][t].items():
            if p.get("pct") is not None:
                items["m:" + k] = p["pct"]
        rows.append((t, c["info"]["group"], c["info"]["broad"], x, items))
    return rows


def all_us_spread(rows, item, min_tail):
    tl = cc.tails([(g, b, x, it, {}) for _, g, b, x, it in rows], item)
    return cc.spread(tl, None, min_tail)


def member_spread(rows, item, members):
    """Top fifth minus bottom fifth of S&P 500 members by `item`. Ties share a
    mid-rank (as in company_check.tails), so returns never break a tie."""
    v = sorted(((it[item], x) for t, _, _, x, it in rows if t in members and item in it),
               key=lambda z: z[0])
    n = len(v)
    if n < 2:
        return None, n
    top, bot = [], []
    i = 0
    while i < n:
        j = i
        while j + 1 < n and v[j + 1][0] == v[i][0]:
            j += 1
        r = (i + j) / 2 / (n - 1)
        if r >= 0.8:
            top += [x for _, x in v[i:j + 1]]
        elif r < 0.2:
            bot += [x for _, x in v[i:j + 1]]
        i = j + 1
    if min(len(top), len(bot)) < SP_MIN_TAIL:
        return None, n
    return statistics.mean(top) - statistics.mean(bot), n


def largest(data, res, asof, n=500):
    """Largest n listed companies by market value (when the S&P 500 table is missing)."""
    caps = []
    for t, u in res["universe"].items():
        c = u["ctx"]
        if c.cur and c.fresh:
            m = REAL_MCAP(c, 0)
            if m:
                caps.append((m, t))
    return {t for _, t in sorted(caps, reverse=True)[:n]}


# ------------------------------------------------------------------- main --

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", default=FIRST_DATE.isoformat())
    args = ap.parse_args()
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    start = ec.LOAD_FROM.toordinal()
    sh = cm.load(today.toordinal(), start=start)
    cik_map, _ = ec.sharadar_ciks()
    mapped = {t for ts in cik_map.values() for t in ts if t in sh.info}
    prices, _ = ec.unadjusted_prices(mapped, start)
    ed, _, _, _ = ec.build_edgar(sh, cik_map, prices, start)
    last_px = max((ds[-1] for ds in sh.px_d.values() if len(ds)), default=0)
    variants = ec.choose_variants(sh, ed, last_px)
    spans, sp_err = load_sp500()
    sp_source = ("Sharadar's S&P 500 table (members on each date)" if spans else
                 f"largest 500 by market value on each date (S&P 500 table not available: {sp_err})")
    print(f"S&P 500 members from: {sp_source}")
    print(f"loaded in {time.time() - t0:,.0f}s")

    dates = [d for d in cc.quarter_ends(dt.date.fromisoformat(args.first), today)
             if d.toordinal() + cc.HORIZON <= last_px]
    full_items = ["score"] + cm.FACTORS
    basic_items = ["score"] + BASIC_FACTORS + ["m:" + m.key for m in BASIC_MEASURES if m.scored]
    runs = {"full_sh": (sh, False, full_items), "basic_ed": (ed, True, basic_items),
            "basic_sh": (sh, True, ["score"])}
    series = {(r, u, it): [] for r, (_, _, its) in runs.items()
              for u in ("all", "sp") for it in its}
    counts = []
    for d in dates:
        asof = d.toordinal()
        t1 = time.time()
        row_counts = {}
        members = None
        for name, (data, basic, its) in runs.items():
            if basic:
                with basic_mode():
                    res = cm.run(data, asof)
            else:
                res = cm.run(data, asof)
                if members is None:
                    members = members_on(spans, asof) if spans else largest(data, res, asof)
            rows = quarter_rows(data, res, asof)
            sp_n = 0
            for it in its:
                s = all_us_spread(rows, it, cc.MIN_TAIL_MEASURE if it.startswith("m:") else cc.MIN_TAIL)
                if s is not None:
                    series[(name, "all", it)].append((d, s))
                s2, n2 = member_spread(rows, it, members)
                if it == "score":
                    sp_n = n2
                if s2 is not None:
                    series[(name, "sp", it)].append((d, s2))
            scored = sum(1 for c in res["companies"].values() if c["score"] is not None)
            sp_scored = sum(1 for t in members if t in res["companies"]
                            and res["companies"][t]["score"] is not None)
            row_counts[name] = (len(res["universe"]), scored, len(rows), sp_scored, sp_n)
        counts.append((d, len(members), row_counts))
        print(f"{d}: members {len(members)}; " + ", ".join(
            f"{n} {c[2]:,} tested / {c[4]} S&P" for n, c in row_counts.items())
            + f" in {time.time() - t1:,.0f}s", flush=True)

    stats = {k: ec.summ(v) for k, v in series.items()}
    corr = {}
    for u in ("all", "sp"):
        a = dict(series[("full_sh", u, "score")])
        b = dict(series[("basic_ed", u, "score")])
        common = sorted(set(a) & set(b))
        corr[u] = ec.pearson([a[x] for x in common], [b[x] for x in common])

    rows = []
    for (r, u, it), s in sorted(stats.items()):
        rows.append([r, u, it, s.get("quarters"), cc.fmt(s.get("mean")), cc.fmt(s.get("low")),
                     cc.fmt(s.get("high")), cc.fmt(s.get("hit")),
                     cc.fmt(s.get("2012 to 2019")), cc.fmt(s.get("2020 on"))])
    write_csv("basic_check.csv", ["run", "universe", "item", "quarters", "spread", "low",
                                  "high", "share_of_quarters_positive", "spread_2012_19",
                                  "spread_2020_on"], rows)
    write_csv("basic_counts.csv", ["quarter_end", "sp500_members", "run", "listed",
                                   "scored", "tested_all_us", "sp500_scored",
                                   "sp500_tested"],
              [[d.isoformat(), n, r] + list(c) for d, n, rc in counts for r, c in rc.items()])
    report(stats, corr, counts, dates, sp_source, variants, ed.notes or sh.notes)
    print(f"done in {time.time() - t0:,.0f}s")
    return 0


def write_csv(name, header, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def pc(x):
    return "–" if x is None else f"{100 * x:+.2f}"


def cell(s):
    if not s or s.get("mean") is None:
        return "–", "–", "–"
    return pc(s["mean"]), f"{pc(s['low'])} to {pc(s['high'])}", f"{100 * s['hit']:.0f}%"


def report(stats, corr, counts, dates, sp_source, variants, notes):
    names = {"score": "Company score", "growth": "Growth", "profitability": "Profitability",
             "balance": "Balance sheet", "capital": "Capital use",
             "surprise": "Earnings surprise", "owner": "Owner signals"}
    for m in BASIC_MEASURES:
        names["m:" + m.key] = m.label
    last = counts[-1] if counts else None
    L = ["# Basic company score without prices", "",
         f"Run: {dt.date.today()}. {len(dates)} quarter ends, "
         f"{dates[0] if dates else ''} to {dates[-1] if dates else ''}. "
         "Code: scripts/basic_score_check.py.", "",
         "**Basic score:** EDGAR fundamentals; growth, profitability and capital use "
         "only; no market value, earnings surprise, owner signals or balance sheet; "
         "free cash flow ÷ revenue in place of free cash flow yield; peers sized by "
         "revenue. **Full score:** today's score on Sharadar with every input.", "",
         f"S&P 500 members: {sp_source}. Debt and EBIT versions on EDGAR: "
         f"{variants['best']['debt']}, {variants['best']['ebit']}.", "",
         "Spread: top fifth minus bottom fifth, next-quarter return relative to the "
         "company's detailed group median, percent per quarter, 95% bootstrap range, "
         "and the share of quarters it was positive. All US: fifths inside each "
         "detailed group. S&P 500: fifths of the members by score (ranked against all "
         "US peers).", ""]
    if last:
        d, n, rc = last
        L += [f"Latest quarter tested ({d}): {n} S&P 500 members; Basic score for "
              f"{rc['basic_ed'][3]} of them and {rc['basic_ed'][1]:,} companies in all; "
              f"full score for {rc['full_sh'][3]} and {rc['full_sh'][1]:,}.", ""]
    for u, title in (("all", "All US filers"), ("sp", "S&P 500")):
        L += [f"## {title}", "",
              "| | Spread | Range | Quarters positive | 2012-19 / 2020 on |",
              "|---|---|---|---|---|"]
        for r, label in (("full_sh", "Full score (Sharadar, all inputs)"),
                         ("basic_sh", "Basic score on Sharadar fundamentals"),
                         ("basic_ed", "Basic score on EDGAR (what Basic would ship)")):
            s = stats.get((r, u, "score"))
            m, rg, hit = cell(s)
            per = "–" if not s else f"{pc(s.get('2012 to 2019'))} / {pc(s.get('2020 on'))}"
            L.append(f"| {label} | {m} | {rg} | {hit} | {per} |")
        L += ["", f"Same-quarter correlation of full and Basic (EDGAR) score spreads: "
              f"{'–' if corr[u] is None else f'{corr[u]:.2f}'}.", "",
              "Basic factors and measures on EDGAR:", "",
              "| Item | Spread | Range | Quarters positive |", "|---|---|---|---|"]
        for it in BASIC_FACTORS + ["m:" + m.key for m in BASIC_MEASURES if m.scored]:
            s = stats.get(("basic_ed", u, it))
            if not s or s.get("mean") is None:
                continue
            m, rg, hit = cell(s)
            L.append(f"| {names.get(it, it)} | {m} | {rg} | {hit} |")
        L.append("")
    L += ["## Notes", "",
          "- The S&P 500 view uses about 100 companies per fifth, so its ranges are wider.",
          "- Prices are used here only to measure next-quarter returns; Basic itself "
          "needs no price to compute the score.",
          f"- EDGAR facts: {notes[-1] if notes else ''}."]
    (OUT / "BASIC_REPORT.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    sys.exit(main())
