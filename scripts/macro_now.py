"""Macro now: a current reading for each macro factor.

The macro scorecard and the factor tests say how strongly each industry
group reacts when a factor moves (its exposure). This script says which way
each factor is moving now, so an exposure can become a headwind or a
tailwind (tracker, Basic launch tab: "Macro now").

Reading rule (the same as the industry pillar's):
  Each factor gets one measure of its move over the last 6 months. The
  latest value is ranked against the same measure over the last 20 years
  (240 months). Top fifth = the factor is moving up unusually (+1), bottom
  fifth = moving down unusually (-1), in between = no unusual move (0).
  "Up" has the same sign as the factor tests: rates up, inflation hotter
  than its trend, spending stronger than its trend, dollar stronger.

  The same measure over the last 3 months is the cross-check. The reading's
  range takes in the cross-check's band, and the next band when the main
  value is within 5 points of a band edge.

  Factor     Measure (6 months)                                   Same units as the test
  Rates      Change in the 2-year Treasury yield, bp              Fed-day 2-year yield move
  Inflation  Average core CPI surprise, first prints: the month's  Core CPI first-print surprise
             change minus its average over the prior 12 months
  Spending   Average retail sales surprise, first prints, same    Retail sales release days
             way
  Dollar     Change in the broad trade-weighted dollar, %         Monthly dollar move

  Daily series (yields, dollar) use monthly averages. A context line per
  factor (the yield's level, core inflation over a year, real spending
  growth over a year, the dollar over a year) is shown but not scored.

Confidence of a reading: High when the main value sits clear of a band edge
and the 3-month cross-check is in the same band; Medium when one of the two
holds; Low when neither does. A stale series (older than its usual
publication lag) caps it at Low.

Effect on a group: exposure (from scripts/stock_mapping.py) x reading.

Inputs (all in the repo): data/fred/{DGS2,DTWEXBGS,PCE,PCEPI}.csv and
data/events/release_first_prints.csv. Writes results/macro_now/.
Standard library only. Run: python scripts/macro_now.py [--asof YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
FRED = ROOT / "data" / "fred"
PRINTS = ROOT / "data" / "events" / "release_first_prints.csv"
OUT = ROOT / "results" / "macro_now"

WINDOW = 6          # months in the main measure
CROSS = 3           # months in the cross-check
HISTORY = 240       # the last 20 years of monthly values
TOP, BOTTOM, EDGE = 80.0, 20.0, 5.0
# Days after the period before a series counts as stale (publication lag
# plus a margin): daily series a week or two, monthly first prints ~75 days.
STALE_DAYS = {"rates": 14, "dollar": 21, "inflation": 75, "spending": 75}

FACTORS = ["rates", "inflation", "spending", "dollar"]
NAMES = {"rates": "Interest rates", "inflation": "Inflation",
         "spending": "Consumer spending", "dollar": "US dollar"}
MOVE_WORDS = {
    "rates": ("rising", "falling", "steady"),
    "inflation": ("running hotter than its trend", "cooling", "on its trend"),
    "spending": ("stronger than its trend", "weaker than its trend", "on its trend"),
    "dollar": ("strengthening", "weakening", "steady"),
}


# ------------------------------------------------------------------ helpers --

def read_series(sid: str, asof: str) -> dict[str, float]:
    out = {}
    with (FRED / f"{sid}.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            if r["value"] in ("", ".") or r["date"] > asof:
                continue
            out[r["date"]] = float(r["value"])
    return out


def monthly_avg(daily: dict[str, float]) -> dict[str, float]:
    acc: dict[str, list[float]] = {}
    for d, v in daily.items():
        acc.setdefault(d[:7], []).append(v)
    return {m: mean(v) for m, v in sorted(acc.items())}


def monthly_last(series: dict[str, float]) -> dict[str, float]:
    return {d[:7]: v for d, v in sorted(series.items())}


def change(m: dict[str, float], n: int, pct: bool) -> dict[str, float]:
    ks = sorted(m)
    out = {}
    for i in range(n, len(ks)):
        a, b = m[ks[i - n]], m[ks[i]]
        out[ks[i]] = 100.0 * (b / a - 1) if pct else 100.0 * (b - a)
    return out


def rolling_mean(m: dict[str, float], n: int) -> dict[str, float]:
    ks = sorted(m)
    return {ks[i]: mean(m[k] for k in ks[i - n + 1:i + 1]) for i in range(n - 1, len(ks))}


def first_print_surprises(series_id: str, asof: str) -> tuple[dict[str, float], str]:
    """{obs_month: data surprise in percentage points} for prints released by
    `asof`, and the latest release date."""
    out, last = {}, ""
    with PRINTS.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["series_id"] != series_id or r["release_date"] > asof:
                continue
            if r["data_surprise_pp"] in ("", None):
                continue
            out[r["obs_month"]] = float(r["data_surprise_pp"])
            last = max(last, r["release_date"])
    return dict(sorted(out.items())), last


def pct_rank(hist: list[float], v: float) -> float:
    lo = sum(1 for h in hist if h < v)
    eq = sum(1 for h in hist if h == v)
    return 100.0 * (lo + 0.5 * eq) / len(hist)


def band(p: float) -> int:
    return 1 if p >= TOP else (-1 if p <= BOTTOM else 0)


def near_edge(p: float) -> bool:
    return abs(p - TOP) < EDGE or abs(p - BOTTOM) < EDGE


def readings_set(p: float, cross_p: float | None) -> set[int]:
    s = {band(p)}
    if TOP - EDGE <= p < TOP:
        s.add(1)
    if TOP <= p < TOP + EDGE:
        s.add(0)
    if BOTTOM < p <= BOTTOM + EDGE:
        s.add(-1)
    if BOTTOM - EDGE < p <= BOTTOM:
        s.add(0)
    if cross_p is not None:
        s.add(band(cross_p))
    return s


def ranked(m: dict[str, float]) -> tuple[str, float, float]:
    """Latest month, value and percentile against the last 20 years."""
    ks = sorted(m)
    hist = [m[k] for k in ks[-HISTORY:]]
    return ks[-1], m[ks[-1]], pct_rank(hist, m[ks[-1]])


def month_end(ym: str) -> dt.date:
    y, mo = int(ym[:4]), int(ym[5:7])
    nxt = dt.date(y + (mo == 12), mo % 12 + 1, 1)
    return nxt - dt.timedelta(days=1)


# --------------------------------------------------------------- measures --

def measures(asof: str) -> dict[str, dict]:
    """Main series, cross-check series and context for each factor."""
    out = {}

    dgs2 = read_series("DGS2", asof)
    m = monthly_avg(dgs2)
    out["rates"] = {
        "main": change(m, WINDOW, pct=False), "cross": change(m, CROSS, pct=False),
        "unit": "bp", "latest_data": max(dgs2),
        "measure": "2-year Treasury yield, change over 6 months (monthly average)",
        "cross_measure": "same over 3 months",
        "context": f"2-year yield {m[max(m)]:.2f}% in {max(m)}",
    }

    core, core_last = first_print_surprises("CPILFESL", asof)
    cpi = monthly_last(read_series("CPIAUCSL", asof))
    ck = sorted(cpi)
    context = f"all-items CPI up {100 * (cpi[ck[-1]] / cpi[ck[-13]] - 1):.1f}% over the year to {ck[-1]}"
    out["inflation"] = {
        "main": rolling_mean(core, WINDOW), "cross": rolling_mean(core, CROSS),
        "unit": "pp", "latest_data": core_last,
        "measure": "core CPI first-print surprise, average of the last 6 months",
        "cross_measure": "same over 3 months", "context": context,
    }

    retail, retail_last = first_print_surprises("RSAFS", asof)
    pce = monthly_last(read_series("PCE", asof))
    pcepi = monthly_last(read_series("PCEPI", asof))
    real = {k: pce[k] / pcepi[k] for k in sorted(set(pce) & set(pcepi))}
    rk = sorted(real)
    out["spending"] = {
        "main": rolling_mean(retail, WINDOW), "cross": rolling_mean(retail, CROSS),
        "unit": "pp", "latest_data": retail_last,
        "measure": "retail sales first-print surprise, average of the last 6 months",
        "cross_measure": "same over 3 months",
        "context": f"real consumer spending up {100 * (real[rk[-1]] / real[rk[-13]] - 1):.1f}% "
                   f"over the year to {rk[-1]}",
    }

    usd = read_series("DTWEXBGS", asof)
    m = monthly_avg(usd)
    year = change(m, 12, pct=True)
    out["dollar"] = {
        "main": change(m, WINDOW, pct=True), "cross": change(m, CROSS, pct=True),
        "unit": "%", "latest_data": max(usd),
        "measure": "broad trade-weighted dollar, change over 6 months (monthly average)",
        "cross_measure": "same over 3 months",
        "context": f"dollar {year[max(year)]:+.1f}% over the year to {max(year)}",
    }
    return out


def read_factor(f: str, info: dict, asof: str) -> dict:
    month, value, p = ranked(info["main"])
    cmonth, cvalue, cp = ranked(info["cross"])
    reading = band(p)
    rng = readings_set(p, cp)
    clear = not near_edge(p)
    agree = band(cp) == reading
    conf = "High" if clear and agree else ("Medium" if clear or agree else "Low")
    latest = info["latest_data"][:10]
    if len(latest) == 7:
        latest_day = month_end(latest)
    else:
        latest_day = dt.date.fromisoformat(latest)
    stale = (dt.date.fromisoformat(asof) - latest_day).days > STALE_DAYS[f]
    if stale:
        conf = "Low"
    up, down, flat = MOVE_WORDS[f]
    word = up if reading > 0 else (down if reading < 0 else flat)
    return {
        "factor": f, "name": NAMES[f], "reading": reading,
        "reading_low": min(rng), "reading_high": max(rng),
        "move": word, "confidence": conf,
        "latest_month": month, "value": round(value, 3), "unit": info["unit"],
        "percentile": round(p), "cross_value": round(cvalue, 3), "cross_percentile": round(cp),
        "measure": info["measure"], "cross_measure": info["cross_measure"],
        "context": info["context"], "latest_data": latest, "stale": "yes" if stale else "no",
    }


def history(info: dict) -> list[tuple[str, float, float, int]]:
    """Every month's value, percentile and reading, each ranked only against
    the 20 years before it (as it would have read then)."""
    ks = sorted(info["main"])
    out = []
    for i in range(120, len(ks)):
        hist = [info["main"][k] for k in ks[max(0, i - HISTORY + 1):i + 1]]
        v = info["main"][ks[i]]
        p = pct_rank(hist, v)
        out.append((ks[i], v, p, band(p)))
    return out


# ------------------------------------------------------------------ output --

def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def fmt(v: float, unit: str) -> str:
    if unit == "bp":
        return f"{v:+.0f} bp"
    if unit == "%":
        return f"{v:+.1f}%"
    return f"{v:+.2f} pt"


def write_md(rows: list[dict], asof: str) -> None:
    lines = [
        "# Macro now: which way each macro factor is moving",
        "",
        f"Run date: {asof}. Code: `scripts/macro_now.py`. Write-up: `docs/macro-now.md`.",
        "",
        "Each reading ranks the factor's move over the last 6 months against the last 20 years: "
        "top fifth = +1 (moving up unusually), bottom fifth = −1 (moving down unusually), "
        "else 0. The 3-month move is the cross-check. A group's effect is its exposure × the reading.",
        "",
        "| Factor | Reading now | Range | Confidence | Move over 6 months | Percentile | "
        "3-month cross-check | Context |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        rng = (f"{r['reading_low']:+d} to {r['reading_high']:+d}"
               if r["reading_low"] != r["reading_high"] else f"{r['reading']:+d}")
        lines.append(
            f"| {r['name']} | {r['reading']:+d} ({r['move']}) | {rng} | {r['confidence']} | "
            f"{fmt(r['value'], r['unit'])} ({r['latest_month']}) | {r['percentile']} | "
            f"{fmt(r['cross_value'], r['unit'])}, percentile {r['cross_percentile']} | {r['context']} |")
    lines += ["", "## Measures", ""]
    for r in rows:
        lines.append(f"- **{r['name']}:** {r['measure']}; cross-check {r['cross_measure']}. "
                     f"Latest data {r['latest_data']}{' (stale)' if r['stale'] == 'yes' else ''}.")
    lines.append("")
    (OUT / "RESULTS.md").write_text("\n".join(lines))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", help="run date (default today); data after it is ignored")
    args = ap.parse_args()
    asof = args.asof or dt.date.today().isoformat()

    info = measures(asof)
    rows = [read_factor(f, info[f], asof) for f in FACTORS]
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "readings.csv", rows)
    hist_rows = [{"factor": f, "month": m, "value": round(v, 4), "percentile": round(p, 1),
                  "reading": b}
                 for f in FACTORS for m, v, p, b in history(info[f])]
    write_csv(OUT / "reading_history.csv", hist_rows)
    write_md(rows, asof)
    for r in rows:
        print(f"{r['name']}: {r['reading']:+d} ({r['move']}), range "
              f"{r['reading_low']:+d} to {r['reading_high']:+d}, {r['confidence']}; "
              f"{fmt(r['value'], r['unit'])} at percentile {r['percentile']}")


if __name__ == "__main__":
    main()
