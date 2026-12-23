"""Free check, no try: would letter-grade bars set among large companies
separate the 81 better than bars set across all tech filers?

The first grades test (scripts/score_grades.py, try 9) set its bars from
every tech filer in each of the eight peer groups, small ones included, so
about 90% of the 81 landed in A or B and one or two names decided the gap.
This check sets the bars from S&P 500 members in each group (on each date)
and looks only at development quarters, the same years the bars come from;
the locked quarters are not read, so it uses no try. It decides whether the
last kept try is worth spending on this design.

Variants, each judged inside the 81 as they were (S&P 500 members in the
eight groups on each date):
- all_tech: the try 9 bars (the reference);
- large: bars from index members per group (LARGE_MIN rows, else all members);
- large_no_strat: the same, without the Strategy rubric area.

Only summaries are written, to REPORT_GRADES_LARGE.md.

    python scripts/grades_large_check.py
"""
from __future__ import annotations

import datetime as dt
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import filings_signals as fsig        # noqa: E402
import score_12m as s12               # noqa: E402
import score_grades as sgr            # noqa: E402
import score_signals as sg            # noqa: E402

LARGE_MIN = 150
REPORT = "REPORT_GRADES_LARGE.md"
NEED_RC = 0.10    # development rank order inside the 81 worth a try: ~0.14 is
                  # what 9 locked quarters can tell from zero


def fit_large(panel: list, dev: list) -> dict:
    """Bars from index members only, per group, development quarters only."""
    pool = defaultdict(lambda: defaultdict(list))
    for i in dev:
        q = panel[i]
        for t in q["members"]:
            f = q["features"].get(t)
            if not f or not f.get("g8"):
                continue
            for k, x in f.get("graw", {}).items():
                y = sgr.MEASURES[k][1] * x
                pool[k][f["g8"]].append(y)
                pool[k]["all"].append(y)
    return {k: {g: sgr.quantiles(v) for g, v in by.items() if g == "all" or len(v) >= LARGE_MIN}
            for k, by in pool.items()}


def without(f: dict, drop: set) -> dict:
    return {**f, "graw": {k: v for k, v in f.get("graw", {}).items()
                          if sgr.MEASURES[k][0] not in drop}}


def run(panel: list, dev: list, bars: dict, drop: set, mvp: set) -> dict:
    res = defaultdict(list)
    for i in dev:
        q = panel[i]
        assert q["date"] < s12.LOCK_FROM
        grades = {t: g for t, f in q["features"].items()
                  if (g := sgr.grade(without(f, drop), bars))}
        for k, v in sgr.quarter_stats(q, grades, "pit", mvp).items():
            res[k].append((q["date"], v))
    return res


def pct(x) -> str:
    return "" if x is None else f"{x * 100:+.1f}%"


def main() -> int:
    t0 = time.time()
    if not fsig.COMPLETE.exists():
        raise SystemExit("Filings data isn't complete yet.")
    tenk = sgr.tenk_index(fsig.TENK)
    ins = sgr.insider_index(fsig.INSIDER)
    panel, meta = sg.load("grades", extra=sgr.make_extra(tenk, ins))
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    mvp = s12.mvp_tickers()
    variants = [("all_tech", "Bars across all tech filers (try 9)", sgr.fit_bars(panel, dev), set()),
                ("large", "Bars among large companies (S&P 500 members)", fit_large(panel, dev), set()),
                ("large_no_strat", "Large-company bars, no Strategy rubric", fit_large(panel, dev),
                 {"strat"})]
    rows = []
    for key, label, bars, drop in variants:
        r = run(panel, dev, bars, drop, mvp)
        rc = s12.summ(r.get("rank_corr", []))
        sp = s12.summ(r.get("spread", []))
        shares = {l: statistics.mean(v for _, v in r.get(f"share_{l}", [(0, 0)]))
                  for l in sgr.LETTERS}
        rows.append((label, rc, sp, shares))
        print(f"{key}: rank order {rc.get('mean')}, spread {sp.get('mean')}", flush=True)
    d = [panel[i]["date"] for i in dev]
    lines = ["# Free check: large-company bars for letter grades (no try)", "",
             f"Run: {dt.date.today()}. Code: scripts/grades_large_check.py. Development quarters "
             f"only, {d[0]} to {d[-1]} ({len(dev)}); the locked quarters are not read. Judged "
             f"inside the 81 as they were ({meta['sp_source']}).", "",
             "| Bars | Rank order of points | Range | A+ and A minus C and D | Range | "
             "Share A+ or A | Share C or D |",
             "|---|---|---|---|---|---|---|"]
    for label, rc, sp, sh in rows:
        lines.append(f"| {label} | {rc.get('mean', float('nan')):+.3f} | "
                     f"{rc.get('low', float('nan')):+.3f} to {rc.get('high', float('nan')):+.3f} | "
                     f"{pct(sp.get('mean'))} | {pct(sp.get('low'))} to {pct(sp.get('high'))} | "
                     f"{sh['A+'] + sh['A']:.0%} | {sh['C'] + sh['D']:.0%} |")
    best = max(rows[1:], key=lambda r: r[1].get("mean", -1))
    worth = best[1].get("mean", 0) >= NEED_RC and best[1].get("low", -1) > 0
    lines += ["", f"Worth the last try: {'yes' if worth else 'no'} (needs a development rank "
              f"order of {NEED_RC:+.2f} or more inside the 81, with its range above zero; nine "
              "locked quarters can only tell about +0.14 from zero).", ""]
    (s12.OUT / REPORT).write_text("\n".join(lines) + "\n")
    print(f"done in {time.time() - t0:,.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
