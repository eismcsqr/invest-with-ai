"""Provisional 0 to 100 stock scores for a short list of named companies,
from SEC EDGAR only (the same free data and Basic method as the live site).

Kshitij's definition (Dec 12): sub-scores such as financial health against
peers feed one stock score, a 0 to 100 percentile of expected 12-month
performance. Until the 12-month test (scripts/score_12m.py) picks the weights,
this run uses the plainest version of that calculation:

1. Inputs: each company's last reported filings in SEC's companyfacts data.
2. Measures: the Basic measures (growth, profitability and capital use, plus
   free cash flow per dollar of revenue), each ranked 0 to 100 against the
   company's peers (same detailed group, sized by revenue), level two thirds
   and change one third.
3. Sub-scores: the average of a factor's measure ranks (needs at least half
   of its measures). Growth, Profitability and Capital use.
4. Combine: equal weight, the average of the sub-scores the company has (at
   least two).
5. Stock score: that average's percentile among every listed US filer in the
   four tech groups (Business services and software, Computers, Chips and
   electronics, Measuring equipment) on the run date. 99 = above 99% of them.

No price input (momentum needs a licensed price feed, so it is tested on the
runner only and never shown per company). Nothing here is validated: it is
the calculation, not yet evidence that it predicts 12-month returns.

Writes data/company/named_scores/named_scores_<date>.csv and .md. These are
EDGAR-derived, the same kind of reading the public site already shows.

    python scripts/named_scores.py [--tickers NVDA,AAPL,...] [--asof YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import datetime as dt
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_measures as cm      # noqa: E402
import edgar_fundamentals as ef    # noqa: E402
import site_scores as ss           # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "company" / "named_scores"
MVP_FILE = ROOT / "config" / "mvp_list.csv"
DEFAULT = "NVDA,AAPL,GOOGL,META,ORCL,AVGO,MXL,SITM,SNDK,MU,ANT"
TECH_GROUPS = {"Business Services", "Computers", "Electronic Equipment",
               "Measuring and Control Equipment"}
FACTORS = ss.BASIC_FACTORS
LABEL = {"growth": "Growth", "profitability": "Profitability", "capital": "Capital use"}
CONF_ORDER = {"Low": 0, "Medium": 1, "High": 2}


def mvp_tickers(path: Path = MVP_FILE) -> set:
    import csv
    if not path.exists():
        return set()
    with path.open() as f:
        return {r["ticker"].strip() for r in csv.DictReader(f) if r.get("ticker")}


def combined(c: dict):
    xs = [c["factors"][f]["pct"] for f in FACTORS if c["factors"][f].get("reading") is not None]
    return statistics.mean(xs) if len(xs) >= 2 else None


def percentile(x: float, pool: list) -> float:
    below = sum(1 for y in pool if y < x)
    same = sum(1 for y in pool if y == x)
    return 100 * (below + 0.5 * same) / len(pool)


def drivers(res: dict, key: str, n: int = 3) -> list:
    labels = {m.key: m.label for m in cm.MEASURES}
    got = [(k, p["pct"]) for k, p in res["pct"][key].items()
           if p.get("pct") is not None and k in labels]
    got.sort(key=lambda kp: -abs(kp[1] - 50))
    return [f"{labels[k]} {'high' if p >= 50 else 'low'} vs peers ({p:.0f})" for k, p in got[:n]]


def build(res: dict, keys: dict, mvp: set) -> tuple[int, list]:
    C = res["companies"]
    pool = [x for t, c in C.items()
            if c["info"]["peer"] and c["info"]["group"] in TECH_GROUPS
            and (x := combined(c)) is not None]
    rows = []
    for ticker, (key, name) in keys.items():
        row = {"ticker": ticker, "name": name, "on_mvp_list": "yes" if ticker in mvp else "no"}
        c = C.get(key) if key else None
        if c is None:
            row.update(group="", stock_score="", confidence="Low",
                       missing="no EDGAR financial data yet", drivers="")
            rows.append(row)
            continue
        u = c["info"]
        ctx = u["ctx"]
        row["group"] = u["group"]
        row["in_tech_groups"] = "yes" if u["group"] in TECH_GROUPS else "no"
        row["latest_filing"] = dt.date.fromordinal(ctx.cur[1]).isoformat() if ctx.cur else ""
        missing, confs = [], []
        for f in FACTORS:
            fa = c["factors"][f]
            if fa.get("reading") is None:
                row[f] = ""
                missing.append(f"{LABEL[f]} ({fa['have']} of {fa['measures']} measures)")
            else:
                row[f] = f"{fa['pct']:.0f}"
                confs.append(fa["confidence"])
            row[f"{f}_confidence"] = fa.get("confidence", "")
        x = combined(c)
        row["stock_score"] = "" if x is None or not pool else f"{percentile(x, pool):.0f}"
        conf = min(confs, key=CONF_ORDER.__getitem__) if confs else "Low"
        if missing or not u["peer"]:
            conf = "Low"
        row["confidence"] = conf
        row["missing"] = "; ".join(missing)
        row["drivers"] = "; ".join(drivers(res, key))
        row["site_basic_score"] = "" if c["score"] is None else f"{c['score']:+.2f}"
        rows.append(row)
    return len(pool), rows


def write(out: Path, day: dt.date, n_pool: int, rows: list) -> None:
    out.mkdir(parents=True, exist_ok=True)
    cols = ["ticker", "name", "on_mvp_list", "group", "in_tech_groups", "latest_filing",
            "stock_score", "growth", "profitability", "capital", "growth_confidence",
            "profitability_confidence", "capital_confidence", "confidence", "missing",
            "drivers", "site_basic_score"]
    cm.write_csv(out / f"named_scores_{day}.csv", cols,
                 [[r.get(k, "") for k in cols] for r in rows])
    L = [f"# Provisional stock scores, {day}", "",
         "EDGAR only, Basic measures, equal-weight sub-scores, percentile among "
         f"{n_pool:,} listed US filers in the four tech groups. Not validated: the "
         "12-month test (REPORT_12M.md) decides the weights.", "",
         "| Company | Score | Growth | Profitability | Capital use | Confidence | "
         "What drives it | Missing |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['name']} ({r['ticker']}) | {r.get('stock_score') or '–'} | "
                 f"{r.get('growth') or '–'} | {r.get('profitability') or '–'} | "
                 f"{r.get('capital') or '–'} | {r['confidence']} | {r.get('drivers', '')} | "
                 f"{r.get('missing', '')} |")
    (out / f"named_scores_{day}.md").write_text("\n".join(L) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", default=DEFAULT)
    ap.add_argument("--asof")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    day = (dt.date.fromisoformat(a.asof) if a.asof
           else dt.datetime.now(dt.timezone.utc).date())
    asof = day.toordinal()
    since = asof - 366 * cm.HISTORY_YEARS
    want = [t.strip().upper() for t in a.tickers.split(",") if t.strip()]
    t0 = time.time()

    listed = ss.listed_companies()
    for r in ss.load_sp500():
        listed.setdefault(r["cik"], [(r["ticker"], r["name"], "")])
    cik_of = {tk: (cik, nm) for cik, rows in listed.items() for tk, nm, _ in rows}
    ciks = sorted(listed)
    sic = ss.sic_codes(ciks)
    ranges = ss.load_sic48()
    data, key_of, skipped = cm.Data(), {}, Counter()
    for cik, facts in ef.iter_companies(ss.facts_source(ciks), set(ciks)):
        s = sic.get(cik, "")
        if s in ss.SKIP_SIC:
            continue
        ticker, name, exchange = listed[cik][0]
        if ss.add_company(data, ticker, ss.info_for(name, exchange, s, ranges), facts, since):
            key_of[cik] = ticker
        else:
            skipped["no recent filings"] += 1
    print(f"fundamentals: {len(data.info):,} companies in {time.time() - t0:,.0f}s")
    res = ss.score(data, asof)

    keys = {}
    for tk in want:
        cik, name = cik_of.get(tk, ("", tk))
        keys[tk] = (key_of.get(cik), name)
        if not cik:
            print(f"{tk}: not in SEC's ticker file")
        elif cik not in key_of:
            print(f"{tk}: listed, but no recent EDGAR financial facts")
    n_pool, rows = build(res, keys, mvp_tickers())
    write(a.out, day, n_pool, rows)
    for r in rows:
        print(f"{r['ticker']}: score {r.get('stock_score') or '-'}, "
              f"{r['confidence']} confidence")
    return 0


if __name__ == "__main__":
    sys.exit(main())
