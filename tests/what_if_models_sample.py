#!/usr/bin/env python3
"""Made-up Sharadar tables for the What if models step, for PR checks (no keys).

Writes DIR/tickers.csv, DIR/stocks.csv and DIR/fundamentals.csv in the shape
scripts/what_if_models.py reads: the sample companies (NVDA, AAPL, MSFT, CRWV)
plus 40 made-up large stocks, so the cross-stock ways can be built and checked.
Every number is made up. Returns follow the repo's real market series with a
made-up beta, so the checks have something to measure.

    python tests/what_if_models_sample.py DIR
"""
from __future__ import annotations

import csv
import datetime as dt
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FF = ROOT / "data" / "french" / "ff_factors_daily.csv"
START = dt.date(1994, 1, 3)
END = dt.date(2026, 12, 29)
SECTORS = ["Technology", "Communication Services", "Consumer Cyclical", "Industrials", "Healthcare"]


def trading_days(start: dt.date, end: dt.date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += dt.timedelta(days=1)


def market() -> dict[str, float]:
    """The repo's French market excess return, as a fraction per day."""
    out = {}
    with FF.open() as f:
        for r in csv.DictReader(f):
            try:
                out[r["date"]] = float(r["mkt_rf"]) / 100
            except (KeyError, ValueError):
                continue
    return out


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(1230)
    mkt = market()
    plans = {"NVDA": (START, 1.6, 0.025), "AAPL": (START, 1.2, 0.015), "MSFT": (START, 1.0, 0.012),
             "CRWV": (dt.date(2025, 3, 28), 1.8, 0.04)}
    for i in range(40):
        s = START if i < 30 else dt.date(2004 + i - 30, 1, 5)
        plans[f"FK{i:02d}"] = (s, 0.6 + 0.03 * i, 0.010 + 0.0005 * i)
    with (out / "tickers.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["table", "ticker", "name", "category", "sector", "famaindustry"])
        for i, t in enumerate(plans):
            for table in ("SEP", "SF1"):
                w.writerow([table, t, f"Sample {t}", "Domestic Common Stock", SECTORS[i % 5], f"Industry {i % 7}"])
    caps = {}
    with (out / "stocks.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "date", "closeadj"])
        for t, (s, beta, vol) in plans.items():
            p = 10.0
            path = []
            for d in trading_days(s, END):
                m = mkt.get(d.isoformat(), rnd.gauss(0.0003, 0.011))
                p *= 1 + beta * m + rnd.gauss(0.0001, vol)
                p = max(p, 0.05)
                path.append((d, p))
                w.writerow([t, d.isoformat(), f"{p:.4f}"])
            caps[t] = path
    with (out / "fundamentals.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "dimension", "calendardate", "datekey", "revenue", "netinc", "equity", "debt", "marketcap"])
        for k, (t, path) in enumerate(caps.items()):
            shares = 3e9 / path[0][1] * (1 + k % 5)
            byq = {}
            for d, p in path:
                byq[(d.year, (d.month - 1) // 3)] = (d, p)
            rev = 2e9 * (1 + k % 9)
            for (y, q), (d, p) in sorted(byq.items()):
                rev *= 1 + rnd.gauss(0.02, 0.03)
                margin = 0.05 + 0.02 * (k % 6) + rnd.gauss(0, 0.01)
                key = d + dt.timedelta(days=35)
                if key > END:
                    continue
                w.writerow([t, "ART", d.isoformat(), key.isoformat(), f"{rev:.0f}", f"{rev * margin:.0f}",
                            f"{rev * 0.8:.0f}", f"{rev * 0.3:.0f}", f"{shares * p:.0f}"])
    print(f"wrote made-up tables for {len(plans)} tickers to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
