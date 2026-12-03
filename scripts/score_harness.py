"""Score-test harness for the company score (step 1 of the method test plan).

The plan (Claude Doc "Company score: method test plan", Dec 3) tests other
ways of turning the Basic measures into a company score against today's
Basic score. This harness is the shared pipeline every method runs through:

1. Build one panel of quarter ends from Dec 2011 on, with the Basic method on
   EDGAR fundamentals exactly as scripts/basic_score_check.py runs it: every
   peer-set company's measure ranks, factor ranks, today's score, S&P 500
   membership on that date, and the next quarter's return relative to its
   detailed group median. A second return assumes -30% for every company that
   stopped trading during the quarter (delisting stress).
2. Reproduce today's measured result (top fifth minus bottom fifth over all
   59 quarters: +1.37% all US filers, +0.12% S&P 500) before trusting it.
3. Run each registered method on the development quarters only (Dec 2011 to
   Jun 2023). The last 12 quarter ends (Sep 2023 to Jun 2026) are locked:
   nothing here reads them except the reproduction of today's score, whose
   full-period result is already published. `--open-locked METHOD` opens
   them once for one finalist against today's score, and refuses a second
   time.
4. Walk-forward: a method scoring quarter i sees that quarter's ranks but not
   its returns, and only the returns of quarters i-2 and earlier (fully known
   by then, with a one-quarter gap). Fitted methods are not scored in the
   first 20 quarters (warm-up).
5. Measures for every method, all filers and S&P 500 members: rank
   correlation, top-minus-bottom spread, the five bands in order, stability
   from one quarter to the next, coverage, and agreement with today's score;
   each over the whole window and 2012-19 / 2020 on, with 95% bootstrap
   ranges. Each method is paired with today's score quarter by quarter, and
   the paired gains pass or fail a Benjamini-Hochberg check at 10%.
6. Every run is appended to a test log, so a winner's number of tries shows.

Registered here: the three baselines from the plan (today's score, capital
use alone, no signal). Candidate methods (smooth ranks, z-scores, evidence
weights, ridge, trees) are added to CANDIDATES in later steps.

Writes summary tables only to data/company/harness/. Per-company scores and
returns stay on the runner (public repository, Sharadar's personal licence).

    python scripts/score_harness.py [--open-locked METHOD]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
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

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "company" / "harness"
BASIC_CHECK = ROOT / "data" / "company" / "basic" / "basic_check.csv"

FIRST_DATE = dt.date(2011, 12, 31)
LOCK_FROM = dt.date(2023, 9, 30)     # the last 12 quarter ends are locked
WARMUP = 20                          # quarters before a fitted method is scored
TRAIN_GAP = 2                        # scoring quarter i trains on i-2 and earlier
STRESS_RETURN = -0.30                # delisting stress: return for a company that left
TOLERANCE = 0.0005                   # reproduction: within 0.05 percentage points
BUDGET = 10                          # candidate configurations allowed in development
BANDS = 5


# ------------------------------------------------------------------ methods --

class View:
    """What a method may see when it scores one quarter: that quarter's
    ranks (no returns) and the quarters whose returns were fully known by then."""

    def __init__(self, panel: list, i: int):
        q = panel[i]
        self.index, self.date = i, q["date"]
        self.today = q["features"]
        self.members = q["members"]
        self._panel = panel

    def past(self) -> list:
        """[(date, features, outcomes)] for quarters i-TRAIN_GAP and earlier.
        outcomes: {ticker: (relative return, relative return under stress)}."""
        stop = max(0, self.index - TRAIN_GAP + 1)
        return [(q["date"], q["features"], q["outcomes"]) for q in self._panel[:stop]]


class Method:
    def __init__(self, key: str, label: str, fn, fitted: bool = False,
                 baseline: bool = False):
        self.key, self.label, self.fn = key, label, fn
        self.fitted, self.baseline = fitted, baseline

    def scores(self, view: View) -> dict:
        if self.fitted and view.index < WARMUP:
            return {}
        return self.fn(view)


def current_score(v: View) -> dict:
    return {t: f["score"] for t, f in v.today.items() if f["score"] is not None}


def capital_alone(v: View) -> dict:
    return {t: f["fpct"]["capital"] for t, f in v.today.items()
            if f["score"] is not None and "capital" in f["fpct"]}


def no_signal(v: View) -> dict:
    rng = random.Random(v.date.isoformat())
    return {t: rng.random() for t in sorted(v.today) if v.today[t]["score"] is not None}


CURRENT = Method("current", "Today's Basic score", current_score, baseline=True)
BASELINES = [CURRENT,
             Method("capital", "Capital use alone", capital_alone, baseline=True),
             Method("none", "No signal (random scores)", no_signal, baseline=True)]
CANDIDATES: list[Method] = []        # steps 2 to 4 of the plan register here


# -------------------------------------------------------------------- panel --

def relative(rets: dict, group: dict) -> dict:
    """Return minus the detailed group median (groups of 5 or more), then
    winsorized at 1% and 99%, as in company_check.snapshot."""
    by_group = defaultdict(list)
    for t, r in rets.items():
        by_group[group[t]].append(r)
    med = {g: statistics.median(v) for g, v in by_group.items() if len(v) >= 5}
    keep = [t for t in rets if group[t] in med]
    if not keep:
        return {}
    return dict(zip(keep, cc.winsorize([rets[t] - med[group[t]] for t in keep])))


def build_quarter(data, res: dict, asof: int, members: set) -> dict:
    """One quarter of the panel from a Basic run (company_measures.run)."""
    rets, gone, group = {}, set(), {}
    for t, c in res["companies"].items():
        u = c["info"]
        if not u["peer"]:
            continue
        r = cc.forward_return(data, t, asof)
        if r is None:
            continue
        rets[t], group[t] = r, u["group"]
        b = cm.close_on(data, t, asof + cc.HORIZON)
        if b and b[0] < asof + cc.HORIZON - cm.LISTED_DAYS:
            gone.add(t)
    rel = relative(rets, group)
    rel_s = relative({t: (STRESS_RETURN if t in gone else r) for t, r in rets.items()}, group)
    features, outcomes = {}, {}
    for t, x in rel.items():
        c = res["companies"][t]
        features[t] = {
            "group": c["info"]["group"], "broad": c["info"]["broad"],
            "score": c["score"],
            "fpct": {f: fa["pct"] for f, fa in c["factors"].items()
                     if fa["reading"] is not None},
            "mpct": {k: p["pct"] for k, p in res["pct"][t].items()
                     if p.get("pct") is not None},
            "mlevel": {k: p["pct_level"] for k, p in res["pct"][t].items()
                       if p.get("pct_level") is not None},
            "weights": dict(c["weights"]),
        }
        outcomes[t] = (x, rel_s.get(t, x))
    return {
        "features": features, "outcomes": outcomes,
        "members": frozenset(t for t in members if t in features),
        "counts": {"listed": len(res["universe"]), "tested": len(features),
                   "sp_members": len(members),
                   "sp_scored": sum(1 for t in members if t in res["companies"]
                                    and res["companies"][t]["score"] is not None),
                   "left_market": len(gone & set(features)),
                   "lookahead": res["lookahead"]},
    }


def load_panel(first: dt.date) -> tuple[list, dict]:
    """The panel on the runner's Sharadar prices and EDGAR fundamentals,
    loaded the same way as scripts/basic_score_check.py."""
    import basic_score_check as bsc
    t0 = time.time()
    today = dt.date.today()
    start = ec.LOAD_FROM.toordinal()
    sh = cm.load(today.toordinal(), start=start)
    cik_map, _ = ec.sharadar_ciks()
    mapped = {t for ts in cik_map.values() for t in ts if t in sh.info}
    prices, _ = ec.unadjusted_prices(mapped, start)
    ed, _, _, _ = ec.build_edgar(sh, cik_map, prices, start)
    last_px = max((ds[-1] for ds in sh.px_d.values() if len(ds)), default=0)
    variants = ec.choose_variants(sh, ed, last_px)
    spans, sp_err = bsc.load_sp500()
    print(f"loaded in {time.time() - t0:,.0f}s", flush=True)
    dates = [d for d in cc.quarter_ends(first, today)
             if d.toordinal() + cc.HORIZON <= last_px]
    panel = []
    for d in dates:
        t1 = time.time()
        asof = d.toordinal()
        with bsc.basic_mode():
            res = cm.run(ed, asof)
        members = bsc.members_on(spans, asof) if spans else bsc.largest(ed, res, asof)
        q = build_quarter(ed, res, asof, members)
        q["date"] = d
        panel.append(q)
        n = q["counts"]
        print(f"{d}: {n['tested']:,} tested, {len(q['members'])} S&P 500 members tested "
              f"in {time.time() - t1:,.0f}s", flush=True)
    meta = {"sp_source": ("Sharadar's S&P 500 table (members on each date)" if spans else
                          f"largest 500 by market value (S&P 500 table not available: {sp_err})"),
            "variants": f"{variants['best']['debt']}, {variants['best']['ebit']}",
            "facts": (ed.notes or sh.notes or [""])[-1]}
    return panel, meta


# ------------------------------------------------------------------ measures --

def mid_ranks(vals: list) -> list[float]:
    """Mid-rank position 0..1 of each value (ties share one)."""
    order = sorted(range(len(vals)), key=vals.__getitem__)
    out = [0.0] * len(vals)
    n = len(vals)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        r = (i + j) / 2 / (n - 1) if n > 1 else 0.5
        for k in range(i, j + 1):
            out[order[k]] = r
        i = j + 1
    return out


def bands_of(items: list[tuple[str, float]]) -> dict:
    """{ticker: band 1..5} by mid-rank fifths (the spread's top and bottom
    fifths are bands 5 and 1)."""
    if not items:
        return {}
    rs = mid_ranks([s for _, s in items])
    return {t: 1 + min(BANDS - 1, int(r * BANDS + 1e-9)) for (t, _), r in zip(items, rs)}


def group_bands(rows: list) -> dict:
    """Bands inside each detailed group with at least company_check.MIN_GROUP."""
    by_group = defaultdict(list)
    for t, g, _, _, s in rows:
        by_group[g].append((t, s))
    out = {}
    for v in by_group.values():
        if len(v) >= cc.MIN_GROUP:
            out.update(bands_of(v))
    return out


def band_means(rows: list, bands: dict) -> dict:
    acc = defaultdict(list)
    for t, _, _, x, _ in rows:
        if t in bands:
            acc[bands[t]].append(x)
    return {b: statistics.mean(v) for b, v in acc.items() if v}


def quarter_measures(q: dict, scores: dict, which: int = 0) -> dict:
    """One quarter's measures for one method. which: 0 = relative return,
    1 = relative return under delisting stress."""
    import basic_score_check as bsc
    rows = [(t, f["group"], f["broad"], q["outcomes"][t][which], scores[t])
            for t, f in q["features"].items() if t in scores]
    sp = [r for r in rows if r[0] in q["members"]]
    out = {}
    for u, rs in (("all", rows), ("sp", sp)):
        out[(u, "rank_corr")] = ec.spearman([r[4] for r in rs], [r[3] for r in rs])
    tl = cc.tails([(g, b, x, {"s": s}, {}) for _, g, b, x, s in rows], "s")
    out[("all", "spread")] = cc.spread(tl, None, cc.MIN_TAIL)
    out[("sp", "spread")] = bsc.member_spread([(t, g, b, x, {"s": s}) for t, g, b, x, s in sp],
                                              "s", q["members"])[0]
    if which == 0:
        for b, m in band_means(rows, group_bands(rows)).items():
            out[("all", f"band{b}")] = m
        if len(sp) >= 50:
            for b, m in band_means(sp, bands_of([(r[0], r[4]) for r in sp])).items():
                out[("sp", f"band{b}")] = m
        n = q["counts"]["sp_members"]
        out[("sp", "coverage")] = (sum(1 for t in q["members"] if t in scores) / n) if n else None
        out[("all", "scored")] = float(len(rows))
    return out


def stability(s0: dict, s1: dict) -> dict:
    """Score correlation with itself a quarter earlier, and the share of
    companies changing band, all filers."""
    common = sorted(set(s0) & set(s1))
    if len(common) < 10:
        return {}
    b0 = bands_of([(t, s0[t]) for t in common])
    b1 = bands_of([(t, s1[t]) for t in common])
    return {("all", "stability"): ec.spearman([s0[t] for t in common], [s1[t] for t in common]),
            ("all", "band_change"): sum(b0[t] != b1[t] for t in common) / len(common)}


def agreement(s: dict, base: dict) -> dict:
    """Correlation with today's score and the share in the same band, all filers."""
    both = sorted(set(s) & set(base))
    if len(both) < 10:
        return {}
    ba = bands_of([(t, s[t]) for t in both])
    bb = bands_of([(t, base[t]) for t in both])
    return {("all", "agreement"): ec.spearman([s[t] for t in both], [base[t] for t in both]),
            ("all", "same_band"): sum(ba[t] == bb[t] for t in both) / len(both)}


def evaluate(panel: list, methods: list, idx: list) -> dict:
    """{method key: {"series": {(universe, measure): [(date, value)]},
    "stress": {...}, "per_q": {date: measures}}} over the quarters in idx."""
    out = {}
    base_scores = {i: CURRENT.scores(View(panel, i)) for i in idx}
    for m in methods:
        series, stress, per_q = defaultdict(list), defaultdict(list), {}
        prev = None
        for i in idx:
            q = panel[i]
            s = base_scores[i] if m is CURRENT else m.scores(View(panel, i))
            if not s:
                prev = None
                continue
            meas = quarter_measures(q, s)
            if prev is not None and prev[0] == i - 1:
                meas.update(stability(prev[1], s))
            meas.update(agreement(s, base_scores[i]))
            for k, v in meas.items():
                if v is not None:
                    series[k].append((q["date"], v))
            for k, v in quarter_measures(q, s, which=1).items():
                if v is not None:
                    stress[k].append((q["date"], v))
            per_q[q["date"]] = meas
            prev = (i, s)
        out[m.key] = {"series": series, "stress": stress, "per_q": per_q}
    return out


def paired(results: dict, key: str, base: str = "current") -> dict:
    """Quarter-by-quarter gain over today's score, on the same quarters."""
    a, b = results[key]["per_q"], results[base]["per_q"]
    out = {}
    for u in ("all", "sp"):
        for meas in ("rank_corr", "spread"):
            s = [(d, a[d][(u, meas)] - b[d][(u, meas)]) for d in sorted(a)
                 if d in b and a[d].get((u, meas)) is not None
                 and b[d].get((u, meas)) is not None]
            out[(u, meas)] = ec.summ(s)
    return out


# ------------------------------------------------------------------ outputs --

def published() -> dict:
    """Today's published Basic result from scripts/basic_score_check.py."""
    out = {}
    if BASIC_CHECK.exists():
        with BASIC_CHECK.open() as f:
            for r in csv.DictReader(f):
                if r["run"] == "basic_ed" and r["item"] == "score" and r["spread"]:
                    out[r["universe"]] = (float(r["spread"]), int(r["quarters"]))
    return out


def reproduce(panel: list, pub: dict) -> dict:
    idx = list(range(len(panel)))
    res = evaluate(panel, [CURRENT], idx)["current"]["series"]
    out = {}
    for u in ("all", "sp"):
        s = ec.summ(res.get((u, "spread"), []))
        mine = s.get("mean")
        p = pub.get(u)
        ok = None if (p is None or mine is None) else abs(mine - p[0]) <= TOLERANCE
        out[u] = {"harness": mine, "quarters": s.get("quarters"),
                  "published": p[0] if p else None,
                  "published_quarters": p[1] if p else None, "reproduced": ok}
    return out


def pc(x) -> str:
    return "–" if x is None else f"{100 * x:+.2f}"


def f3(x) -> str:
    return "–" if x is None else f"{x:+.3f}"


def sh(x) -> str:
    return "–" if x is None else f"{100 * x:.0f}%"


def write_csv(out: Path, name: str, header: list, rows: list) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / name).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def fmt(x, nd=4) -> str:
    return "" if x is None else f"{x:.{nd}f}"


SUMMARY_MEASURES = ["rank_corr", "spread", "band1", "band2", "band3", "band4", "band5",
                    "stability", "band_change", "agreement", "same_band", "coverage",
                    "scored"]


def write_outputs(out: Path, panel: list, methods: list, dev: list, res: dict,
                  gains: dict, bh_pass: set, repro: dict, meta: dict, run_id: str) -> None:
    window = f"{panel[dev[0]]['date']} to {panel[dev[-1]]['date']}"
    rows, stress_rows, pair_rows = [], [], []
    for m in methods:
        for (u, meas), s in sorted(res[m.key]["series"].items()):
            st = ec.summ(s)
            rows.append(["development", m.key, u, meas, st.get("quarters"), fmt(st.get("mean")),
                         fmt(st.get("low")), fmt(st.get("high")), fmt(st.get("hit")),
                         fmt(st.get("p")), fmt(st.get("2012 to 2019")), fmt(st.get("2020 on"))])
        for (u, meas), s in sorted(res[m.key]["stress"].items()):
            st = ec.summ(s)
            stress_rows.append(["development, delisting -30%", m.key, u, meas,
                                st.get("quarters"), fmt(st.get("mean")), fmt(st.get("low")),
                                fmt(st.get("high")), fmt(st.get("hit")), fmt(st.get("p")),
                                fmt(st.get("2012 to 2019")), fmt(st.get("2020 on"))])
        if m is CURRENT:
            continue
        for (u, meas), st in sorted(gains[m.key].items()):
            pair_rows.append(["development", m.key, u, meas, st.get("quarters"),
                              fmt(st.get("mean")), fmt(st.get("low")), fmt(st.get("high")),
                              fmt(st.get("hit")), fmt(st.get("p")),
                              fmt(st.get("2012 to 2019")), fmt(st.get("2020 on")),
                              "yes" if (m.key, u, meas) in bh_pass else "no"])
    head = ["window", "method", "universe", "measure", "quarters", "mean", "low", "high",
            "share_of_quarters_positive", "p", "mean_2012_19", "mean_2020_on"]
    write_csv(out, "harness_summary.csv", head, rows + stress_rows)
    write_csv(out, "harness_paired.csv", head + ["passes_false_discovery_check"], pair_rows)
    write_csv(out, "harness_counts.csv",
              ["quarter_end", "window", "listed", "tested_all_us", "sp500_members",
               "sp500_tested", "sp500_scored", "left_market", "lookahead"],
              [[q["date"].isoformat(), "development" if q["date"] < LOCK_FROM else "locked",
                q["counts"]["listed"], q["counts"]["tested"], q["counts"]["sp_members"],
                len(q["members"]), q["counts"]["sp_scored"], q["counts"]["left_market"],
                q["counts"]["lookahead"]] for q in panel])
    log_run(out, run_id, methods, res, gains, bh_pass, window)
    report(out, panel, methods, dev, res, gains, bh_pass, repro, meta, window)


def log_run(out: Path, run_id: str, methods: list, res: dict, gains: dict,
            bh_pass: set, window: str) -> None:
    """Append this run to the test log; earlier rows are kept."""
    path = out / "test_log.csv"
    head = ["run", "method", "baseline", "window", "quarters", "rank_corr_all",
            "rank_corr_gain_all", "gain_low", "gain_high", "spread_all", "rank_corr_sp",
            "rank_corr_gain_sp", "passes_false_discovery_check"]
    old = []
    if path.exists():
        with path.open() as f:
            old = list(csv.reader(f))[1:]
    new = []
    for m in methods:
        s = res[m.key]["series"]
        rc = ec.summ(s.get(("all", "rank_corr"), []))
        rcs = ec.summ(s.get(("sp", "rank_corr"), []))
        spd = ec.summ(s.get(("all", "spread"), []))
        g = gains.get(m.key, {})
        ga, gs = g.get(("all", "rank_corr"), {}), g.get(("sp", "rank_corr"), {})
        new.append([run_id, m.key, "yes" if m.baseline else "no", window, rc.get("quarters"),
                    fmt(rc.get("mean")), fmt(ga.get("mean")), fmt(ga.get("low")),
                    fmt(ga.get("high")), fmt(spd.get("mean")), fmt(rcs.get("mean")),
                    fmt(gs.get("mean")),
                    "" if m is CURRENT else
                    ("yes" if (m.key, "all", "rank_corr") in bh_pass else "no")])
    old = [r for r in old if r and r[0] != run_id]     # a rerun of the same commit replaces itself
    write_csv(out, "test_log.csv", head, old + new)


def mean_of(res: dict, key: str, u: str, meas: str, which: str = "series"):
    return ec.summ(res[key][which].get((u, meas), [])).get("mean")


def report(out: Path, panel: list, methods: list, dev: list, res: dict, gains: dict,
           bh_pass: set, repro: dict, meta: dict, window: str) -> None:
    locked = [q for q in panel if q["date"] >= LOCK_FROM]
    look = sum(q["counts"]["lookahead"] for q in panel)
    cand = [m for m in methods if not m.baseline]
    L = ["# Company score test harness", "",
         f"Run: {dt.date.today()}. Code: scripts/score_harness.py. Plan: the Claude Doc "
         "\"Company score: method test plan\" (Dec 3).", "",
         "Every method is scored on the same Basic panel: EDGAR fundamentals; growth, "
         "profitability and capital use; peers sized by revenue (as "
         "scripts/basic_score_check.py). Returns: next quarter, relative to the "
         "company's detailed group median. "
         f"S&P 500 members: {meta.get('sp_source', '')}.", "",
         f"Quarter ends: {len(panel)} ({panel[0]['date']} to {panel[-1]['date']}). "
         f"Development: {len(dev)}. Locked: {len(locked)} "
         f"({locked[0]['date'] if locked else '–'} to {locked[-1]['date'] if locked else '–'}), "
         "not opened.", "",
         "## Reproduction of today's result", "",
         "Top fifth minus bottom fifth, percent per quarter, all quarter ends. "
         "The harness has to match the published Basic check before any method is "
         "compared.", "",
         "| Universe | Published | Harness | Quarters | Reproduced |", "|---|---|---|---|---|"]
    for u, title in (("all", "All US filers"), ("sp", "S&P 500")):
        r = repro.get(u, {})
        ok = {True: "Yes", False: "**No**", None: "No published figure"}[r.get("reproduced")]
        L.append(f"| {title} | {pc(r.get('published'))} | {pc(r.get('harness'))} | "
                 f"{r.get('quarters') or '–'} | {ok} |")
    L += ["", f"Point in time: {look} filing dates after a scoring date across all quarters "
          "(must be 0).", "",
          f"## Development quarters ({window})", "",
          "Rank correlation: Spearman of score with relative return, each quarter, averaged. "
          "Spread: top fifth minus bottom fifth (inside each detailed group for all "
          "filers; of members for the S&P 500), percent per quarter. Ranges are 95% "
          "bootstrap over quarters.", ""]
    for u, title in (("all", "All US filers"), ("sp", "S&P 500")):
        L += [f"### {title}", "",
              "| Method | Rank correlation | Range | 2012-19 / 2020 on | Spread | Quarters |",
              "|---|---|---|---|---|---|"]
        for m in methods:
            s = ec.summ(res[m.key]["series"].get((u, "rank_corr"), []))
            sp = mean_of(res, m.key, u, "spread")
            L.append(f"| {m.label} | {f3(s.get('mean'))} | {f3(s.get('low'))} to "
                     f"{f3(s.get('high'))} | {f3(s.get('2012 to 2019'))} / "
                     f"{f3(s.get('2020 on'))} | {pc(sp)} | {s.get('quarters') or '–'} |")
        L += ["", "Bands, lowest to highest fifth (average relative return, percent per quarter):",
              "", "| Method | 1 | 2 | 3 | 4 | 5 |", "|---|---|---|---|---|---|"]
        for m in methods:
            L.append(f"| {m.label} | " + " | ".join(
                pc(mean_of(res, m.key, u, f"band{b}")) for b in range(1, BANDS + 1)) + " |")
        L.append("")
    L += ["### Stability, coverage and agreement", "",
          "| Method | Score vs a quarter earlier | Changing band per quarter | "
          "S&P 500 tested and scored | Agreement with today's score | Same band |",
          "|---|---|---|---|---|---|"]
    for m in methods:
        L.append(f"| {m.label} | {f3(mean_of(res, m.key, 'all', 'stability'))} | "
                 f"{sh(mean_of(res, m.key, 'all', 'band_change'))} | "
                 f"{sh(mean_of(res, m.key, 'sp', 'coverage'))} | "
                 f"{f3(mean_of(res, m.key, 'all', 'agreement'))} | "
                 f"{sh(mean_of(res, m.key, 'all', 'same_band'))} |")
    L += ["", "### Paired with today's score", "",
          "Each quarter, method minus today's score on the same companies and returns. "
          "False-discovery check: Benjamini-Hochberg at 10% across every method and "
          "universe tried.", "",
          "| Method | Universe | Rank correlation gain | Range | Spread gain | Passes check |",
          "|---|---|---|---|---|---|"]
    for m in methods:
        if m is CURRENT:
            continue
        for u, title in (("all", "All US filers"), ("sp", "S&P 500")):
            g = gains[m.key][(u, "rank_corr")]
            gs = gains[m.key][(u, "spread")]
            L.append(f"| {m.label} | {title} | {f3(g.get('mean'))} | {f3(g.get('low'))} to "
                     f"{f3(g.get('high'))} | {pc(gs.get('mean'))} | "
                     f"{'Yes' if (m.key, u, 'rank_corr') in bh_pass else 'No'} |")
    L += ["", "### Delisting stress", "",
          f"Every company that stopped trading during the quarter gets {STRESS_RETURN:+.0%} "
          "in place of the return to its last close. The order of methods should not change.", "",
          "| Method | Rank correlation (all) | Stressed | Spread (all) | Stressed |",
          "|---|---|---|---|---|"]
    for m in methods:
        L.append(f"| {m.label} | {f3(mean_of(res, m.key, 'all', 'rank_corr'))} | "
                 f"{f3(mean_of(res, m.key, 'all', 'rank_corr', 'stress'))} | "
                 f"{pc(mean_of(res, m.key, 'all', 'spread'))} | "
                 f"{pc(mean_of(res, m.key, 'all', 'spread', 'stress'))} |")
    order = [m.key for m in sorted(methods, key=lambda m: -(mean_of(res, m.key, "all",
                                                                     "rank_corr") or -9))]
    order_s = [m.key for m in sorted(methods, key=lambda m: -(mean_of(
        res, m.key, "all", "rank_corr", "stress") or -9))]
    L += ["", f"Order unchanged under stress: {'yes' if order == order_s else '**no**'}.", "",
          "## Test budget", "",
          f"Candidate configurations tried in development: {len(cand)} of {BUDGET}. "
          "Baselines don't count. Every run is in test_log.csv.", "",
          "## Notes", "",
          "- Walk-forward: a method scoring a quarter sees that quarter's ranks, never its "
          f"returns, and returns only from quarters {TRAIN_GAP} or more back. Fitted methods "
          f"are not scored in the first {WARMUP} quarters.",
          "- Companies that stop trading keep the return to their last close (the stress "
          "run above tests that choice). Industry groups are today's, not as they were.",
          "- Per-company scores and returns stay on the runner; only these summaries are "
          "committed.",
          f"- EDGAR facts: {meta.get('facts', '')}. Debt and EBIT versions: "
          f"{meta.get('variants', '')}."]
    (out / "HARNESS_REPORT.md").write_text("\n".join(L) + "\n")


# ------------------------------------------------------------- locked period --

def open_locked(out: Path, panel: list, key: str, methods: list) -> int:
    """One look at the locked quarters: the finalist against today's score."""
    path = out / "locked_log.csv"
    if path.exists() and len(path.read_text().strip().splitlines()) > 1:
        print("The locked period has already been opened once; it is not opened again.")
        return 1
    by_key = {m.key: m for m in methods}
    if key not in by_key or key == CURRENT.key:
        print(f"Unknown finalist {key!r}; choose one of "
              f"{[m.key for m in methods if m is not CURRENT]}.")
        return 1
    idx = [i for i, q in enumerate(panel) if q["date"] >= LOCK_FROM]
    res = evaluate(panel, [CURRENT, by_key[key]], idx)
    g = paired(res, key)
    rows = [[dt.date.today().isoformat(), key, u, meas, st.get("quarters"), fmt(st.get("mean")),
             fmt(st.get("low")), fmt(st.get("high"))] for (u, meas), st in sorted(g.items())]
    write_csv(out, "locked_log.csv", ["opened", "finalist", "universe", "measure", "quarters",
                                      "gain", "low", "high"], rows)
    print("Locked period opened once; results in locked_log.csv.")
    return 0


# --------------------------------------------------------------------- main --

def run_all(panel: list, methods: list, out: Path, meta: dict, run_id: str,
            pub: dict | None = None) -> dict:
    dev = [i for i, q in enumerate(panel) if q["date"] < LOCK_FROM]
    if not dev:
        raise SystemExit("No development quarters in the panel.")
    repro = reproduce(panel, published() if pub is None else pub)
    res = evaluate(panel, methods, dev)
    gains = {m.key: paired(res, m.key) for m in methods if m is not CURRENT}
    pvals = {(k, u, meas): st.get("p") for k, g in gains.items()
             for (u, meas), st in g.items() if meas == "rank_corr"}
    bh_pass = {k for k in cc.bh(pvals)
               if gains[k[0]][(k[1], k[2])].get("mean", 0) > 0}
    write_outputs(out, panel, methods, dev, res, gains, bh_pass, repro, meta, run_id)
    return {"repro": repro, "res": res, "gains": gains, "bh_pass": bh_pass}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", default=FIRST_DATE.isoformat())
    ap.add_argument("--open-locked", metavar="METHOD",
                    help="open the locked quarters once, for this finalist against today's score")
    args = ap.parse_args()
    t0 = time.time()
    panel, meta = load_panel(dt.date.fromisoformat(args.first))
    methods = BASELINES + CANDIDATES
    if args.open_locked:
        return open_locked(OUT, panel, args.open_locked, methods)
    run_id = f"{dt.date.today()} {os.environ.get('GITHUB_SHA', 'local')[:7]}"
    r = run_all(panel, methods, OUT, meta, run_id)
    for u, x in r["repro"].items():
        print(f"reproduction {u}: published {pc(x['published'])}, harness {pc(x['harness'])}, "
              f"reproduced {x['reproduced']}")
    print(f"done in {time.time() - t0:,.0f}s")
    bad = [u for u, x in r["repro"].items() if x["reproduced"] is False]
    if bad:
        print(f"::warning::Harness does not reproduce the published Basic result for {bad}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
