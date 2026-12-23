"""Round three of the 12-month stock score test: Product and strategy signals,
one try at a time (Kshitij, Dec 22: "Signals first").

The score design (Strategy doc, Stock score tab, Dec 17) has two halves:

- Financials: Growth, Profitability, Capital use (round one) and Valuation
  (round two), each a percentile within the company's peer group.
- Product and strategy: Business outlook (round two) plus the forward-looking
  signals tested here.

Lead's calls applied (Decisions rows 93 and 94): measures are ranked within
eight tech peer groups (scripts/score_design_check.py), and "the 81" in the
test means S&P 500 members on each date that sit in those groups.

Stages, each one try from the harness's 10 (5 were used in rounds one and two):

- rnd (try 6): adds an R&D sub-score to the Product and strategy half.
  Measures, from SEC filings (trailing 12 months, point in time): R&D over
  sales, R&D over market value, and R&D growth minus sales growth. Ranked
  within the eight peer groups; at least 2 of the 3.
- newprod (try 7): adds a New products sub-score (scripts/new_products.py).
- full (try 8): the two halves with the Financials weight fitted by the test.

How the score is built (fixed before the run):
  Financials half = mean of the Financials sub-scores the company has (at
  least 2). Product and strategy half = mean of that half's sub-scores it has
  (at least 1). Score = 0.5 x each half, or the Financials half alone when the
  company has no Product and strategy sub-score.

Outcome: 12-month return minus the median of all tech filers on the same date,
winsorized at 1% and 99% (an invest-or-not score is compared across groups).
The return against the company's eight-group median is reported beside it.

Universes: all filers in the eight tech groups, the 81 as they were, and
today's MVP list (reported only, since it holds later winners).

Rules written before the run:
- Pass: in the locked quarters, the candidate's rank correlation is above zero
  across its range both for the eight tech groups and for the 81 as they were,
  and its development gain over round one's score (three sub-scores) for the
  eight tech groups passes the Benjamini-Hochberg check at 10% (across the two
  universes).
- Keep the signal for the full design: its development gain over the same
  design without it is above zero both for the eight tech groups and for the
  81 as they were. Decided on development quarters only, never on locked ones.
- Locked quarters open once for each stage (locked_log_signals.csv).

Per-company values stay on the runner; only summaries are committed.

    SIGNAL_STAGE=rnd python scripts/score_signals.py
"""
from __future__ import annotations

import datetime as dt
import os
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_check as cc            # noqa: E402
import company_measures as cm         # noqa: E402
import edgar_compare as ec            # noqa: E402
import score_12m as s12               # noqa: E402
import score_design_check as dc       # noqa: E402
import score_harness as sh            # noqa: E402
import score_inputs as si             # noqa: E402

OUT = s12.OUT
FIN = ["growth", "profitability", "capital", "valuation"]
RND_MEASURES = ["rnd_sales", "rnd_mcap", "rnd_growth"]
UNIVERSES = dc.UNIVERSES                       # tech8, pit, mvp
MIN_N = dc.MIN_N
JUDGED = ["tech8", "pit"]                      # universes the rules read
LOCK_LOG = "locked_log_signals.csv"
TRY_LOG = "test_log_12m.csv"


# ------------------------------------------------------------- R&D measures --

def rnd_raw(c) -> dict:
    """R&D measures for one company context (company_measures.Ctx)."""
    if not c.cur or not c.fresh:
        return {}
    out = {}
    rnd, rev = c.v(0, "rnd"), c.v(0, "revenue")
    if rnd is None or rnd < 0:
        return out
    if rev and rev > 0:
        out["rnd_sales"] = rnd / rev
    m = c.mcap(0)
    if m and m > 0:
        out["rnd_mcap"] = rnd / m
    g_r, g_s = cm.growth(c, 0, "rnd"), cm.growth(c, 0, "revenue")
    if g_r is not None and g_s is not None:
        out["rnd_growth"] = g_r - g_s
    return out


def add_rnd(feats: dict) -> None:
    """f["npct"]["rnd"] from at least 2 of the 3 measures, ranked within the
    company's peer group (the eight tech groups in this round)."""
    rp = si.group_pcts(feats, "rnd", RND_MEASURES)
    for t, f in feats.items():
        p = rp.get(t, {})
        f.setdefault("mp", {}).update(p)
        if len(p) >= 2:
            f.setdefault("npct", {})["rnd"] = statistics.mean(p.values())


# ------------------------------------------------------ New products measures --

NP_MEASURES = ["np_level", "np_change"]
NP_MIN_SENTENCES = 20


def load_releases(path: Path) -> dict:
    """{cik: [(filed ordinal, sentences, new)]} from scripts/new_products.py."""
    import csv
    out = defaultdict(list)
    with path.open(newline="") as fh:
        for r in csv.DictReader(fh):
            out[r["cik"]].append((dt.date.fromisoformat(r["filed"]).toordinal(),
                                  int(r["sentences"]), int(r["new"])))
    for v in out.values():
        v.sort()
    return dict(out)


def np_share(rows: list, lo: int, hi: int):
    """New-product sentences per 100, over the last 4 releases filed in
    (lo, hi]; None with fewer than 2 releases or 20 sentences."""
    xs = [r for r in rows if lo < r[0] <= hi][-4:]
    n = sum(r[1] for r in xs)
    if len(xs) < 2 or n < NP_MIN_SENTENCES:
        return None
    return 100 * sum(r[2] for r in xs) / n


def np_raw(rows: list, asof: int) -> dict:
    """Share of the last year's releases about new products, and its change
    from the year before. Point in time: only releases filed by asof."""
    out = {}
    now = np_share(rows, asof - 400, asof)
    if now is None:
        return out
    out["np_level"] = now
    before = np_share(rows, asof - 800, asof - 400)
    if before is not None:
        out["np_change"] = now - before
    return out


def add_newprod(feats: dict) -> None:
    """f["npct"]["newprod"], needing the level, ranked within the peer group."""
    pp = si.group_pcts(feats, "np", NP_MEASURES)
    for t, f in feats.items():
        p = pp.get(t, {})
        f.setdefault("mp", {}).update(p)
        if "np_level" in p:
            f.setdefault("npct", {})["newprod"] = statistics.mean(p.values())


# ------------------------------------------------------------------ methods --

def sub(f: dict) -> dict:
    out = {k: f["fpct"][k] for k in si.OLD if k in f.get("fpct", {})}
    out.update(f.get("npct", {}))
    return out


def halves(fin_keys: list, ps_keys: list, w_fin=0.5):
    """Score = w x Financials half + (1 - w) x Product and strategy half."""
    def fn(v):
        w = w_fin(v) if callable(w_fin) else w_fin
        out = {}
        for t, f in s12.scored(v):
            s = sub(f)
            fx = [s[k] for k in fin_keys if k in s]
            px = [s[k] for k in ps_keys if k in s]
            if len(fx) < 2:
                continue
            fh = statistics.mean(fx)
            out[t] = fh if not px else w * fh + (1 - w) * statistics.mean(px)
        return out
    return fn


def alone(key):
    return lambda v: {t: f["npct"][key] for t, f in s12.scored(v) if key in f.get("npct", {})}


def m_five(v):
    out = {}
    for t, f in s12.scored(v):
        xs = [x for k, x in sub(f).items() if k in si.OLD + si.NEW]
        if len(xs) >= 3:
            out[t] = statistics.mean(xs)
    return out


M = s12.Method
CURRENT = M("current", "Today's Basic score", s12.m_current, baseline=True)
ROUND1 = M("equal", "Round one: three sub-scores", s12.m_equal, baseline=True)
ROUND2 = M("five", "Round two: five sub-scores", m_five, baseline=True)
BASE = M("halves", "Two halves, Business outlook only", halves(FIN, ["outlook"]),
         baseline=True)

STAGES = {
    "rnd": {
        "try": 6,
        "title": "R&D",
        "candidate": M("halves_rnd", "Two halves with R&D", halves(FIN, ["outlook", "rnd"])),
        "without": "halves",
        "diagnostics": [M("rnd", "R&D alone (diagnostic)", alone("rnd"), baseline=True)],
        "signal": "rnd",
    },
}

# Set from try 6's development result by its keep rule (REPORT_SIGNALS_RND.md,
# Dec 22): gain over the design without R&D +0.018 for the eight tech groups and
# +0.029 for the 81 as they were, so R&D stays in.
RND_KEPT = True


def newprod_stage() -> dict:
    ps = ["outlook", "rnd"] if RND_KEPT else ["outlook"]
    without = "halves_rnd" if RND_KEPT else "halves"
    extra = [STAGES["rnd"]["candidate"]] if RND_KEPT else []
    return {
        "try": 7,
        "title": "New products",
        "candidate": M("halves_np", "Two halves with New products" +
                       (" (and R&D)" if RND_KEPT else ""), halves(FIN, ps + ["newprod"])),
        "without": without,
        "extra": extra,
        "diagnostics": [M("newprod", "New products alone (diagnostic)", alone("newprod"),
                          baseline=True)],
        "signal": "newprod",
    }


if RND_KEPT is not None:
    STAGES["newprod"] = newprod_stage()

# Set from try 7's development result by the same keep rule (REPORT_SIGNALS_NEWPROD.md,
# Dec 22): gain over the design without New products -0.006 for the eight tech
# groups and +0.003 for the 81 as they were, so New products is left out.
NP_KEPT = False
FIT_GRID = [i / 10 for i in range(11)]
FIT_SHRINK = 20          # quarters of evidence that move the weight halfway
FIT_MIN = 4              # fewer past quarters than this: 50/50
FIT_W = {}               # quarter end -> Financials weight used (for the report)


def ps_keys() -> list:
    return (["outlook", "rnd"] if RND_KEPT else ["outlook"]) + (["newprod"] if NP_KEPT else [])


def fitted_weight(v) -> float:
    """The Financials weight for this quarter, from earlier quarters only:
    the grid weight with the best average rank correlation against the
    all-tech outcome among the eight tech groups, pulled toward 0.5
    (w = 0.5 + n / (n + 20) x (best - 0.5), n = past quarters used)."""
    if v.date in FIT_W:
        return FIT_W[v.date]
    past = v.past()
    keys = ps_keys()
    if len(past) < FIT_MIN:
        FIT_W[v.date] = 0.5
        return 0.5
    sums = [0.0] * len(FIT_GRID)
    n = 0
    for _, feats, outs in past:
        rows = []
        for t, f in feats.items():
            if not f.get("g8") or f.get("score") is None:
                continue
            y = (outs.get(t) or (None,))[0]
            if y is None:
                continue
            sv = sub(f)
            fx = [sv[k] for k in FIN if k in sv]
            px = [sv[k] for k in keys if k in sv]
            if len(fx) < 2:
                continue
            rows.append((statistics.mean(fx), statistics.mean(px) if px else None, y))
        if len(rows) < MIN_N["tech8"]:
            continue
        n += 1
        ys = [r[2] for r in rows]
        for j, w in enumerate(FIT_GRID):
            sc = [r[0] if r[1] is None else w * r[0] + (1 - w) * r[1] for r in rows]
            sums[j] += ec.spearman(sc, ys)
    if n < FIT_MIN:
        FIT_W[v.date] = 0.5
        return 0.5
    best = FIT_GRID[max(range(len(FIT_GRID)), key=lambda j: (sums[j], -abs(FIT_GRID[j] - 0.5)))]
    w = 0.5 + n / (n + FIT_SHRINK) * (best - 0.5)
    FIT_W[v.date] = w
    return w


def full_stage() -> dict:
    fixed_key = "halves_np" if NP_KEPT else "halves_rnd"
    fixed = STAGES["newprod"]["candidate"] if NP_KEPT else STAGES["rnd"]["candidate"]
    return {
        "try": 8,
        "title": "the full design with fitted weights",
        "candidate": M("halves_fit", "Two halves, Financials weight fitted by the test",
                       halves(FIN, ps_keys(), w_fin=fitted_weight)),
        "without": fixed_key,
        "extra": [fixed],
        "diagnostics": [],
        "signal": None,
    }


if NP_KEPT is not None:
    STAGES["full"] = full_stage()


# -------------------------------------------------------------------- panel --

def load(stage: str, extra=None):
    """Every quarter whose 12 months have ended, built with the eight tech
    peer groups. outcomes[t] = (against all tech, against the eight-group
    median)."""
    import basic_score_check as bsc
    cc.HORIZON = s12.HORIZON
    si.install_rpo()
    t0 = time.time()
    today = dt.date.today()
    start = ec.LOAD_FROM.toordinal()
    data = cm.load(today.toordinal(), start=start)
    cik_map, _ = ec.sharadar_ciks()
    mapped = {t for ts in cik_map.values() for t in ts if t in data.info}
    prices, _ = ec.unadjusted_prices(mapped, start)
    ed, _, _, _ = ec.build_edgar(data, cik_map, prices, start)
    last_px = max((ds[-1] for ds in data.px_d.values() if len(ds)), default=0)
    spans, sp_err = bsc.load_sp500()
    g8 = dc.assign(ed.info, dc.sic_codes(), dc.mvp_groups())
    rel = {}
    cik_of = {t: c for c, ts in cik_map.items() for t in ts}
    if stage == "newprod":
        import new_products as npd
        rel = load_releases(npd.RELEASES)
    print(f"loaded in {time.time() - t0:,.0f}s; {len(g8):,} filers in the eight groups",
          flush=True)
    dates = [d for d in cc.quarter_ends(sh.FIRST_DATE, today)
             if d.toordinal() + cc.HORIZON <= last_px]
    panel = []
    for d in dates:
        t1 = time.time()
        asof = d.toordinal()
        with dc.Override(ed.info, g8), bsc.basic_mode():
            res = cm.run(ed, asof)
            members = (bsc.members_on(spans, asof) if spans else bsc.largest(ed, res, asof))
            q = sh.build_quarter(ed, res, asof, members)
        tech_out = dc.tech_relative(ed, {t for t in q["features"] if t in g8}, asof)
        q["outcomes"] = {t: (tech_out.get(t), x[0]) for t, x in q["outcomes"].items()
                         if tech_out.get(t) is not None or t not in g8}
        q["features"] = {t: f for t, f in q["features"].items() if t in q["outcomes"]}
        q["members"] = frozenset(t for t in members if t in q["features"])
        for t, f in q["features"].items():
            f["mom"] = s12.momentum(ed, t, asof)
            f["g8"] = g8.get(t)
            f["rnd"] = rnd_raw(res["universe"][t]["ctx"])
            f["np"] = np_raw(rel.get(cik_of.get(t), []), asof) if rel else {}
        si.enrich(ed, res, asof, q["features"])
        add_rnd(q["features"])
        add_newprod(q["features"])
        if extra is not None:
            extra(ed, res, asof, q, cik_of)
        q["date"] = d
        q["coverage"] = coverage(q["features"])
        panel.append(q)
        print(f"{d}: {len(q['features']):,} tested in {time.time() - t1:,.0f}s", flush=True)
    meta = {"sp_source": ("Sharadar's S&P 500 table (members on each date)" if spans else
                          f"largest 500 by market value (S&P 500 table not available: {sp_err})")}
    return panel, meta


def coverage(feats: dict) -> dict:
    tech = [f for f in feats.values() if f.get("g8")]
    n = max(1, len(tech))
    return {"tech": len(tech),
            "valuation": sum("valuation" in f.get("npct", {}) for f in tech) / n,
            "outlook": sum("outlook" in f.get("npct", {}) for f in tech) / n,
            "rnd": sum("rnd" in f.get("npct", {}) for f in tech) / n,
            "newprod": sum("newprod" in f.get("npct", {}) for f in tech) / n}


# ----------------------------------------------------------------- evaluate --

def evaluate(panel: list, methods: list, idx: list, mvp: set, which: int = 0) -> dict:
    """{method: {universe: {measure: [(date, value)]}}} over the quarters in idx."""
    res = {}
    for m in methods:
        series = defaultdict(lambda: defaultdict(list))
        for i in idx:
            q = panel[i]
            raw = m.scores(s12.View(panel, i))
            if not raw:
                continue
            s100 = s12.pct_within(raw)
            for u, _ in UNIVERSES:
                for k, val in dc.measures(q, s100, u, mvp, which).items():
                    if val is not None:
                        series[u][k].append((q["date"], val))
        res[m.key] = series
    return res


def gain(res: dict, a: str, b: str, u: str) -> dict:
    x = dict(res[a][u].get("rank_corr", []))
    y = dict(res[b][u].get("rank_corr", []))
    return s12.summ([(d, x[d] - y[d]) for d in x if d in y])


def locked_done(out: Path, stage: str) -> bool:
    p = out / LOCK_LOG
    if not p.exists():
        return False
    return any(line.split(",")[1] == stage for line in p.read_text().splitlines()[1:]
               if line.count(",") >= 1)


def open_locked(out: Path, panel: list, stage: str, keys: list, methods: dict, mvp: set):
    if locked_done(out, stage):
        print(f"Locked quarters for stage {stage} were already opened once; not opened again.")
        return None
    idx = [i for i, q in enumerate(panel) if q["date"] >= s12.LOCK_FROM]
    if not idx:
        return None
    res = evaluate(panel, [methods[k] for k in keys], idx, mvp)
    p = out / LOCK_LOG
    old = p.read_text().splitlines()[1:] if p.exists() else []
    rows = [r.split(",") for r in old if r]
    for mk in keys:
        for u, _ in UNIVERSES:
            for meas in ("rank_corr", "spread", "n"):
                st = s12.summ(res[mk][u].get(meas, []))
                rows.append([dt.date.today().isoformat(), stage, mk, u, meas,
                             str(st.get("quarters", "")), s12.fmt(st.get("mean")),
                             s12.fmt(st.get("low")), s12.fmt(st.get("high"))])
    sh.write_csv(out, LOCK_LOG, ["opened", "stage", "method", "universe", "measure",
                                 "quarters", "mean", "low", "high"], rows)
    return res, [panel[i]["date"] for i in idx]


def log_try(out: Path, run_id: str, cand, res: dict, window: str, passed_bh: bool) -> int:
    """Appends the candidate to the harness's try log; returns tries used."""
    import csv
    path = out / TRY_LOG
    head = ["run", "method", "baseline", "window", "quarters", "rank_corr_all",
            "rank_corr_tech", "rank_corr_mvp", "gain_tech", "passes_false_discovery_check"]
    rows = []
    if path.exists():
        with path.open() as f:
            rows = [r for r in list(csv.reader(f))[1:]
                    if r and not (r[0] == run_id and r[1] == cand.key)]
    rc = {u: s12.summ(res[cand.key][u].get("rank_corr", [])) for u in ("tech8", "pit", "mvp")}
    g = gain(res, cand.key, "equal", "tech8")
    # rank_corr_all holds the 81 as they were for round three (see REPORT_SIGNALS_*).
    rows.append([run_id, cand.key, "no", window, rc["tech8"].get("quarters"),
                 s12.fmt(rc["pit"].get("mean")), s12.fmt(rc["tech8"].get("mean")),
                 s12.fmt(rc["mvp"].get("mean")), s12.fmt(g.get("mean")),
                 "yes" if passed_bh else "no"])
    sh.write_csv(out, TRY_LOG, head, rows)
    return len({r[1] for r in rows if r[2] == "no"})


# ------------------------------------------------------------------- report --

def report(out: Path, stage: str, panel: list, dev: list, res: dict, res_g: dict,
           methods: list, cand, gains: dict, keep: dict, bh: set, locked, meta: dict,
           tries: int) -> str:
    f3, pc = s12.f3, s12.pc
    st = STAGES[stage]
    dd = [panel[i]["date"] for i in dev]
    L = [f"# 12-month stock score test, round three: {st['title']} (try {st['try']})", "",
         f"Run: {dt.date.today()}. Code: scripts/score_signals.py (stage {stage}). Question: "
         f"does {st['title']}, added to the Product and strategy half, make the two-half "
         "score line up better with later 12-month returns?", "",
         f"Development: {len(dd)} quarter ends, {dd[0]} to {dd[-1]}. Measures ranked within "
         "the eight tech peer groups. Outcome: 12-month return minus the median of all tech "
         "filers on the same date. The 81 as they were: S&P 500 members on each date in the "
         f"eight groups ({meta['sp_source']}; Nasdaq-100-only members left out).", "",
         "## Coverage (eight tech groups, development average)", "",
         "| Sub-score | Share of tech filers with it |", "|---|---|"]
    for k, lab in (("valuation", "Valuation"), ("outlook", "Business outlook"),
                   ("rnd", "R&D"), ("newprod", "New products")):
        if k in panel[dev[0]]["coverage"]:
            L.append(f"| {lab} | "
                     f"{100 * statistics.mean(panel[i]['coverage'][k] for i in dev):.0f}% |")
    L += ["", "## Development quarters", ""]
    for u, title in UNIVERSES:
        L += [f"### {title}", "",
              "| Method | Rank correlation | Range | Top fifth minus bottom |", "|---|---|---|---|"]
        for m in methods:
            s = res[m.key][u]
            rc = s12.summ(s.get("rank_corr", []))
            L.append(f"| {m.label} | {f3(rc.get('mean'))} | {f3(rc.get('low'))} to "
                     f"{f3(rc.get('high'))} | {pc(s12.summ(s.get('spread', [])).get('mean'))} |")
        L += ["", "Returns by fifth of score, lowest to highest:", "",
              "| Method | 1 | 2 | 3 | 4 | 5 |", "|---|---|---|---|---|---|"]
        for m in methods:
            L.append(f"| {m.label} | " + " | ".join(
                pc(s12.summ(res[m.key][u].get(f"band{b}", [])).get("mean"))
                for b in range(1, 6)) + " |")
        L.append("")
    L += ["### Against the eight-group median instead", "",
          "| Method | Eight tech groups | The 81 as they were |", "|---|---|---|"]
    for m in methods:
        L.append(f"| {m.label} | " + " | ".join(
            f3(s12.summ(res_g[m.key][u].get("rank_corr", [])).get("mean")) for u in JUDGED)
            + " |")
    L += ["", "## Gains (development)", "",
          "Rank correlation gain each quarter on the same companies.", "",
          "| Gain | Universe | Mean | Range | Passes false-discovery check |",
          "|---|---|---|---|---|"]
    for (lab, u), g in gains.items():
        if not lab.startswith("Over round one") and not st.get("signal"):
            lab = "Over the same design at 50/50"
        L.append(f"| {lab} | {dict(UNIVERSES)[u]} | {f3(g.get('mean'))} | {f3(g.get('low'))} "
                 f"to {f3(g.get('high'))} | "
                 f"{'Yes' if (lab, u) in bh else ('No' if lab.startswith('Over round one') else '–')} |")
    if st.get("signal"):
        kept = all((keep[u].get("mean") or 0) > 0 for u in JUDGED)
        L += ["", f"Keep {st['title']} for the full design (development gain over the design "
              f"without it above zero for both the eight tech groups and the 81 as they "
              f"were): **{'yes' if kept else 'no'}**."]
    if FIT_W:
        dw = [w for d, w in sorted(FIT_W.items()) if d < s12.LOCK_FROM]
        lw = [w for d, w in sorted(FIT_W.items()) if d >= s12.LOCK_FROM]
        L += ["", f"Financials weight fitted each quarter from earlier quarters: "
              f"{min(dw):.2f} to {max(dw):.2f} in development, last {dw[-1]:.2f}"
              + (f"; {min(lw):.2f} to {max(lw):.2f} in the locked quarters" if lw else "")
              + ". The Product and strategy half gets the rest."]
    L += ["", "## Locked quarters", ""]
    verdict = "not decided"
    if locked is None:
        L.append("Not opened in this run (already opened once for this stage). See "
                 f"{LOCK_LOG}.")
    else:
        lres, ldates = locked
        L += [f"Opened once: {len(ldates)} quarter ends, {ldates[0]} to {ldates[-1]}.", "",
              "| Method | Universe | Rank correlation | Range | Top fifth minus bottom |",
              "|---|---|---|---|---|"]
        labels = {m.key: m.label for m in methods}
        for mk in lres:
            for u, title in UNIVERSES:
                rc = s12.summ(lres[mk][u].get("rank_corr", []))
                L.append(f"| {labels[mk]} | {title} | {f3(rc.get('mean'))} | "
                         f"{f3(rc.get('low'))} to {f3(rc.get('high'))} | "
                         f"{pc(s12.summ(lres[mk][u].get('spread', [])).get('mean'))} |")
        lo = {u: s12.summ(lres[cand.key][u].get("rank_corr", [])).get("low") for u in JUDGED}
        ok = all((lo[u] or -1) > 0 for u in JUDGED) and ("Over round one", "tech8") in bh
        verdict = "passes" if ok else "does not pass"
        L += ["", "Pass rule (locked rank correlation above zero across its range for the "
              "eight tech groups and for the 81 as they were, and a development gain over "
              "round one for the eight tech groups that passes the false-discovery check): "
              f"**{verdict}**."]
    L += ["", "## Notes", "",
          "- Diagnostics and baselines don't count as tries; only the candidate does.",
          f"- Candidate tries used so far, all rounds: {tries} of {sh.BUDGET}.",
          "- Per-company values stay on the runner; only these summaries are committed."]
    (out / f"REPORT_SIGNALS_{stage.upper()}.md").write_text("\n".join(L) + "\n")
    return verdict


def run_all(panel: list, out: Path, meta: dict, run_id: str, mvp: set, stage: str) -> dict:
    sh.TRAIN_GAP = s12.TRAIN_GAP
    out.mkdir(parents=True, exist_ok=True)
    st = STAGES[stage]
    cand = st["candidate"]
    methods = [CURRENT, ROUND1, ROUND2, BASE] + st.get("extra", []) + [cand] + st["diagnostics"]
    by = {m.key: m for m in methods}
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    if not dev:
        raise SystemExit("No development quarters.")
    res = evaluate(panel, methods, dev, mvp, which=0)
    res_g = evaluate(panel, methods, dev, mvp, which=1)
    gains = {}
    for u in JUDGED:
        gains[("Over round one", u)] = gain(res, cand.key, "equal", u)
    for u in JUDGED:
        gains[(f"Over the design without {st['title']}", u)] = gain(res, cand.key,
                                                                    st["without"], u)
    bh = {k for k in cc.bh({k: g.get("p") for k, g in gains.items()
                            if k[0] == "Over round one"})
          if (gains[k].get("mean") or 0) > 0}
    keep = {u: gains[(f"Over the design without {st['title']}", u)] for u in JUDGED}
    window = f"{panel[dev[0]]['date']} to {panel[dev[-1]]['date']}"
    sh.write_csv(out, f"summary_signals_{stage}.csv",
                 ["outcome", "method", "universe", "quarters", "rank_corr", "low", "high"],
                 [[o, m.key, u, s.get("quarters"), s12.fmt(s.get("mean")),
                   s12.fmt(s.get("low")), s12.fmt(s.get("high"))]
                  for o, rr in (("tech", res), ("group", res_g)) for m in methods
                  for u, _ in UNIVERSES
                  for s in [s12.summ(rr[m.key][u].get("rank_corr", []))]])
    tries = log_try(out, run_id, cand, res, window, ("Over round one", "tech8") in bh)
    locked = open_locked(out, panel, stage,
                         list(dict.fromkeys(["current", "equal", st["without"], cand.key])),
                         by, mvp)
    verdict = report(out, stage, panel, dev, res, res_g, methods, cand, gains, keep, bh,
                     locked, meta, tries)
    return {"res": res, "gains": gains, "keep": keep, "bh": bh, "locked": locked,
            "verdict": verdict, "tries": tries}


def main() -> int:
    stage = os.environ.get("SIGNAL_STAGE", "rnd")
    if stage not in STAGES:
        raise SystemExit(f"Unknown stage {stage}; known: {', '.join(STAGES)}")
    t0 = time.time()
    if locked_done(OUT, stage):
        print(f"Stage {stage} already ran its locked quarters; nothing to do.")
        return 0
    if stage == "newprod":
        import new_products as npd
        if not npd.COMPLETE.exists():
            raise SystemExit("New products data isn't complete yet "
                             "(scripts/new_products.py); no try used.")
    panel, meta = load(stage)
    run_id = f"{dt.date.today()} {os.environ.get('GITHUB_SHA', 'local')[:7]} round3"
    r = run_all(panel, OUT, meta, run_id, s12.mvp_tickers(), stage)
    print(f"stage {stage}: verdict {r['verdict']}, tries {r['tries']}; done in "
          f"{time.time() - t0:,.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
