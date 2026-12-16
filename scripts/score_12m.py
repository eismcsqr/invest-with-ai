"""Free test of a 0 to 100 stock score: the expected 12-month performance rank.

Kshitij's definition (Dec 12): sub-scores, such as financial health against
peers, feed one stock score; the stock score is the stock's expected
performance over the next 12 months as a percentile out of 100 (100 = expected
best of all stocks, 99 = top 1%). This script tests whether any such rank,
built only from what we hold on the runner, lines up with what stocks then did.

It reuses the score-test harness (scripts/score_harness.py) panel: EDGAR
fundamentals run through the Basic method at each quarter end from Dec 2011,
with Sharadar prices on the runner for returns. Changes for a 12-month score:

- Outcome: the return over the next 364 days, minus the median of the
  company's detailed group, winsorized at 1% and 99%. Delisting stress as in
  the harness (-30% for a company that stopped trading).
- Walk-forward gap: a fitted method scoring quarter i learns only from
  quarters i-5 and earlier, whose 12-month returns had fully ended a quarter
  before. Fitted methods sit out the first 20 quarters.
- One price input, momentum: the return from 12 months to 1 month before the
  quarter end (prices before the scoring date only).
- Universes: all US filers tested; tech, the four French groups that hold
  software, computers, chips and measuring equipment (about 1,050 active
  filers); the 81 companies on the MVP list (config/mvp_list.csv, today's
  list, so it carries survivor bias); and S&P 500 members on each date.

Methods. Baselines: today's Basic score, capital use alone, random scores.
Candidates (3 of the harness's 10 tries): an equal-weight average of the three
sub-scores, momentum alone, and a walk-forward ridge model on the sub-scores
plus momentum. Each becomes a 0 to 100 score: its percentile among all US
filers tested that quarter.

Evals, per quarter and averaged with block-bootstrap ranges (blocks of four
quarters, because 12-month returns overlap):
- rank correlation of score with later 12-month relative return
- spread: average return of the top fifth minus the bottom fifth
- bands: average return in each fifth, which should rise in order
- top-tenth hit rate: share of scores of 90 or more that beat their group
- stability: score against itself a quarter earlier
- paired gain over today's score, with a Benjamini-Hochberg check at 10%

Locked period: quarter ends from Sep 2023 whose 12 months have ended. The
finalist is fixed in advance as the candidate with the highest development
rank correlation in tech; it and today's score are read on the locked
quarters once, and the log refuses a second opening.

Pass rule, written before any run: the finalist's locked rank correlation in
tech is above zero across its range, and its development gain over today's
score in tech passes the false-discovery check. The MVP reading is reported
but, with about 80 names a quarter, can't pass or fail on its own.

Writes summaries only to data/company/harness_12m/. No ticker, per-company
score or per-company return is written (public repository, Sharadar's
personal licence).

    python scripts/score_12m.py
"""
from __future__ import annotations

import csv
import datetime as dt
import math
import os
import random
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_check as cc        # noqa: E402
import company_measures as cm     # noqa: E402
import edgar_compare as ec        # noqa: E402
import score_harness as sh        # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "company" / "harness_12m"
MVP_FILE = ROOT / "config" / "mvp_list.csv"

HORIZON = 364
TRAIN_GAP = 5
LOCK_FROM = sh.LOCK_FROM
TECH_GROUPS = {"Business Services", "Computers", "Electronic Equipment",
               "Measuring and Control Equipment"}
FACTORS = ["growth", "profitability", "capital"]
RIDGE_LAMBDA = 50.0
BLOCK = 4
BOOT = 2000
MOM_FROM, MOM_TO = 365, 30            # momentum: 12 months to 1 month before
UNIVERSES = [("all", "All US filers"), ("tech", "Tech groups"),
             ("mvp", "MVP list (81)"), ("sp", "S&P 500 members")]
MIN_N = {"all": 50, "tech": 50, "mvp": 25, "sp": 50}


def mvp_tickers(path: Path = MVP_FILE) -> set:
    if not path.exists():
        return set()
    with path.open() as f:
        return {r["ticker"].strip() for r in csv.DictReader(f) if r.get("ticker")}


# -------------------------------------------------------------------- panel --

def momentum(data, t: str, asof: int):
    a = cm.close_on(data, t, asof - MOM_FROM)
    b = cm.close_on(data, t, asof - MOM_TO)
    if not a or not b or b[0] <= a[0] or asof - MOM_FROM - a[0] > cm.LISTED_DAYS:
        return None
    return b[1] / a[1] - 1


def load_panel() -> tuple[list, dict]:
    """The harness panel with 12-month outcomes and a momentum feature."""
    cc.HORIZON = HORIZON                  # forward_return and the panel's last date
    base = sh.build_quarter

    def build(data, res, asof, members):
        q = base(data, res, asof, members)
        for t, f in q["features"].items():
            f["mom"] = momentum(data, t, asof)
        return q

    sh.build_quarter = build
    try:
        return sh.load_panel(sh.FIRST_DATE)
    finally:
        sh.build_quarter = base


# ------------------------------------------------------------------ methods --

class View:
    """What a method sees at quarter i: that quarter's features, and the
    quarters whose 12-month returns ended at least a quarter before."""

    def __init__(self, panel: list, i: int):
        self.index, self.date = i, panel[i]["date"]
        self.today = panel[i]["features"]
        self._panel = panel

    def past(self) -> list:
        stop = max(0, self.index - TRAIN_GAP + 1)
        return [(q["date"], q["features"], q["outcomes"]) for q in self._panel[:stop]]


class Method:
    def __init__(self, key, label, fn, fitted=False, baseline=False):
        self.key, self.label, self.fn = key, label, fn
        self.fitted, self.baseline = fitted, baseline

    def scores(self, v: View) -> dict:
        if self.fitted and v.index < sh.WARMUP:
            return {}
        return self.fn(v)


def scored(v: View):
    return [(t, f) for t, f in v.today.items() if f["score"] is not None]


def m_current(v):
    return {t: f["score"] for t, f in scored(v)}


def m_capital(v):
    return {t: f["fpct"]["capital"] for t, f in scored(v) if "capital" in f["fpct"]}


def m_none(v):
    rng = random.Random(v.date.isoformat())
    return {t: rng.random() for t, _ in sorted(scored(v))}


def m_equal(v):
    out = {}
    for t, f in scored(v):
        xs = [f["fpct"][k] for k in FACTORS if k in f["fpct"]]
        if len(xs) >= 2:
            out[t] = statistics.mean(xs)
    return out


def m_momentum(v):
    return {t: f["mom"] for t, f in scored(v) if f.get("mom") is not None}


def pct_within(vals: dict) -> dict:
    """{ticker: 0..100} mid-rank percentile within one quarter."""
    items = sorted(vals.items())
    rs = sh.mid_ranks([x for _, x in items])
    return {t: 100 * r for (t, _), r in zip(items, rs)}


def design(features: dict) -> dict:
    """Ridge inputs per ticker: the three sub-scores (missing = 50) and the
    momentum percentile, centred at 0 and scaled to about -1..1."""
    mom = pct_within({t: f["mom"] for t, f in features.items()
                      if f["score"] is not None and f.get("mom") is not None})
    out = {}
    for t, f in features.items():
        if f["score"] is None:
            continue
        row = [(f["fpct"].get(k, 50.0) - 50) / 50 for k in FACTORS]
        row.append((mom.get(t, 50.0) - 50) / 50)
        out[t] = row
    return out


def solve(a: list, b: list) -> list:
    """Gaussian elimination for a small symmetric system."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        if abs(m[c][c]) < 1e-12:
            return [0.0] * n
        for r in range(n):
            if r != c:
                k = m[r][c] / m[c][c]
                for j in range(c, n + 1):
                    m[r][j] -= k * m[c][j]
    return [m[i][n] / m[i][i] for i in range(n)]


def m_ridge(v):
    k = len(FACTORS) + 1
    xtx = [[0.0] * k for _ in range(k)]
    xty = [0.0] * k
    for _, feats, outs in v.past():
        for t, row in design(feats).items():
            if t not in outs:
                continue
            y = outs[t][0]
            for i in range(k):
                xty[i] += row[i] * y
                for j in range(k):
                    xtx[i][j] += row[i] * row[j]
    for i in range(k):
        xtx[i][i] += RIDGE_LAMBDA
    w = solve(xtx, xty)
    return {t: sum(wi * xi for wi, xi in zip(w, row)) for t, row in design(v.today).items()}


CURRENT = Method("current", "Today's Basic score", m_current, baseline=True)
BASELINES = [CURRENT,
             Method("capital", "Capital use alone", m_capital, baseline=True),
             Method("none", "No signal (random scores)", m_none, baseline=True)]
CANDIDATES = [Method("equal", "Sub-scores, equal weight", m_equal),
              Method("momentum", "Momentum alone (12 to 1 months)", m_momentum),
              Method("ridge", "Ridge on sub-scores and momentum", m_ridge, fitted=True)]


# ------------------------------------------------------------------ measures --

def universe(q: dict, u: str, mvp: set) -> set:
    f = q["features"]
    if u == "all":
        return set(f)
    if u == "tech":
        return {t for t, x in f.items() if x["group"] in TECH_GROUPS}
    if u == "mvp":
        return set(f) & mvp
    return set(q["members"])


def quarter_measures(q: dict, score100: dict, u: str, mvp: set, which: int = 0) -> dict:
    keep = universe(q, u, mvp)
    rows = [(score100[t], q["outcomes"][t][which]) for t in keep if t in score100]
    out = {"n": float(len(rows))}
    if len(rows) < MIN_N[u]:
        return out
    out["rank_corr"] = ec.spearman([s for s, _ in rows], [x for _, x in rows])
    inner = sh.mid_ranks([s for s, _ in rows])
    bands = defaultdict(list)
    for r, (_, x) in zip(inner, rows):
        bands[1 + min(4, int(r * 5 + 1e-9))].append(x)
    for b, xs in bands.items():
        out[f"band{b}"] = statistics.mean(xs)
    if 1 in bands and 5 in bands:
        out["spread"] = out["band5"] - out["band1"]
    top = [x for s, x in rows if s >= 90]
    if len(top) >= 5:
        out["top10_hit"] = sum(x > 0 for x in top) / len(top)
    return out


def evaluate(panel: list, methods: list, idx: list, mvp: set) -> dict:
    """{method: {universe: {measure: [(date, value)]}}} plus stability and
    stress series, over the quarters in idx."""
    res = {}
    for m in methods:
        series = defaultdict(lambda: defaultdict(list))
        prev = None
        for i in idx:
            q = panel[i]
            raw = m.scores(View(panel, i))
            if not raw:
                prev = None
                continue
            s100 = pct_within(raw)
            for u, _ in UNIVERSES:
                for k, val in quarter_measures(q, s100, u, mvp).items():
                    if val is not None:
                        series[u][k].append((q["date"], val))
                st = quarter_measures(q, s100, u, mvp, which=1).get("rank_corr")
                if st is not None:
                    series[u]["rank_corr_stress"].append((q["date"], st))
                if prev is not None and prev[0] == i - 1:
                    common = sorted(universe(q, u, mvp) & set(s100) & set(prev[1]))
                    if len(common) >= MIN_N[u]:
                        series[u]["stability"].append(
                            (q["date"], ec.spearman([s100[t] for t in common],
                                                    [prev[1][t] for t in common])))
            prev = (i, s100)
        res[m.key] = series
    return res


def summ(series: list, seed: int = 1) -> dict:
    """Mean, block-bootstrap 95% range and p-value (blocks of BLOCK quarters,
    since overlapping 12-month returns make neighbouring quarters alike)."""
    xs = [x for _, x in sorted(series)]
    out = {"quarters": len(xs)}
    if len(xs) < 4:
        return out
    m = statistics.mean(xs)
    rng = random.Random(seed)
    nb = math.ceil(len(xs) / BLOCK)
    starts = list(range(len(xs) - BLOCK + 1)) or [0]
    boots = []
    for _ in range(BOOT):
        smp = []
        for _ in range(nb):
            s = rng.choice(starts)
            smp.extend(xs[s:s + BLOCK])
        boots.append(statistics.mean(smp[:len(xs)]))
    boots.sort()
    centred = [b - m for b in boots]
    p = sum(abs(c) >= abs(m) for c in centred) / BOOT
    out.update(mean=m, low=boots[int(0.025 * BOOT)], high=boots[int(0.975 * BOOT)],
               p=max(p, 1 / BOOT), hit=sum(x > 0 for x in xs) / len(xs))
    return out


def paired(res: dict, key: str, u: str, meas: str = "rank_corr") -> dict:
    a = dict(res[key][u].get(meas, []))
    b = dict(res["current"][u].get(meas, []))
    return summ([(d, a[d] - b[d]) for d in a if d in b])


def finalist(res: dict) -> str:
    """Fixed in advance: the candidate with the highest development rank
    correlation in tech."""
    best = max(CANDIDATES, key=lambda m: summ(res[m.key]["tech"].get("rank_corr", []))
               .get("mean", -9))
    return best.key


# ------------------------------------------------------------------ outputs --

def fmt(x, nd=4):
    return "" if x is None else f"{x:.{nd}f}"


def f3(x):
    return "–" if x is None else f"{x:+.3f}"


def pc(x):
    return "–" if x is None else f"{100 * x:+.1f}%"


def sh_(x):
    return "–" if x is None else f"{100 * x:.0f}%"


def summary_rows(window: str, res: dict, methods: list) -> list:
    rows = []
    for m in methods:
        for u, _ in UNIVERSES:
            for meas, s in sorted(res[m.key][u].items()):
                st = summ(s)
                rows.append([window, m.key, u, meas, st.get("quarters"), fmt(st.get("mean")),
                             fmt(st.get("low")), fmt(st.get("high")), fmt(st.get("hit")),
                             fmt(st.get("p"))])
    return rows


def open_locked(out: Path, panel: list, key: str, methods: list, mvp: set):
    path = out / "locked_log_12m.csv"
    if path.exists() and len(path.read_text().strip().splitlines()) > 1:
        print("The 12-month locked quarters were already opened once; not opened again.")
        return None
    idx = [i for i, q in enumerate(panel) if q["date"] >= LOCK_FROM]
    if not idx:
        return None
    by = {m.key: m for m in methods}
    res = evaluate(panel, [CURRENT, by[key]], idx, mvp)
    rows = []
    for mk in ("current", key):
        for u, _ in UNIVERSES:
            for meas in ("rank_corr", "spread", "top10_hit", "n"):
                st = summ(res[mk][u].get(meas, []))
                rows.append([dt.date.today().isoformat(), key, mk, u, meas, st.get("quarters"),
                             fmt(st.get("mean")), fmt(st.get("low")), fmt(st.get("high"))])
    sh.write_csv(out, "locked_log_12m.csv", ["opened", "finalist", "method", "universe",
                                             "measure", "quarters", "mean", "low", "high"], rows)
    return res, [panel[i]["date"] for i in idx]


def log_run(out: Path, run_id: str, res: dict, methods: list, window: str, bh_pass: set):
    path = out / "test_log_12m.csv"
    head = ["run", "method", "baseline", "window", "quarters", "rank_corr_all",
            "rank_corr_tech", "rank_corr_mvp", "gain_tech", "passes_false_discovery_check"]
    old = []
    if path.exists():
        with path.open() as f:
            old = [r for r in list(csv.reader(f))[1:] if r and r[0] != run_id]
    new = []
    for m in methods:
        g = {} if m is CURRENT else paired(res, m.key, "tech")
        new.append([run_id, m.key, "yes" if m.baseline else "no", window,
                    summ(res[m.key]["all"].get("rank_corr", [])).get("quarters"),
                    fmt(summ(res[m.key]["all"].get("rank_corr", [])).get("mean")),
                    fmt(summ(res[m.key]["tech"].get("rank_corr", [])).get("mean")),
                    fmt(summ(res[m.key]["mvp"].get("rank_corr", [])).get("mean")),
                    fmt(g.get("mean")),
                    "" if m is CURRENT else ("yes" if (m.key, "tech") in bh_pass else "no")])
    sh.write_csv(out, "test_log_12m.csv", head, old + new)


def report(out, panel, methods, dev, res, gains, bh_pass, fin, locked, meta, mvp_n):
    dev_dates = [panel[i]["date"] for i in dev]
    L = ["# 12-month stock score test", "",
         f"Run: {dt.date.today()}. Code: scripts/score_12m.py. Question: does a 0 to 100 "
         "rank of expected 12-month performance line up with what stocks then did?", "",
         "Outcome: return over the next 12 months minus the company's detailed group "
         "median. Each method's score is turned into a 0 to 100 percentile among all US "
         "filers tested that quarter. Ranges are 95% block-bootstrap (blocks of four "
         "quarters, since 12-month returns overlap).", "",
         f"Development: {len(dev_dates)} quarter ends, {dev_dates[0]} to {dev_dates[-1]}. "
         f"MVP list: {mvp_n} tickers (today's list, so survivor bias). "
         f"S&P 500 members: {meta.get('sp_source', '')}.", "",
         "## Development quarters", ""]
    for u, title in UNIVERSES:
        L += [f"### {title}", "",
              "| Method | Rank correlation | Range | Top fifth minus bottom | "
              "90+ beat group | Stability | Typical count |", "|---|---|---|---|---|---|---|"]
        for m in methods:
            s = res[m.key][u]
            rc = summ(s.get("rank_corr", []))
            n = summ(s.get("n", [])).get("mean")
            L.append(f"| {m.label} | {f3(rc.get('mean'))} | {f3(rc.get('low'))} to "
                     f"{f3(rc.get('high'))} | {pc(summ(s.get('spread', [])).get('mean'))} | "
                     f"{sh_(summ(s.get('top10_hit', [])).get('mean'))} | "
                     f"{f3(summ(s.get('stability', [])).get('mean'))} | "
                     f"{'–' if n is None else f'{n:,.0f}'} |")
        L += ["", "Average 12-month relative return by fifth of score, lowest to highest:", "",
              "| Method | 1 | 2 | 3 | 4 | 5 |", "|---|---|---|---|---|---|"]
        for m in methods:
            L.append(f"| {m.label} | " + " | ".join(
                pc(summ(res[m.key][u].get(f"band{b}", [])).get("mean")) for b in range(1, 6))
                + " |")
        L.append("")
    L += ["## Paired with today's score (development)", "",
          "Rank correlation gain each quarter, same companies. False-discovery check: "
          "Benjamini-Hochberg at 10% across every candidate and universe.", "",
          "| Method | Universe | Gain | Range | Passes check |", "|---|---|---|---|---|"]
    for m in CANDIDATES:
        for u, title in UNIVERSES:
            g = gains[(m.key, u)]
            L.append(f"| {m.label} | {title} | {f3(g.get('mean'))} | {f3(g.get('low'))} to "
                     f"{f3(g.get('high'))} | {'Yes' if (m.key, u) in bh_pass else 'No'} |")
    L += ["", "## Locked quarters", "",
          f"Finalist, fixed in advance as the best development tech rank correlation: "
          f"**{next(m.label for m in methods if m.key == fin)}**.", ""]
    verdict = "not decided"
    if locked is None:
        L.append("Not opened in this run (already opened once, or no locked quarter has a "
                 "finished 12 months). See locked_log_12m.csv.")
    else:
        lres, ldates = locked
        L += [f"Opened once: {len(ldates)} quarter ends, {ldates[0]} to {ldates[-1]}.", "",
              "| Method | Universe | Rank correlation | Range | Top fifth minus bottom |",
              "|---|---|---|---|---|"]
        for mk in ("current", fin):
            label = next(m.label for m in methods if m.key == mk)
            for u, title in UNIVERSES:
                rc = summ(lres[mk][u].get("rank_corr", []))
                L.append(f"| {label} | {title} | {f3(rc.get('mean'))} | {f3(rc.get('low'))} "
                         f"to {f3(rc.get('high'))} | "
                         f"{pc(summ(lres[mk][u].get('spread', [])).get('mean'))} |")
        rc = summ(lres[fin]["tech"].get("rank_corr", []))
        ok = (rc.get("low") or -1) > 0 and (fin, "tech") in bh_pass
        verdict = "passes" if ok else "does not pass"
        L += ["", f"Pass rule (locked tech rank correlation above zero across its range, and "
              f"a development gain in tech that passes the false-discovery check): "
              f"**{verdict}**."]
    L += ["", "## Notes", "",
          f"- Walk-forward: a fitted method learns only from quarters {TRAIN_GAP} or more "
          f"back; it sits out the first {sh.WARMUP} quarters.",
          "- Momentum uses prices up to a month before the scoring date. No valuation "
          "input yet: market value needs a licensed price source to show, and it is the "
          "next input to test.",
          "- Tech groups: Business services and software, Computers, Chips and electronics, "
          "Measuring equipment. Business services also holds some non-tech firms.",
          "- Per-company scores and returns stay on the runner; only these summaries are "
          f"committed. Candidates tried: {len(CANDIDATES)}."]
    (out / "REPORT_12M.md").write_text("\n".join(L) + "\n")
    return verdict


def run_all(panel: list, out: Path, meta: dict, run_id: str, mvp: set) -> dict:
    sh.TRAIN_GAP = TRAIN_GAP
    methods = BASELINES + CANDIDATES
    dev = [i for i, q in enumerate(panel) if q["date"] < LOCK_FROM]
    if not dev:
        raise SystemExit("No development quarters.")
    res = evaluate(panel, methods, dev, mvp)
    gains = {(m.key, u): paired(res, m.key, u) for m in CANDIDATES for u, _ in UNIVERSES}
    bh_pass = {k for k in cc.bh({k: g.get("p") for k, g in gains.items()})
               if (gains[k].get("mean") or 0) > 0}
    window = f"{panel[dev[0]]['date']} to {panel[dev[-1]]['date']}"
    sh.write_csv(out, "summary_12m.csv",
                 ["window", "method", "universe", "measure", "quarters", "mean", "low",
                  "high", "share_of_quarters_positive", "p"],
                 summary_rows(window, res, methods))
    sh.write_csv(out, "counts_12m.csv",
                 ["quarter_end", "window", "tested_all_us", "tech", "mvp", "sp500_members"],
                 [[q["date"].isoformat(), "development" if q["date"] < LOCK_FROM else "locked",
                   len(q["features"]), len(universe(q, "tech", mvp)),
                   len(universe(q, "mvp", mvp)), len(q["members"])] for q in panel])
    log_run(out, run_id, res, methods, window, bh_pass)
    fin = finalist(res)
    locked = open_locked(out, panel, fin, methods, mvp)
    verdict = report(out, panel, methods, dev, res, gains, bh_pass, fin, locked, meta,
                     len(mvp))
    return {"res": res, "gains": gains, "bh_pass": bh_pass, "finalist": fin,
            "locked": locked, "verdict": verdict}


def main() -> int:
    t0 = time.time()
    panel, meta = load_panel()
    run_id = f"{dt.date.today()} {os.environ.get('GITHUB_SHA', 'local')[:7]}"
    r = run_all(panel, OUT, meta, run_id, mvp_tickers())
    print(f"finalist {r['finalist']}, verdict {r['verdict']}, done in {time.time() - t0:,.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
