#!/usr/bin/env python3
"""Made-up Sharadar copy for the What if data step, for PR checks (no keys).

Writes DIR/prices.csv (ticker, date, closeadj) and DIR/fundamentals.csv
(trailing-twelve-month rows) in the shape scripts/what_if_data.py keeps in
raw/what_if_cache, for a few sample companies:

  NVDA  long price history and profit: own moves and Your math
  AAPL  price history and profit
  MSFT  only a short price history (under a year): group moves, Your math
  CRWV  prices but a loss: own moves, no price to earnings
  others  nothing: group moves, no Your math

Every number is made up and labelled so in the file names' folder.

    python tests/what_if_sample.py DIR
"""
from __future__ import annotations

import csv
import datetime as dt
import random
import sys
from pathlib import Path

START = dt.date(1994, 1, 3)


def trading_days(start: dt.date, end: dt.date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += dt.timedelta(days=1)


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(1230)
    end = dt.date(2026, 12, 29)
    plans = {"NVDA": (START, 0.030), "AAPL": (START, 0.018), "MSFT": (dt.date(2026, 6, 1), 0.015),
             "CRWV": (dt.date(2025, 3, 28), 0.045)}
    with (out / "prices.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "date", "closeadj"])
        for t, (s, vol) in plans.items():
            p = 10.0
            for d in trading_days(s, end):
                p *= 1 + rnd.gauss(0.0004, vol)
                w.writerow([t, d.isoformat(), f"{p:.4f}"])
    fund = {"NVDA": (130e9, 0.55, 45.0), "AAPL": (400e9, 0.25, 30.0), "MSFT": (280e9, 0.36, 33.0),
            "CRWV": (4e9, -0.2, None)}
    with (out / "fundamentals.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "dimension", "calendardate", "datekey", "revenue", "netinc", "pe", "marketcap"])
        for t, (rev, margin, pe) in fund.items():
            for q in range(44):
                cal = dt.date(2016, 3, 31) + dt.timedelta(days=91 * q)
                key = cal + dt.timedelta(days=30)
                r = rev * (0.35 + 0.65 * q / 43)
                ni = r * margin
                pq = (pe * (0.6 + 0.8 * rnd.random())) if pe else None
                mc = (ni * pq) if pe else r * 8
                w.writerow([t, "ART", cal.isoformat(), key.isoformat(), f"{r:.0f}", f"{ni:.0f}",
                            f"{pq:.2f}" if pq else "", f"{mc:.0f}"])
                w.writerow([t, "MRT", cal.isoformat(), key.isoformat(), f"{r:.0f}", f"{ni:.0f}", "", ""])
    print(f"Made-up Sharadar copy for {', '.join(plans)} in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
