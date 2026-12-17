"""Second round of the 12-month stock score test: valuation and Business
outlook as new sub-scores (Kshitij's yes, Dec 17).

Round one (scripts/score_12m.py, Dec 16) found that an equal-weight average
of growth, profitability and capital use passes the pre-set rule for tech
but barely beats today's score, and doesn't work for the 81 MVP companies.
This round asks whether two more sub-scores help.

New sub-scores, each a percentile within the company's detailed group (the
broad group, then all filers tested, when fewer than 5 have the measure):

- Valuation (higher = cheaper), from EDGAR's trailing 12 months and the
  market value at the scoring date (shares from the latest filing times the
  runner's Sharadar price): earnings yield (net income / market value), free
  cash flow yield, and sales / enterprise value (market value plus debt minus
  cash). At least 2 of the 3.
- Business outlook, as on the stock page (scripts/stock_sections.py): sales
  momentum (growth in the latest quarter over the same quarter a year before,
  minus the average of that growth over the four quarters before), plus
  booked sales ahead (growth in remaining performance obligations minus
  revenue growth) or, for companies that don't report them, the change in
  days of inventory (lower is better). Momentum is required. Remaining
  performance obligations are added to the EDGAR rows for this run only
  (install_rpo), so the shared modules behind the site stay as they are.

Candidates (tries 4 and 5 of the harness's 10):
- five: equal-weight average of the five sub-scores (at least 3).
- ridge5: a walk-forward ridge model on the five sub-scores.
Diagnostics, not candidates and never the finalist: valuation alone and
Business outlook alone, so the report can say which input carries any gain.

Comparisons: today's Basic score, and round one's finalist (three sub-scores,
equal weight). Finalist, fixed in advance: the candidate with the higher
development rank correlation in tech. Pass rule, written before the run: the
finalist's locked rank correlation in tech is above zero across its range, and
its development gain over round one's finalist in tech passes the
Benjamini-Hochberg check at 10%. Locked quarters for this finalist open once
(locked_log_inputs.csv).

Named companies: the same five sub-scores at today's date, for the list in
NAMED. Their valuation uses the licensed prices, so that file stays on the
runner (raw/private/) and the workflow encrypts it to a key only the analyst
holds; nothing per company is committed or printed.

    python scripts/score_inputs.py
"""
from __future__ import annotations

import csv
import datetime as dt
import os
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_check as cc        # noqa: E402
import company_measures as cm     # noqa: E402
import edgar_compare as ec        # noqa: E402
import edgar_fundamentals as ef   # noqa: E402
import score_12m as s12           # noqa: E402
import score_harness as sh        # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = s12.OUT
PRIVATE = ROOT / "raw" / "private"
NAMED = ["NVDA", "AAPL", "GOOGL", "META", "ORCL", "AVGO", "MXL", "SITM", "SNDK", "MU", "ANT"]
NAMES = {"NVDA": "NVIDIA", "AAPL": "Apple", "GOOGL": "Alphabet", "META": "Meta",
         "ORCL": "Oracle", "AVGO": "Broadcom", "MXL": "MaxLinear", "SITM": "SiTime",
         "SNDK": "SanDisk", "MU": "Micron", "ANT": "Anthropic"}

FRESH_DAYS = 200                 # as on the stock page
MIN_GROUP = 5
OLD = ["growth", "profitability", "capital"]
NEW = ["valuation", "outlook"]
SUB_NAMES = {"growth": "Growth", "profitability": "Profitability", "capital": "Capital use",
             "valuation": "Valuation", "outlook": "Business outlook"}
VAL_MEASURES = ["earnings_yield", "fcf_yield", "sales_to_ev"]
OUT_MEASURES = ["momentum", "booked", "inventory"]
LABELS = {"earnings_yield": "Earnings yield", "fcf_yield": "Free cash flow yield",
          "sales_to_ev": "Sales to enterprise value", "momentum": "Sales momentum",
          "booked": "Booked sales ahead", "inventory": "Days of inventory (lower is better)"}


# ------------------------------------------------------ booked sales (RPO) --

RPO_TAG = "RevenueRemainingPerformanceObligation"


def install_rpo() -> None:
    """Adds remaining performance obligations to the EDGAR rows for this run
    only, without changing the shared modules on disk (they drive the live
    site and other checks): one more tag read from each company's facts, and
    one more field on each row."""
    if "rpo" in cm.FIX:
        return
    ef.TAGS["rpo"] = [RPO_TAG]
    ef.NEEDED.add(RPO_TAG)
    cm.FUND_FIELDS.append("rpo")
    cm.FIX["rpo"] = len(cm.FUND_FIELDS) - 1
    base_facts, base_rows = ef.Facts, ef.company_rows
    seen = []

    class Recorded(base_facts):
        def __init__(self, raw):
            super().__init__(raw)
            seen.append(self)

    def rows(raw, price_fn=None):
        seen.clear()
        art, arq, notes = base_rows(raw, price_fn)
        if not seen:
            return art, arq, notes
        fx, done = seen[-1], {}
        for accn, (form, filed, end) in sorted(fx.filings.items(), key=lambda x: x[1][1]):
            cal = ef.calendar_quarter(end)
            if cal not in done:
                done[cal] = ef.pick(fx, "rpo", end, filed,
                                    form.replace("/A", "") in ef.ANNUAL_FORMS, "instant")
        for cal, _, v in art:
            v["rpo"] = done.get(cal)
        return art, arq, notes

    ef.Facts, ef.company_rows = Recorded, rows


# ------------------------------------------------------------- raw measures --

def qkey(cal: int) -> int:
    d = dt.date.fromordinal(cal)
    return d.year * 4 + (d.month - 1) // 3


def valuation_raw(c) -> dict:
    """Valuation measures for one company context (company_measures.Ctx)."""
    if not c.cur or not c.fresh:
        return {}
    m = c.mcap(0)
    if not m or m <= 0:
        return {}
    out = {}
    ni, fcf, rev = c.v(0, "netinc"), c.v(0, "fcf"), c.v(0, "revenue")
    if ni is not None:
        out["earnings_yield"] = ni / m
    if fcf is not None:
        out["fcf_yield"] = fcf / m
    ev = m + (c.v(0, "debt") or 0) - (c.v(0, "cashneq") or 0)
    if rev is not None and rev > 0 and ev > 0:
        out["sales_to_ev"] = rev / ev
    return out


def momentum_raw(arq: list, asof: int):
    """Latest quarter's growth over a year before minus the average of that
    growth over the four quarters before, in percentage points."""
    q = {qkey(r[0]): (r[0], r[2]) for r in arq if r[2] is not None}
    if not q:
        return None
    last = max(q)
    if asof - q[last][0] > FRESH_DAYS:
        return None
    need = [last - k for k in range(9)]
    if any(k not in q or q[k][1] <= 0 for k in need):
        return None
    g = [100 * (q[k][1] / q[k - 4][1] - 1) for k in need[:5]]   # latest first
    return g[0] - statistics.mean(g[1:])


def outlook_raw(c, asof: int) -> dict:
    out = {}
    mo = momentum_raw(c.arq, asof)
    if mo is not None:
        out["momentum"] = mo
    if not c.cur or not c.fresh:
        return out
    a, b = c.row(0), c.row(1)
    if not a or not b:
        return out
    a, b = a[2], b[2]
    ra, rb = a.get("rpo"), b.get("rpo")
    va, vb = a.get("revenue"), b.get("revenue")
    if ra and rb and ra > 0 and rb > 0 and va and vb and vb > 0:
        out["booked"] = 100 * (ra / rb - 1) - 100 * (va / vb - 1)
        return out
    ia, ib, ca, cb = a.get("inventory"), b.get("inventory"), a.get("cor"), b.get("cor")
    if ia and ib and ca and cb and ia > 0 and ib > 0 and ca > 0 and cb > 0:
        out["inventory"] = -100 * ((ia / ca) / (ib / cb) - 1)    # lower days = higher
    return out


# ------------------------------------------------------------ percentiles --

def group_pcts(feats: dict, key: str, measures: list) -> dict:
    """{ticker: {measure: 0..100}} within the detailed group, then the broad
    group, then all, wherever at least MIN_GROUP companies have the measure."""
    out = defaultdict(dict)
    for m in measures:
        vals = {t: f[key][m] for t, f in feats.items() if m in f.get(key, {})}
        if not vals:
            continue
        overall = s12.pct_within(vals) if len(vals) >= MIN_GROUP else {}
        by_g, by_b = defaultdict(dict), defaultdict(dict)
        for t, x in vals.items():
            by_g[feats[t]["group"]][t] = x
            by_b[feats[t]["broad"]][t] = x
        pg = {g: s12.pct_within(v) for g, v in by_g.items() if len(v) >= MIN_GROUP}
        pb = {g: s12.pct_within(v) for g, v in by_b.items() if len(v) >= MIN_GROUP}
        for t in vals:
            g, b = feats[t]["group"], feats[t]["broad"]
            p = pg[g][t] if g in pg else pb[b][t] if b in pb else overall.get(t)
            if p is not None:
                out[t][m] = p
    return out


def add_subscores(feats: dict) -> None:
    """Adds f["npct"] = {"valuation": .., "outlook": ..} and f["mp"] (measure
    percentiles) to each feature row holding "val" and "out" raw values."""
    vp = group_pcts(feats, "val", VAL_MEASURES)
    op = group_pcts(feats, "out", OUT_MEASURES)
    for t, f in feats.items():
        n, mp = {}, {}
        v = vp.get(t, {})
        mp.update(v)
        if len(v) >= 2:
            n["valuation"] = statistics.mean(v.values())
        o = op.get(t, {})
        mp.update(o)
        if "momentum" in o:
            second = o.get("booked", o.get("inventory"))
            n["outlook"] = o["momentum"] if second is None else (o["momentum"] + second) / 2
        f["npct"], f["mp"] = n, mp


def subs(f: dict) -> dict:
    out = {k: f["fpct"][k] for k in OLD if k in f.get("fpct", {})}
    out.update(f.get("npct", {}))
    return out


# ------------------------------------------------------------------ methods --

def m_five(v):
    out = {}
    for t, f in s12.scored(v):
        xs = list(subs(f).values())
        if len(xs) >= 3:
            out[t] = statistics.mean(xs)
    return out


def design5(features: dict) -> dict:
    return {t: [(subs(f).get(k, 50.0) - 50) / 50 for k in OLD + NEW]
            for t, f in features.items() if f["score"] is not None}


def m_ridge5(v):
    k = len(OLD + NEW)
    xtx = [[0.0] * k for _ in range(k)]
    xty = [0.0] * k
    for _, feats, outs in v.past():
        for t, row in design5(feats).items():
            if t not in outs:
                continue
            y = outs[t][0]
            for i in range(k):
                xty[i] += row[i] * y
                for j in range(k):
                    xtx[i][j] += row[i] * row[j]
    for i in range(k):
        xtx[i][i] += s12.RIDGE_LAMBDA
    w = s12.solve(xtx, xty)
    return {t: sum(wi * xi for wi, xi in zip(w, row)) for t, row in design5(v.today).items()}


def alone(key):
    return lambda v: {t: f["npct"][key] for t, f in s12.scored(v) if key in f.get("npct", {})}


PRIOR = s12.Method("equal", "Round one: three sub-scores, equal weight", s12.m_equal,
                   baseline=True)
COMPARE = [s12.CURRENT, PRIOR]
CANDIDATES = [s12.Method("five", "Five sub-scores, equal weight", m_five),
              s12.Method("ridge5", "Ridge on the five sub-scores", m_ridge5, fitted=True)]
DIAGNOSTICS = [s12.Method("valuation", "Valuation alone (diagnostic)", alone("valuation"),
                          baseline=True),
               s12.Method("outlook", "Business outlook alone (diagnostic)", alone("outlook"),
                          baseline=True)]
ALL = COMPARE + CANDIDATES + DIAGNOSTICS


# -------------------------------------------------------------------- panel --

def enrich(data, res: dict, asof: int, feats: dict) -> None:
    for t, f in feats.items():
        c = res["universe"][t]["ctx"]
        f["val"] = valuation_raw(c)
        f["out"] = outlook_raw(c, asof)
    add_subscores(feats)


def load() -> tuple[list, dict, object, list]:
    """The round-one panel (12-month outcomes, momentum) plus valuation and
    outlook, and the loaded data for today's named-company snapshot.
    Mirrors score_harness.load_panel, keeping the data."""
    import basic_score_check as bsc
    cc.HORIZON = s12.HORIZON
    install_rpo()
    t0 = time.time()
    today = dt.date.today()
    start = ec.LOAD_FROM.toordinal()
    data = cm.load(today.toordinal(), start=start)
    cik_map, _ = ec.sharadar_ciks()
    mapped = {t for ts in cik_map.values() for t in ts if t in data.info}
    prices, _ = ec.unadjusted_prices(mapped, start)
    ed, _, _, _ = ec.build_edgar(data, cik_map, prices, start)
    last_px = max((ds[-1] for ds in data.px_d.values() if len(ds)), default=0)
    variants = ec.choose_variants(data, ed, last_px)
    spans, sp_err = bsc.load_sp500()
    print(f"loaded in {time.time() - t0:,.0f}s", flush=True)
    dates = [d for d in cc.quarter_ends(sh.FIRST_DATE, today)
             if d.toordinal() + cc.HORIZON <= last_px]
    panel = []
    for d in dates:
        t1 = time.time()
        asof = d.toordinal()
        with bsc.basic_mode():
            res = cm.run(ed, asof)
        members = bsc.members_on(spans, asof) if spans else bsc.largest(ed, res, asof)
        q = sh.build_quarter(ed, res, asof, members)
        for t, f in q["features"].items():
            f["mom"] = s12.momentum(ed, t, asof)
        enrich(ed, res, asof, q["features"])
        q["date"] = d
        q["coverage"] = coverage(q["features"])
        panel.append(q)
        print(f"{d}: {len(q['features']):,} tested in {time.time() - t1:,.0f}s", flush=True)
    meta = {"sp_source": ("Sharadar's S&P 500 table (members on each date)" if spans else
                          f"largest 500 by market value (S&P 500 table not available: {sp_err})"),
            "variants": f"{variants['best']['debt']}, {variants['best']['ebit']}",
            "last_price": dt.date.fromordinal(last_px) if last_px else today}
    return panel, meta, ed, bsc


def coverage(feats: dict) -> dict:
    tech = [f for f in feats.values() if f["group"] in s12.TECH_GROUPS]
    n = max(1, len(tech))
    return {"tech": len(tech),
            "valuation": sum("valuation" in f["npct"] for f in tech) / n,
            "outlook": sum("outlook" in f["npct"] for f in tech) / n,
            "booked": sum("booked" in f["mp"] for f in tech) / n,
            "inventory": sum("inventory" in f["mp"] for f in tech) / n}


# ------------------------------------------------------------------ evaluate --

def paired_vs(res: dict, key: str, base: str, u: str, meas: str = "rank_corr") -> dict:
    a = dict(res[key][u].get(meas, []))
    b = dict(res[base][u].get(meas, []))
    return s12.summ([(d, a[d] - b[d]) for d in a if d in b])


def bh_set(gains: dict) -> set:
    return {k for k in cc.bh({k: g.get("p") for k, g in gains.items()})
            if (gains[k].get("mean") or 0) > 0}


def finalist(res: dict) -> str:
    """Fixed in advance: the round-two candidate with the higher development
    rank correlation in tech."""
    return max(CANDIDATES, key=lambda m: s12.summ(res[m.key]["tech"].get("rank_corr", []))
               .get("mean", -9)).key


def open_locked(out: Path, panel: list, key: str, mvp: set):
    path = out / "locked_log_inputs.csv"
    if path.exists() and len(path.read_text().strip().splitlines()) > 1:
        print("The round-two locked quarters were already opened once; not opened again.")
        return None
    idx = [i for i, q in enumerate(panel) if q["date"] >= s12.LOCK_FROM]
    if not idx:
        return None
    by = {m.key: m for m in ALL}
    keys = ["current", "equal", key]
    res = s12.evaluate(panel, [by[k] for k in keys], idx, mvp)
    rows = []
    for mk in keys:
        for u, _ in s12.UNIVERSES:
            for meas in ("rank_corr", "spread", "top10_hit", "n"):
                st = s12.summ(res[mk][u].get(meas, []))
                rows.append([dt.date.today().isoformat(), key, mk, u, meas, st.get("quarters"),
                             s12.fmt(st.get("mean")), s12.fmt(st.get("low")),
                             s12.fmt(st.get("high"))])
    sh.write_csv(out, "locked_log_inputs.csv", ["opened", "finalist", "method", "universe",
                                                "measure", "quarters", "mean", "low", "high"],
                 rows)
    return res, [panel[i]["date"] for i in idx]


def log_tries(out: Path, run_id: str, res: dict, window: str, bh_cur: set) -> int:
    """Appends this run's rows to the round-one try log; returns tries used."""
    path = out / "test_log_12m.csv"
    head = ["run", "method", "baseline", "window", "quarters", "rank_corr_all",
            "rank_corr_tech", "rank_corr_mvp", "gain_tech", "passes_false_discovery_check"]
    old = []
    if path.exists():
        with path.open() as f:
            old = [r for r in list(csv.reader(f))[1:] if r and r[0] != run_id]
    new = []
    for m in CANDIDATES + DIAGNOSTICS:
        g = paired_vs(res, m.key, "current", "tech")
        rc = {u: s12.summ(res[m.key][u].get("rank_corr", [])) for u in ("all", "tech", "mvp")}
        new.append([run_id, m.key, "diagnostic" if m in DIAGNOSTICS else "no", window,
                    rc["all"].get("quarters"), s12.fmt(rc["all"].get("mean")),
                    s12.fmt(rc["tech"].get("mean")), s12.fmt(rc["mvp"].get("mean")),
                    s12.fmt(g.get("mean")),
                    "" if m in DIAGNOSTICS else ("yes" if (m.key, "tech") in bh_cur else "no")])
    rows = old + new
    sh.write_csv(out, "test_log_12m.csv", head, rows)
    return len({r[1] for r in rows if r[2] == "no"})


# ------------------------------------------------------------------- report --

def report(out, panel, dev, res, g_prior, g_cur, bh_prior, bh_cur, fin, locked, meta,
           mvp_n, tries) -> str:
    f3, pc = s12.f3, s12.pc
    dd = [panel[i]["date"] for i in dev]
    L = ["# 12-month stock score test, round two: valuation and Business outlook", "",
         f"Run: {dt.date.today()}. Code: scripts/score_inputs.py. Question: do valuation and "
         "Business outlook, added as sub-scores, make the 0 to 100 score line up better with "
         "later 12-month returns than round one's three sub-scores?", "",
         f"Development: {len(dd)} quarter ends, {dd[0]} to {dd[-1]}. Same outcome, universes, "
         f"ranges and walk-forward rules as round one (REPORT_12M.md). MVP list: {mvp_n} "
         "tickers (today's list, so survivor bias).", "",
         "## Coverage of the new sub-scores (tech groups, development average)", "",
         "| Sub-score | Share of tech companies with it |", "|---|---|"]
    for k, lab in (("valuation", "Valuation"), ("outlook", "Business outlook"),
                   ("booked", "Booked sales ahead reported"),
                   ("inventory", "Days of inventory used instead")):
        L.append(f"| {lab} | {100 * statistics.mean(panel[i]['coverage'][k] for i in dev):.0f}% |")
    L += ["", "## Development quarters", ""]
    for u, title in s12.UNIVERSES:
        L += [f"### {title}", "",
              "| Method | Rank correlation | Range | Top fifth minus bottom | Stability |",
              "|---|---|---|---|---|"]
        for m in ALL:
            s = res[m.key][u]
            rc = s12.summ(s.get("rank_corr", []))
            L.append(f"| {m.label} | {f3(rc.get('mean'))} | {f3(rc.get('low'))} to "
                     f"{f3(rc.get('high'))} | {pc(s12.summ(s.get('spread', [])).get('mean'))} | "
                     f"{f3(s12.summ(s.get('stability', [])).get('mean'))} |")
        L += ["", "Average 12-month relative return by fifth of score, lowest to highest:", "",
              "| Method | 1 | 2 | 3 | 4 | 5 |", "|---|---|---|---|---|---|"]
        for m in ALL:
            L.append(f"| {m.label} | " + " | ".join(
                pc(s12.summ(res[m.key][u].get(f"band{b}", [])).get("mean")) for b in range(1, 6))
                + " |")
        L.append("")
    L += ["## Gains (development)", "",
          "Rank correlation gain each quarter, same companies. False-discovery check: "
          "Benjamini-Hochberg at 10% across both candidates and every universe.", "",
          "| Method | Universe | Gain over round one | Range | Passes | Gain over today's "
          "score | Passes |", "|---|---|---|---|---|---|---|"]
    for m in CANDIDATES:
        for u, title in s12.UNIVERSES:
            a, b = g_prior[(m.key, u)], g_cur[(m.key, u)]
            L.append(f"| {m.label} | {title} | {f3(a.get('mean'))} | {f3(a.get('low'))} to "
                     f"{f3(a.get('high'))} | {'Yes' if (m.key, u) in bh_prior else 'No'} | "
                     f"{f3(b.get('mean'))} | {'Yes' if (m.key, u) in bh_cur else 'No'} |")
    label = next(m.label for m in ALL if m.key == fin)
    L += ["", "## Locked quarters", "",
          f"Finalist, fixed in advance as the round-two candidate with the better development "
          f"tech rank correlation: **{label}**.", ""]
    verdict = "not decided"
    if locked is None:
        L.append("Not opened in this run (already opened once). See locked_log_inputs.csv.")
    else:
        lres, ldates = locked
        L += [f"Opened once: {len(ldates)} quarter ends, {ldates[0]} to {ldates[-1]}.", "",
              "| Method | Universe | Rank correlation | Range | Top fifth minus bottom |",
              "|---|---|---|---|---|"]
        for mk in ("current", "equal", fin):
            lab = next(m.label for m in ALL if m.key == mk)
            for u, title in s12.UNIVERSES:
                rc = s12.summ(lres[mk][u].get("rank_corr", []))
                L.append(f"| {lab} | {title} | {f3(rc.get('mean'))} | {f3(rc.get('low'))} to "
                         f"{f3(rc.get('high'))} | "
                         f"{pc(s12.summ(lres[mk][u].get('spread', [])).get('mean'))} |")
        lg = paired_vs(lres, fin, "equal", "tech")
        L += ["", f"Locked gain over round one in tech: {f3(lg.get('mean'))} "
              f"({f3(lg.get('low'))} to {f3(lg.get('high'))}).", ""]
        rc = s12.summ(lres[fin]["tech"].get("rank_corr", []))
        ok = (rc.get("low") or -1) > 0 and (fin, "tech") in bh_prior
        verdict = "passes" if ok else "does not pass"
        L.append(f"Pass rule (locked tech rank correlation above zero across its range, and a "
                 f"development gain over round one in tech that passes the false-discovery "
                 f"check): **{verdict}**.")
    L += ["", "## Notes", "",
          "- Valuation uses market value on the scoring date (shares from the latest filing "
          "times the runner's licensed price); EDGAR supplies earnings, cash flow, sales, debt "
          "and cash.",
          "- Business outlook follows the stock page's definition. Days of inventory use "
          "trailing 12-month cost of sales, where the page uses the latest quarter.",
          "- Diagnostics are reported for reading only; they can't be the finalist and don't "
          "count as tries.",
          f"- Candidate tries used so far, both rounds: {tries} of {sh.BUDGET}.",
          "- Per-company values stay on the runner; only these summaries are committed."]
    (out / "REPORT_INPUTS.md").write_text("\n".join(L) + "\n")
    return verdict


def run_all(panel: list, out: Path, meta: dict, run_id: str, mvp: set) -> dict:
    sh.TRAIN_GAP = s12.TRAIN_GAP
    out.mkdir(parents=True, exist_ok=True)
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    if not dev:
        raise SystemExit("No development quarters.")
    res = s12.evaluate(panel, ALL, dev, mvp)
    g_prior = {(m.key, u): paired_vs(res, m.key, "equal", u)
               for m in CANDIDATES for u, _ in s12.UNIVERSES}
    g_cur = {(m.key, u): paired_vs(res, m.key, "current", u)
             for m in CANDIDATES for u, _ in s12.UNIVERSES}
    bh_prior, bh_cur = bh_set(g_prior), bh_set(g_cur)
    window = f"{panel[dev[0]]['date']} to {panel[dev[-1]]['date']}"
    sh.write_csv(out, "summary_inputs.csv",
                 ["window", "method", "universe", "measure", "quarters", "mean", "low",
                  "high", "share_of_quarters_positive", "p"],
                 s12.summary_rows(window, res, ALL))
    sh.write_csv(out, "coverage_inputs.csv",
                 ["quarter_end", "tech", "valuation", "outlook", "booked", "inventory"],
                 [[q["date"].isoformat(), q["coverage"]["tech"]] +
                  [s12.fmt(q["coverage"][k], 3) for k in ("valuation", "outlook", "booked",
                                                         "inventory")] for q in panel])
    tries = log_tries(out, run_id, res, window, bh_cur)
    fin = finalist(res)
    locked = open_locked(out, panel, fin, mvp)
    verdict = report(out, panel, dev, res, g_prior, g_cur, bh_prior, bh_cur, fin, locked,
                     meta, len(mvp), tries)
    return {"res": res, "g_prior": g_prior, "g_cur": g_cur, "bh_prior": bh_prior,
            "finalist": fin, "locked": locked, "verdict": verdict, "tries": tries}


# ----------------------------------------------------------- named companies --

def snapshot(data, res: dict, asof: int) -> dict:
    """Feature rows for every peer on asof (no outcomes needed)."""
    feats = {}
    for t, c in res["companies"].items():
        u = c["info"]
        if not u.get("peer"):
            continue
        feats[t] = {"group": u["group"], "broad": u["broad"], "score": c["score"],
                    "fpct": {f: fa["pct"] for f, fa in c["factors"].items()
                             if fa["reading"] is not None and fa.get("pct") is not None},
                    "base_mp": {k: p["pct"] for k, p in res["pct"][t].items()
                                if p.get("pct") is not None}}
    enrich(data, res, asof, feats)
    return feats


def named_rows(feats: dict, listed: set, mvp: set, names=NAMED) -> tuple[int, list]:
    tech = {t: f for t, f in feats.items() if f["group"] in s12.TECH_GROUPS}
    raw = {}
    for t, f in tech.items():
        xs = list(subs(f).values())
        if len(xs) >= 3:
            raw[t] = statistics.mean(xs)
    pct = s12.pct_within(raw)
    labels = {m.key: m.label for m in cm.MEASURES}
    labels.update(LABELS)
    rows = []
    for t in names:
        f = tech.get(t)
        r = {"ticker": t, "name": NAMES.get(t, t), "on_mvp_list": "yes" if t in mvp else "no"}
        if f is None:
            why = ("listed, not yet scorable (no recent filing data or not a tech peer)"
                   if t in listed else "no price on this date")
            r.update(stock_score="", confidence="Low", missing="all five", note=why,
                     drivers="")
            for k in OLD + NEW:
                r[k] = ""
            rows.append(r)
            continue
        s = subs(f)
        for k in OLD + NEW:
            r[k] = "" if k not in s else f"{s[k]:.0f}"
        miss = [SUB_NAMES[k] for k in OLD + NEW if k not in s]
        r["stock_score"] = "" if t not in pct else f"{pct[t]:.0f}"
        r["confidence"] = "Low" if miss else "Medium"
        r["missing"] = ", ".join(miss)
        mp = dict(f["base_mp"])
        mp.update(f["mp"])
        top = sorted(mp.items(), key=lambda kv: -abs(kv[1] - 50))[:3]
        r["drivers"] = "; ".join(f"{labels.get(k, k)} {v:.0f}" for k, v in top)
        r["note"] = ""
        rows.append(r)
    return len(raw), rows


def write_private(rows: list, pool: int, asof: dt.date, path: Path = PRIVATE) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    head = ["ticker", "name", "stock_score", *(OLD + NEW), "confidence", "missing",
            "drivers", "on_mvp_list", "note"]
    p = path / f"named_inputs_{asof}.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pool_tech_peers", pool, "asof", asof.isoformat()])
        w.writerow(head)
        for r in rows:
            w.writerow([r.get(k, "") for k in head])
    return p


def main() -> int:
    t0 = time.time()
    panel, meta, ed, bsc = load()
    mvp = s12.mvp_tickers()
    run_id = f"{dt.date.today()} {os.environ.get('GITHUB_SHA', 'local')[:7]} round2"
    r = run_all(panel, OUT, meta, run_id, mvp)
    print(f"finalist {r['finalist']}, verdict {r['verdict']}, tries {r['tries']}", flush=True)
    asof_d = meta["last_price"]
    asof = asof_d.toordinal()
    with bsc.basic_mode():
        res = cm.run(ed, asof)
    feats = snapshot(ed, res, asof)
    pool, rows = named_rows(feats, set(res["universe"]), mvp)
    write_private(rows, pool, asof_d)
    print(f"named companies written to the runner only ({len(rows)} rows, "
          f"{pool:,} tech peers); done in {time.time() - t0:,.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
