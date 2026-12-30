"""What if: the data behind the What if page on each stock page.

A run on the page replays real past days like the changes a person picks
(interest rates jump, inflation runs hot, new tariffs, oil spikes, war or a
major attack) and adds up how the stock moved on them, 10,000 times, next to
ordinary days. This script finds those past days from the committed event
data, and the moves on them:

- the stock's own moves, from Sharadar daily prices (SHARADAR_API_KEY), where
  the stock has at least MIN_DAYS such days;
- otherwise its industry group's moves (Kenneth French's 49 industry
  portfolios, committed in data/french).

For the two company changes (sales growth slows, investors pay less) it
reads the company's yearly revenue since 2011 (SEC, the sections file) and,
with the Sharadar key, its net margin, price to earnings and market value.

Checks written into the output (tests/what_if_check.py reads them):
- range check: 10 to 90% ranges built from days before 2010 must hold 75 to
  90% of later days, per change, direction and group; a change that misses
  (or has fewer than MIN_TEST later days) is shown as not checked;
- lean check: a change shows a direction only if its middle move keeps its
  sign on later days;
- rare steps: a step with fewer than MIN_DAYS past days pools with the next
  step down, and says so.

Longer windows (Kshitij, Dec 30: "1 and 2"): the same past days followed for
1 month (21 trading days) and 3 months (63), each with its own steps and
checks and with ordinary stretches of the same length. The page marks 3
months not checked whatever its check says: in the Dec 30 window test, 3-month
ranges held for 11 of 28 changes, and 8 more had too few later days.

Writes raw/what_if/what_if_<date>.json, which stays on the runner (the repo
is public; Sharadar data is for personal use behind the private site).

    python scripts/what_if_data.py [--scores CSV] [--sections DIR] [--no-prices]
"""
from __future__ import annotations

import argparse
import bisect
import csv
import datetime as dt
import json
import os
import re
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

OUT_DIR = ROOT / "raw" / "what_if"
CACHE = ROOT / "raw" / "what_if_cache"
MVP_LIST = ROOT / "config" / "mvp_list.csv"
FRENCH49 = ROOT / "data" / "french" / "industry49_daily_vw.csv"
FF = ROOT / "data" / "french" / "ff_factors_daily.csv"
DGS2 = ROOT / "data" / "fred" / "DGS2.csv"
FOMC = ROOT / "data" / "events" / "fomc_decisions.csv"
PRINTS = ROOT / "data" / "events" / "release_first_prints.csv"
MARKET_EVENTS = ROOT / "data" / "events" / "pull" / "market_events.csv"
RESULTS = ROOT / "raw" / "company_results"
SECTIONS = ROOT / "raw" / "sections"

START = "1994-01-01"
SPLIT = "2010-01-01"          # range and lean checks: build before, test from
MIN_DAYS = 10                 # fewer past days in a step: pool with the next step down
MIN_TEST = 20                 # fewer later days: the range can't be checked
RANGE_OK = (0.75, 0.90)
ORDINARY_N = 3000             # ordinary days kept per stock or group (evenly spaced)
WINDOWS = {"1m": 21, "3m": 63}  # longer windows, in trading days from the day of the news
WINDOW_ORDINARY_N = 1000      # ordinary stretches kept per window (evenly spaced starts)
PRICE_CACHE_DAYS = 6          # refresh the filtered Sharadar copy after this many days

# MVP list group -> French 49 portfolio, and how the page names it.
GROUP49 = {"Chips": "Chips", "Chip equipment": "Chips", "Electronic parts": "Chips",
           "Hardware and storage": "Hardw", "Networking": "Hardw",
           "Software": "Softw", "IT services": "BusSv", "Internet platforms": "BusSv"}
GROUP_NAME = {"Chips": "chips and electronics companies", "Hardw": "computer and hardware companies",
              "Softw": "software companies", "BusSv": "business services and internet companies"}

# Each change: steps from mild to severe. "days" is the window in trading
# days from the day of the news (1: that day; 2: that day and the next).
CHANGES = {
    "rates":     {"days": 1, "dirs": ["up", "down"]},
    "inflation": {"days": 1, "dirs": ["hot", "cool"]},
    "tariffs":   {"days": 2, "dirs": ["new", "deal"]},
    "oil":       {"days": 2, "dirs": ["jump", "drop"]},
    "war":       {"days": 2, "dirs": ["shock"]},
}
STEPS = ["little", "lot", "extreme"]


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def latest(folder: Path, pattern: str) -> Path | None:
    files = sorted(folder.glob(pattern)) if folder.exists() else []
    return files[-1] if files else None


# ------------------------------------------------------------ event days --

def event_days() -> dict:
    """{change: {direction: {step: [day0, ...]}}} with each step's size rule."""
    out: dict = {c: {d: {s: [] for s in STEPS} for d in v["dirs"]} for c, v in CHANGES.items()}
    sizes: dict = {}
    # Rates: the 2-year Treasury yield's move on a Fed decision day.
    y2 = {r["date"]: float(r["value"]) for r in read_csv(DGS2) if r["value"] not in ("", ".")}
    ydays = sorted(y2)
    for r in read_csv(FOMC):
        d = r["date"]
        if d < START or d not in y2:
            continue
        i = bisect.bisect_left(ydays, d)
        if i == 0:
            continue
        bp = (y2[d] - y2[ydays[i - 1]]) * 100
        a = abs(bp)
        step = None if a < 5 else "little" if a < 10 else "lot" if a < 20 else "extreme"
        if step:
            out["rates"]["up" if bp > 0 else "down"][step].append(d)
    sizes["rates"] = {"little": "0.05 to 0.10 points", "lot": "0.10 to 0.20 points",
                      "extreme": "0.20 points or more"}
    # Inflation: core CPI for the month as first printed, minus its trend.
    for r in read_csv(PRINTS):
        if r["series_id"] != "CPILFESL" or not r["data_surprise_pp"] or r["release_date"] < START:
            continue
        s = float(r["data_surprise_pp"])
        a = abs(s)
        step = None if a < 0.05 else "little" if a < 0.1 else "lot" if a < 0.2 else "extreme"
        if step:
            out["inflation"]["hot" if s > 0 else "cool"][step].append(r["release_date"])
    sizes["inflation"] = {"little": "0.05 to 0.1 points", "lot": "0.1 to 0.2 points",
                          "extreme": "0.2 points or more"}
    # Market-wide events from the committed event data.
    for r in read_csv(MARKET_EVENTS):
        if r.get("role") != "main" or r["date"] < START:
            continue
        typ, sub, d = r["type"], r["subtype"], r["day0"]
        if typ.startswith("Trade"):
            if "uncertainty" in sub:
                continue
            if sub == "trade agreement":
                out["tariffs"]["deal"]["little"].append(d)
            elif re.search(r"232|301|executive", sub):
                out["tariffs"]["new"]["lot"].append(d)
            else:
                out["tariffs"]["new"]["little"].append(d)
        elif typ.startswith("Energy"):
            m = re.search(r"([+-]?\d+(?:\.\d+)?)% in a day", r["detail"])
            if not m:
                continue
            a = abs(float(m.group(1)))
            step = "little" if a < 8 else "lot" if a < 12 else "extreme"
            out["oil"]["jump" if "jump" in sub else "drop"][step].append(d)
        elif typ.startswith("Geopolitical"):
            m = re.search(r"above (\d+(?:\.\d+)?)%", r["detail"])
            p = float(m.group(1)) if m else 0.0
            step = "lot" if ("escalation" in sub or p >= 99) else "little"
            out["war"]["shock"][step].append(d)
    sizes["tariffs"] = {"little": "a routine tariff action", "lot": "a Section 232 or 301 action, or a tariff executive order"}
    sizes["oil"] = {"little": "under 8% in a day", "lot": "8 to 12% in a day", "extreme": "12% or more in a day"}
    sizes["war"] = {"little": "a jump in the geopolitical risk index to its top 5% of days",
                    "lot": "its top 1% of days, or an escalation inside a running shock"}
    for c in out:
        for dname in out[c]:
            for s in STEPS:
                out[c][dname][s] = sorted(set(out[c][dname][s]))
    return {"days": out, "sizes": sizes}


def pooled(steps: dict) -> dict:
    """Each step's days, pooled with milder steps while it has too few.
    {step: {"days": [...], "pooled": bool, "own": n_own_step_days}}"""
    res = {}
    for k, s in enumerate(STEPS):
        own = steps.get(s, [])
        if not own and k > 0 and not any(steps.get(x) for x in STEPS[k:]):
            continue                    # step doesn't exist for this change
        days, j, up = list(own), k, k
        while len(days) < MIN_DAYS and j > 0:
            j -= 1
            days = sorted(set(days) | set(steps.get(STEPS[j], [])))
        while len(days) < MIN_DAYS and up < len(STEPS) - 1 and steps.get(STEPS[up + 1]):
            up += 1                     # the mildest step pools with the next one up
            days = sorted(set(days) | set(steps.get(STEPS[up], [])))
        if days:
            res[s] = {"days": days, "pooled": j < k or up > k, "own": len(own)}
    return res


# ---------------------------------------------------------------- moves --

class Series:
    """Daily returns (as fractions) for one stock or group."""

    def __init__(self, dates: list[str], rets: list[float]):
        self.dates, self.rets = dates, rets
        self.ix = {d: i for i, d in enumerate(dates)}

    def window(self, day0: str, days: int) -> float | None:
        i = bisect.bisect_left(self.dates, day0)
        if i >= len(self.dates) or (dt.date.fromisoformat(self.dates[i]) -
                                    dt.date.fromisoformat(day0)).days > 5:
            return None
        if i + days > len(self.dates):
            return None
        tot = 1.0
        for j in range(i, i + days):
            tot *= 1 + self.rets[j]
        return tot - 1

    def ordinary(self, n: int = ORDINARY_N) -> list[float]:
        idx = [i for i, d in enumerate(self.dates) if d >= START]
        if not idx:
            return []
        step = max(1, len(idx) // n)
        return [round(self.rets[i], 5) for i in idx[::step]][:n]

    def ordinary_window(self, days: int, n: int = WINDOW_ORDINARY_N) -> list[float]:
        """Moves over any `days` trading days in a row since START, from n
        evenly spaced starts."""
        idx = [i for i, d in enumerate(self.dates) if d >= START and i + days <= len(self.dates)]
        if not idx:
            return []
        step = max(1, len(idx) // n)
        out = []
        for i in idx[::step][:n]:
            tot = 1.0
            for j in range(i, i + days):
                tot *= 1 + self.rets[j]
            out.append(round(tot - 1, 5))
        return out


def french49() -> dict[str, Series]:
    rows = read_csv(FRENCH49)
    out = {}
    for g in set(GROUP49.values()):
        ds, rs = [], []
        for r in rows:
            v = r.get(g)
            if r["date"] < "1990-01-01" or v in (None, "", "-99.99", "-999"):
                continue
            ds.append(r["date"])
            rs.append(float(v) / 100)
        out[g] = Series(ds, rs)
    return out


def quantile(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[max(0, min(len(xs) - 1, int(round(p * (len(xs) - 1)))))]


def checks(series: Series, steps_by_dir: dict, days: int) -> dict:
    """Range and lean checks for one change and direction, all steps pooled
    (as in the Dec 30 design check)."""
    allday = sorted({d for s in steps_by_dir.values() for d in s})
    moves = [(d, series.window(d, days)) for d in allday]
    moves = [(d, m) for d, m in moves if m is not None]
    tr = [m for d, m in moves if d < SPLIT]
    te = [m for d, m in moves if d >= SPLIT]
    out = {"train": len(tr), "test": len(te)}
    if len(tr) < 15 or len(te) < MIN_TEST:
        out.update(range_ok=False, lean_ok=False, why="too few days to check")
        return out
    lo, hi = quantile(tr, 0.1), quantile(tr, 0.9)
    inside = sum(lo <= m <= hi for m in te) / len(te)
    mtr, mte = st.median(tr), st.median(te)
    out.update(inside=round(inside, 3), range_ok=RANGE_OK[0] <= inside <= RANGE_OK[1],
               lean_ok=(mtr > 0) == (mte > 0) and abs(mtr) > 0 and abs(mte) > 0,
               median_train=round(mtr, 5), median_test=round(mte, 5))
    return out


def window_table(series: Series, steps_by_dir: dict, days: int, min_moves: int) -> dict:
    """Each step's moves over `days` trading days from the day of the news,
    and the checks for that window. A step with fewer than min_moves moves
    is left out (the page then uses the group's)."""
    st_out = {}
    for step, info in pooled(steps_by_dir).items():
        mv = [series.window(d, days) for d in info["days"]]
        mv = [round(m, 5) for m in mv if m is not None]
        st_out[step] = ({"moves": mv, "pooled": info["pooled"], "own_days": info["own"], **summary(mv)}
                        if mv and len(mv) >= min_moves else None)
    if min_moves > 1:
        st_out = {k: v for k, v in st_out.items() if v}
    return {"steps": st_out, "check": checks(series, steps_by_dir, days), "days": days}


def summary(xs: list[float]) -> dict:
    return {"n": len(xs), "mid": round(st.median(xs), 5), "lo": round(quantile(xs, 0.1), 5),
            "hi": round(quantile(xs, 0.9), 5)}


# ---------------------------------------------------- Sharadar (optional) --

def sharadar_copy(tickers: set[str], cache: Path = CACHE) -> tuple[dict, dict, str]:
    """(prices {ticker: [(date, closeadj)]}, fundamentals {ticker: [row]}, note).
    A filtered copy of the bulk tables, kept in raw/what_if_cache between runs."""
    cache.mkdir(parents=True, exist_ok=True)
    pc, fc = cache / "prices.csv", cache / "fundamentals.csv"
    fresh = pc.exists() and fc.exists() and \
        (time.time() - pc.stat().st_mtime) < PRICE_CACHE_DAYS * 86400
    note = "cached copy"
    if not fresh:
        key = os.environ.get("SHARADAR_API_KEY", "").strip()
        if not key:
            if not (pc.exists() and fc.exists()):
                return {}, {}, "no SHARADAR_API_KEY and no cached copy: group days only"
            note = "no key: older cached copy"
        else:
            import fetch_company_data as fcd   # noqa: E402
            t0 = time.time()
            p = fcd.download_table("stocks", key)
            header, rows = fcd.open_rows(p)
            ix = {h: i for i, h in enumerate(header)}
            with pc.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["ticker", "date", "closeadj"])
                for r in rows:
                    if len(r) < len(header):
                        continue
                    t = r[ix["ticker"]].upper()
                    if t in tickers:
                        w.writerow([t, r[ix["date"]][:10], r[ix["closeadj"]]])
            p.unlink(missing_ok=True)
            p = fcd.download_table("fundamentals", key)
            header, rows = fcd.open_rows(p)
            ix = {h: i for i, h in enumerate(header)}
            keep = ["ticker", "dimension", "calendardate", "datekey", "revenue", "netinc",
                    "pe", "marketcap"]
            with fc.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(keep)
                for r in rows:
                    if len(r) < len(header):
                        continue
                    if r[ix["ticker"]].upper() in tickers and r[ix["dimension"]] in ("ART", "MRT"):
                        # The direct API names the filing date "date"; older exports "datekey".
                        alias = {"datekey": "datekey" if "datekey" in ix else "date"}
                        w.writerow([r[ix[alias.get(k, k)]] if alias.get(k, k) in ix else "" for k in keep])
            p.unlink(missing_ok=True)
            del key
            note = f"fresh copy ({time.time() - t0:,.0f}s)"
    prices, funds = defaultdict(list), defaultdict(list)
    for r in read_csv(pc):
        try:
            prices[r["ticker"]].append((r["date"], float(r["closeadj"])))
        except ValueError:
            pass
    for r in read_csv(fc):
        funds[r["ticker"]].append(r)
    for t in prices:
        prices[t].sort()
    return prices, funds, note


def stock_series(px: list[tuple[str, float]]) -> Series | None:
    if len(px) < 260:
        return None
    ds, rs = [], []
    for (d0, c0), (d1, c1) in zip(px, px[1:]):
        if c0 > 0 and c1 > 0:
            ds.append(d1)
            rs.append(c1 / c0 - 1)
    return Series(ds, rs)


def num(x) -> float | None:
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def valuation(rows: list[dict], px: list[tuple[str, float]]) -> dict | None:
    """Price to earnings now and over 10 years, net margin and market value,
    from Sharadar's trailing-twelve-month rows (as reported, ART)."""
    art = sorted((r for r in rows if r["dimension"] == "ART" and r.get("datekey")),
                 key=lambda r: r["datekey"])
    if not art:
        return None
    last = art[-1]
    rev, ni, mc = num(last["revenue"]), num(last["netinc"]), num(last["marketcap"])
    if not rev or rev <= 0 or ni is None or not mc or mc <= 0:
        return None
    # Market value today: the latest market value moved by the price since.
    now_mc = mc
    if px:
        d0 = last["datekey"][:10]
        i = bisect.bisect_right([d for d, _ in px], d0) - 1
        if 0 <= i < len(px) and px[i][1] > 0:
            now_mc = mc * px[-1][1] / px[i][1]
    out = {"revenue_ttm": rev, "netinc_ttm": ni, "net_margin": ni / rev,
           "market_value": now_mc, "price_date": px[-1][0] if px else last["datekey"][:10]}
    if ni <= 0:
        out["pe_now"] = None
        return out
    out["pe_now"] = now_mc / ni
    cutoff = (dt.date.fromisoformat(last["datekey"][:10]) - dt.timedelta(days=3653)).isoformat()
    hist = [(r["datekey"][:4], num(r["pe"])) for r in art if r["datekey"][:10] >= cutoff]
    hist = [(y, p) for y, p in hist if p and 0 < p < 1000]
    if len(hist) >= 8:
        by_year = defaultdict(list)
        for y, p in hist:
            by_year[y].append(p)
        lows = [min(v) for v in by_year.values()]
        pes = [p for _, p in hist]
        # A cheaper stock: never above today's price to earnings.
        cap = out["pe_now"]
        out["pe_steps"] = {"little": round(min(st.median(pes), cap), 1),
                           "lot": round(min(st.median(lows), cap), 1),
                           "extreme": round(min(min(pes), cap), 1)}
        out["pe_years"] = len(by_year)
    return out


def growth_steps(sec: dict, now: float | None) -> dict | None:
    """Sales growth steps from the company's yearly revenue since 2011
    (SEC): its usual slowdown, its third slowest year and its slowest."""
    years = sorted((y for y in (sec.get("financials") or {}).get("years", [])
                    if y.get("revenue")), key=lambda y: y["end"])
    g = []
    for a, b in zip(years, years[1:]):
        if a["revenue"] and a["revenue"] > 0:
            g.append((b.get("fy") or int(b["end"][:4]), b["revenue"] / a["revenue"] - 1))
    if len(g) < 4 or now is None:
        return None
    vals = sorted(x for _, x in g)
    drops = [a[1] - b[1] for a, b in zip(g, g[1:]) if b[1] < a[1]]
    usual = st.median(drops) if drops else 0.05
    slowest_year, slowest = min(g, key=lambda x: x[1])
    steps = {"little": now - usual, "lot": vals[2], "extreme": slowest}
    # A slowdown never reads as faster growth than today.
    steps = {k: round(min(v, now), 4) for k, v in steps.items()}
    return {"now": round(now, 4), "steps": steps, "slowest_year": slowest_year,
            "years": len(g), "since": g[0][0]}


# ------------------------------------------------------------------ main --

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, help="company results CSV (default: latest)")
    ap.add_argument("--sections", type=Path, help="sections JSON or folder (default: latest)")
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--no-prices", action="store_true", help="skip Sharadar (group days only)")
    ap.add_argument("--asof")
    ap.add_argument("--cache", type=Path, default=CACHE,
                    help="folder for the filtered Sharadar copy (default raw/what_if_cache)")
    a = ap.parse_args()
    today = a.asof or dt.datetime.now(dt.timezone.utc).date().isoformat()

    mvp = {r["ticker"]: r for r in read_csv(MVP_LIST)}
    scores_path = a.scores or latest(RESULTS, "company_scores_*.csv")
    scores = {r["ticker"]: r for r in read_csv(scores_path)} if scores_path else {}
    sec_path = a.sections
    if sec_path is None or sec_path.is_dir():
        sec_path = latest(sec_path or SECTIONS, "sections_*.json")
    sections = json.loads(sec_path.read_text())["companies"] if sec_path and sec_path.exists() else {}

    ev = event_days()
    groups = french49()
    prices, funds, note = ({}, {}, "skipped (--no-prices)") if a.no_prices else \
        sharadar_copy({t.replace("-", ".") for t in mvp} | set(mvp), a.cache)
    print(f"Sharadar: {note}; prices for {len(prices)} tickers")

    # Group-level tables (shared by every stock in the group).
    gdata = {}
    for g, s in groups.items():
        gd = {"name": GROUP_NAME[g], "ordinary": s.ordinary(),
              "ordinary_w": {w: s.ordinary_window(n) for w, n in WINDOWS.items()}, "changes": {}}
        for c, spec in CHANGES.items():
            gd["changes"][c] = {}
            for dname in spec["dirs"]:
                gd["changes"][c][dname] = dict(
                    window_table(s, ev["days"][c][dname], spec["days"], 1),
                    w={w: window_table(s, ev["days"][c][dname], n, 1) for w, n in WINDOWS.items()})
        gdata[g] = gd

    companies = {}
    for t, row in mvp.items():
        g = GROUP49.get(row["group"], "BusSv")
        px = prices.get(t) or prices.get(t.replace("-", ".")) or []
        ser = stock_series(px)
        entry = {"group": g, "own_prices": bool(ser), "changes": {}}
        if ser:
            entry["ordinary"] = ser.ordinary()
            entry["ordinary_w"] = {w: ser.ordinary_window(n) for w, n in WINDOWS.items()}
            for c, spec in CHANGES.items():
                entry["changes"][c] = {}
                for dname in spec["dirs"]:
                    entry["changes"][c][dname] = dict(
                        window_table(ser, ev["days"][c][dname], spec["days"], MIN_DAYS),
                        w={w: window_table(ser, ev["days"][c][dname], n, MIN_DAYS)
                           for w, n in WINDOWS.items()})
        sc = scores.get(t, {})
        now = num(sc.get("rev_growth_value"))
        entry["growth"] = growth_steps(sections.get(t) or sections.get(t.replace("-", ".")) or {}, now)
        f = funds.get(t) or funds.get(t.replace("-", ".")) or []
        entry["valuation"] = valuation(f, px) if f else None
        companies[t] = entry

    a.out.mkdir(parents=True, exist_ok=True)
    out = {"asof": today, "sharadar": note, "min_days": MIN_DAYS, "range_ok": RANGE_OK,
           "split": SPLIT, "sizes": ev["sizes"], "windows": WINDOWS,
           "event_counts": {c: {d: {s: len(v) for s, v in ev["days"][c][d].items()}
                                for d in ev["days"][c]} for c in ev["days"]},
           "groups": gdata, "companies": companies}
    path = a.out / f"what_if_{today}.json"
    path.write_text(json.dumps(out), encoding="utf-8")
    own = sum(1 for c in companies.values() if c["own_prices"])
    val = sum(1 for c in companies.values() if c.get("valuation") and c["valuation"].get("pe_now"))
    gro = sum(1 for c in companies.values() if c.get("growth"))
    print(f"What if data for {len(companies)} companies: own price days {own}, "
          f"growth steps {gro}, price to earnings {val} -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
