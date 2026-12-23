"""First letter-grade test of the stock score (try 9 of 10): filings-based
signals graded against fixed bars (Kshitij, Dec 23: "maybe we start with a
bar", "agree with filings").

Each tech filer gets points 0 to 4 on each measure, against bars fixed from
the development years (the 20th, 40th, 60th and 80th percentiles of all
development-year values in its eight-group peer group, or of all tech filers
where the group has fewer than BAR_MIN values). Bars never move after that.

Areas and measures (higher is better unless marked):
- Financials: sales growth, gross margin, operating margin, free cash flow
  margin, operating income over invested capital.
- Product: R&D track record (sales growth over the last 5 years per unit of
  R&D spending in the years before: a simple form of Cohen, Diether and
  Malloy's "R&D ability"), R&D over sales, sales momentum.
- Strategy: the Strategy rubric from the latest 10-K (scripts/filings_signals.py),
  mentions per 10,000 words of network effects, switching costs, scale,
  cornered resources, aggregation and pricing evidence, and of disruptive
  rivals (lower is better); how alike the 10-K is to last year's (a big
  change counts against: "Lazy prices", Grove); and opportunistic insider
  buying over the last 6 months (Cohen, Malloy and Pomorski: trades by
  insiders who traded in each of the 3 prior years, other than in the same
  month every year).
- Valuation: earnings yield and free cash flow yield.

Area points are the average of the measures a company has (Financials needs
2). Overall points weigh Financials, Product and Strategy 1 each and
Valuation 0.5, and need Financials plus one more area. Grades: A+ from 3.25,
A from 2.75, B from 2.0, C from 1.25, D below.

Outcome: 12-month return minus the median of all tech filers on the same date.

Rules written before the run (Kshitij's new test bar, Dec 23):
- Spread each quarter: average outcome of A+ and A minus average of C and D
  (at least 5 companies on each side across tech filers, 3 inside the 81).
- Pass: the development spread across all tech filers is above zero; in the
  locked quarters the spread across all tech filers is above zero across its
  range; and inside the 81 as they were the locked spread is not below zero
  on average.
- Locked quarters open once (locked_log_grades.csv); one try.
- Analyst ratings (Finnhub, the 81) are a cross-check only, never an input.

Per-company values stay on the runner; only summaries are committed.

    python scripts/score_grades.py
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_measures as cm         # noqa: E402
import edgar_compare as ec            # noqa: E402
import filings_signals as fsig        # noqa: E402
import score_12m as s12               # noqa: E402
import score_harness as sh            # noqa: E402
import score_signals as sg            # noqa: E402

OUT = s12.OUT
LOCK_LOG = "locked_log_grades.csv"
TRY_LOG = "test_log_12m.csv"
TRY_KEY = "grades_filings"
BAR_MIN = 300
QS = (0.2, 0.4, 0.6, 0.8)
CUTS = [(3.25, "A+"), (2.75, "A"), (2.0, "B"), (1.25, "C"), (-1, "D")]
LETTERS = ["A+", "A", "B", "C", "D"]
TOP, BOTTOM = {"A+", "A"}, {"C", "D"}
MIN_SIDE = {"tech8": 5, "pit": 3, "mvp": 3}
UNIVERSES = sg.UNIVERSES
JUDGED = ["tech8", "pit"]
WEIGHTS = {"fin": 1.0, "prod": 1.0, "strat": 1.0, "val": 0.5}
AREA_NAMES = {"fin": "Financials", "prod": "Product", "strat": "Strategy", "val": "Valuation"}
MEASURES = {   # key: (area, direction, label)
    "fin_growth": ("fin", 1, "Sales growth"),
    "fin_gross": ("fin", 1, "Gross margin"),
    "fin_opm": ("fin", 1, "Operating margin"),
    "fin_fcf": ("fin", 1, "Free cash flow margin"),
    "fin_roic": ("fin", 1, "Operating income over invested capital"),
    "prod_track": ("prod", 1, "R&D track record"),
    "prod_rnd": ("prod", 1, "R&D over sales"),
    "prod_momentum": ("prod", 1, "Sales momentum"),
    "str_network": ("strat", 1, "Network effects (Helmer, Morningstar)"),
    "str_switching": ("strat", 1, "Switching costs (Helmer, Morningstar)"),
    "str_scale": ("strat", 1, "Scale (Helmer, Morningstar)"),
    "str_cornered": ("strat", 1, "Cornered resource and brand (Helmer, Morningstar)"),
    "str_aggregator": ("strat", 1, "Aggregation (Thompson)"),
    "str_pricing": ("strat", 1, "Pricing evidence (Morningstar)"),
    "str_disruption": ("strat", -1, "Disruptive rivals (Christensen)"),
    "str_same": ("strat", 1, "10-K alike last year's (Lazy prices, Grove)"),
    "str_insider": ("strat", 1, "Opportunistic insider buying"),
    "val_ey": ("val", 1, "Earnings yield"),
    "val_fcfy": ("val", 1, "Free cash flow yield"),
}
TENK_DAYS = 550
INSIDER_DAYS = 182
MIN_WORDS = 2000


# --------------------------------------------------------------- raw values --

def ratio(a, b):
    return None if a is None or not b or b <= 0 else a / b


def fin_raw(c) -> dict:
    if not c.cur or not c.fresh:
        return {}
    v = lambda f: c.v(0, f)
    out = {"fin_growth": cm.growth(c, 0, "revenue"),
           "fin_gross": ratio(v("gp"), v("revenue")),
           "fin_opm": ratio(v("opinc"), v("revenue")),
           "fin_fcf": ratio(v("fcf"), v("revenue")),
           "fin_roic": ratio(v("opinc"), v("invcap"))}
    return {k: x for k, x in out.items() if x is not None}


def track_record(c) -> float | None:
    """Average yearly sales growth over the last 5 years, divided by average
    R&D over sales in the 5 years before each (at least 3 of each)."""
    if not c.cur or not c.fresh:
        return None
    g = [x for x in (cm.growth(c, k, "revenue") for k in range(5)) if x is not None]
    r = [x for x in (ratio(c.v(k, "rnd"), c.v(k, "revenue")) for k in range(1, 6))
         if x is not None]
    if len(g) < 3 or len(r) < 3:
        return None
    mr = statistics.mean(r)
    return None if mr < 0.01 else statistics.mean(g) / mr


def tenk_index(path: Path) -> dict:
    """{cik: [(filed ordinal, words, sim, {family: count})]} sorted by date."""
    out = defaultdict(list)
    with path.open(newline="") as fh:
        for r in csv.DictReader(fh):
            out[r["cik"]].append((dt.date.fromisoformat(r["filed"]).toordinal(),
                                  int(r["words"] or 0),
                                  float(r["sim"]) if r["sim"] else None,
                                  {k: int(r[f"n_{k}"] or 0) for k in fsig.FAMILIES}))
    for v in out.values():
        v.sort(key=lambda x: x[0])
    return dict(out)


def strat_text(rows: list, asof: int) -> dict:
    """Rubric rates and similarity from the latest 10-K filed by asof."""
    xs = [r for r in rows if asof - TENK_DAYS < r[0] <= asof]
    if not xs:
        return {}
    _, words, sim, n = xs[-1]
    out = {}
    if words >= MIN_WORDS:
        for k in fsig.FAMILIES:
            out[f"str_{k}"] = 10000 * n[k] / words
    if sim is not None:
        out["str_same"] = sim
    return out


def insider_index(path: Path) -> dict:
    """{issuer cik: [(trans ordinal, filed ordinal, owner, code)]}."""
    out = defaultdict(list)
    with path.open(newline="") as fh:
        for r in csv.DictReader(fh):
            try:
                out[r["issuer_cik"]].append((dt.date.fromisoformat(r["trans_date"]).toordinal(),
                                             dt.date.fromisoformat(r["filed"]).toordinal(),
                                             r["owner_cik"], r["code"]))
            except ValueError:
                continue
    return dict(out)


def insider_signal(trades: list, asof: int) -> float | None:
    """(opportunistic buys - sells) / (buys + sells) over the last 6 months.
    An insider is classifiable if they traded in each of the 3 calendar years
    before a trade; the trade is routine if they also traded in the same
    month in each of those years (Cohen, Malloy and Pomorski)."""
    by_owner = defaultdict(set)
    for td, fd, owner, _ in trades:
        if fd <= asof and owner:
            d = dt.date.fromordinal(td)
            by_owner[owner].add((d.year, d.month))
    buys = sells = 0
    for td, fd, owner, code in trades:
        if not (asof - INSIDER_DAYS < fd <= asof) or not owner:
            continue
        d = dt.date.fromordinal(td)
        months = by_owner[owner]
        years = {y for y, _ in months}
        if not all(d.year - k in years for k in (1, 2, 3)):
            continue
        if all((d.year - k, d.month) in months for k in (1, 2, 3)):
            continue                       # routine
        if code == "P":
            buys += 1
        elif code == "S":
            sells += 1
    return None if buys + sells == 0 else (buys - sells) / (buys + sells)


def make_extra(tenk: dict, ins: dict):
    """The load hook: raw grade measures for each feature row."""
    def extra(ed, res, asof, q, cik_of):
        for t, f in q["features"].items():
            c = res["universe"][t]["ctx"]
            raw = fin_raw(c)
            tr = track_record(c)
            if tr is not None:
                raw["prod_track"] = tr
            if "rnd_sales" in f.get("rnd", {}):
                raw["prod_rnd"] = f["rnd"]["rnd_sales"]
            if f.get("out", {}).get("momentum") is not None:
                raw["prod_momentum"] = f["out"]["momentum"]
            cik = cik_of.get(t)
            raw.update(strat_text(tenk.get(cik, []), asof))
            s = insider_signal(ins.get(cik, []), asof)
            if s is not None:
                raw["str_insider"] = s
            val = f.get("val", {})
            if "earnings_yield" in val:
                raw["val_ey"] = val["earnings_yield"]
            if "fcf_yield" in val:
                raw["val_fcfy"] = val["fcf_yield"]
            f["graw"] = raw
    return extra


# --------------------------------------------------------------------- bars --

def quantiles(xs: list) -> list:
    s = sorted(xs)
    return [s[min(len(s) - 1, int(p * len(s)))] for p in QS]


def fit_bars(panel: list, dev: list) -> dict:
    """{measure: {group or "all": [4 bars]}} from development quarters only,
    tech filers only, values signed so higher is better."""
    pool = defaultdict(lambda: defaultdict(list))
    for i in dev:
        for f in panel[i]["features"].values():
            g = f.get("g8")
            if not g:
                continue
            for k, x in f.get("graw", {}).items():
                y = MEASURES[k][1] * x
                pool[k][g].append(y)
                pool[k]["all"].append(y)
    bars = {}
    for k, by in pool.items():
        bars[k] = {g: quantiles(v) for g, v in by.items() if g == "all" or len(v) >= BAR_MIN}
    return bars


def points(bars: dict, k: str, g: str, x: float) -> int | None:
    b = bars.get(k, {})
    q = b.get(g) or b.get("all")
    if not q:
        return None
    y = MEASURES[k][1] * x
    return sum(y >= v for v in q)


def letter(p: float) -> str:
    return next(l for cut, l in CUTS if p >= cut)


def grade(f: dict, bars: dict) -> dict | None:
    """{"areas": {area: points}, "overall": points, "letter": ...} or None."""
    by_area = defaultdict(list)
    for k, x in f.get("graw", {}).items():
        p = points(bars, k, f.get("g8"), x)
        if p is not None:
            by_area[MEASURES[k][0]].append(p)
    areas = {a: statistics.mean(v) for a, v in by_area.items()
             if v and (a != "fin" or len(v) >= 2)}
    if "fin" not in areas or len(areas) < 2:
        return None
    w = sum(WEIGHTS[a] for a in areas)
    overall = sum(WEIGHTS[a] * p for a, p in areas.items()) / w
    return {"areas": areas, "overall": overall, "letter": letter(overall)}


# ----------------------------------------------------------------- evaluate --

def quarter_stats(q: dict, grades: dict, u: str, mvp: set) -> dict:
    keep = sg.dc.universe(q, u, mvp)
    rows = [(grades[t], q["outcomes"][t][0]) for t in keep
            if t in grades and q["outcomes"].get(t, (None,))[0] is not None]
    out = {"n": float(len(rows))}
    by = defaultdict(list)
    for gr, x in rows:
        by[gr["letter"]].append(x)
    for l in LETTERS:
        if by[l]:
            out[f"mean_{l}"] = statistics.mean(by[l])
            out[f"share_{l}"] = len(by[l]) / len(rows)
    top = [x for gr, x in rows if gr["letter"] in TOP]
    bot = [x for gr, x in rows if gr["letter"] in BOTTOM]
    if len(top) >= MIN_SIDE[u] and len(bot) >= MIN_SIDE[u]:
        out["spread"] = statistics.mean(top) - statistics.mean(bot)
    if len(top) >= MIN_SIDE[u] and rows:
        out["top_vs_all"] = statistics.mean(top) - statistics.mean(x for _, x in rows)
    if len(rows) >= sg.MIN_N[u]:
        out["rank_corr"] = ec.spearman([gr["overall"] for gr, _ in rows], [x for _, x in rows])
        for a in AREA_NAMES:
            ar = [(gr["areas"][a], x) for gr, x in rows if a in gr["areas"]]
            if len(ar) >= sg.MIN_N[u]:
                out[f"rc_{a}"] = ec.spearman([p for p, _ in ar], [x for _, x in ar])
    if u == "tech8":
        sp = [q["outcomes"][t][0] for t in q["members"]
              if q["outcomes"].get(t, (None,))[0] is not None]
        if top and len(sp) >= 50:
            out["top_vs_sp500"] = statistics.mean(top) - statistics.mean(sp)
    return out


def evaluate(panel: list, idx: list, bars: dict, mvp: set) -> dict:
    """{universe: {measure: [(date, value)]}} over the quarters in idx."""
    res = defaultdict(lambda: defaultdict(list))
    for i in idx:
        q = panel[i]
        grades = {t: g for t, f in q["features"].items() if (g := grade(f, bars))}
        for u, _ in UNIVERSES:
            for k, v in quarter_stats(q, grades, u, mvp).items():
                res[u][k].append((q["date"], v))
    return res


def coverage(panel: list, dev: list) -> dict:
    cov = defaultdict(list)
    for i in dev:
        tech = [f for f in panel[i]["features"].values() if f.get("g8")]
        n = max(1, len(tech))
        for k in MEASURES:
            cov[k].append(sum(k in f.get("graw", {}) for f in tech) / n)
    return {k: statistics.mean(v) for k, v in cov.items()}


def locked_done(out: Path) -> bool:
    p = out / LOCK_LOG
    return p.exists() and len(p.read_text().strip().splitlines()) > 1


def open_locked(out: Path, panel: list, bars: dict, mvp: set):
    if locked_done(out):
        print("The grades test's locked quarters were already opened once; not opened again.")
        return None
    idx = [i for i, q in enumerate(panel) if q["date"] >= s12.LOCK_FROM]
    if not idx:
        return None
    res = evaluate(panel, idx, bars, mvp)
    rows = []
    for u, _ in UNIVERSES:
        for k in ("spread", "top_vs_all", "top_vs_sp500", "rank_corr", "n"):
            st = s12.summ(res[u].get(k, []))
            rows.append([dt.date.today().isoformat(), TRY_KEY, u, k, st.get("quarters"),
                         s12.fmt(st.get("mean")), s12.fmt(st.get("low")), s12.fmt(st.get("high"))])
    sh.write_csv(out, LOCK_LOG, ["opened", "method", "universe", "measure", "quarters", "mean",
                                 "low", "high"], rows)
    return res, [panel[i]["date"] for i in idx]


def log_try(out: Path, run_id: str, res: dict, window: str) -> int:
    path = out / TRY_LOG
    head = ["run", "method", "baseline", "window", "quarters", "rank_corr_all",
            "rank_corr_tech", "rank_corr_mvp", "gain_tech", "passes_false_discovery_check"]
    rows = []
    if path.exists():
        with path.open() as f:
            rows = [r for r in list(csv.reader(f))[1:] if r and not (r[1] == TRY_KEY)]
    rc = {u: s12.summ(res[u].get("rank_corr", [])) for u in ("tech8", "pit", "mvp")}
    sp = s12.summ(res["tech8"].get("spread", []))
    # For this row: rank_corr_all holds the 81 as they were; gain_tech holds the
    # development A-minus-C/D spread across tech filers (REPORT_GRADES.md).
    rows.append([run_id, TRY_KEY, "no", window, rc["tech8"].get("quarters"),
                 s12.fmt(rc["pit"].get("mean")), s12.fmt(rc["tech8"].get("mean")),
                 s12.fmt(rc["mvp"].get("mean")), s12.fmt(sp.get("mean")), ""])
    sh.write_csv(out, TRY_LOG, head, rows)
    return len({r[1] for r in rows if r[2] == "no"})


# ---------------------------------------------------------- ratings check --

def ratings_crosscheck(panel: list, bars: dict, mvp: set) -> dict:
    """Finnhub's monthly analyst counts for the 81 against the grades on the
    same quarter ends: how far back it reaches, and how the two line up.
    Aggregates only; nothing per company is written or printed."""
    key = os.environ.get("FINNHUB_API_KEY", "").strip()
    if not key:
        return {"note": "no Finnhub key on this run"}
    buy = {}
    months = []
    for i, t in enumerate(sorted(mvp)):
        if i:
            time.sleep(1.1)
        url = "https://finnhub.io/api/v1/stock/recommendation?" + urllib.parse.urlencode(
            {"symbol": t.replace("-", "."), "token": key})
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    url, headers={"User-Agent": "invest-with-ai score test"}), timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
        except Exception:                    # noqa: BLE001 - counted below
            continue
        rows = {}
        for x in data if isinstance(data, list) else []:
            try:
                p = dt.date.fromisoformat(str(x["period"])[:10])
                n = sum(int(x.get(k) or 0) for k in ("strongBuy", "buy", "hold", "sell",
                                                     "strongSell"))
                if n:
                    rows[p] = (int(x.get("strongBuy") or 0) + int(x.get("buy") or 0)) / n
            except (KeyError, TypeError, ValueError):
                continue
        if rows:
            buy[t] = rows
            months.append(len(rows))
    out = {"companies": len(buy), "of": len(mvp)}
    if not buy:
        return out
    first = min(min(r) for r in buy.values())
    out.update(earliest=first.isoformat(), median_months=statistics.median(months),
               max_months=max(months))
    rcs, gaps = [], []
    for q in panel:
        d = q["date"]
        grades = {t: g for t, f in q["features"].items() if t in buy and (g := grade(f, bars))}
        pairs = []
        for t, g in grades.items():
            near = [p for p in buy[t] if 0 <= (d - p).days <= 45]
            if near:
                pairs.append((g, buy[t][max(near)]))
        if len(pairs) >= 15:
            rcs.append((d, ec.spearman([g["overall"] for g, _ in pairs], [b for _, b in pairs])))
            top = [b for g, b in pairs if g["letter"] in TOP]
            bot = [b for g, b in pairs if g["letter"] in BOTTOM]
            if top and bot:
                gaps.append((d, statistics.mean(top) - statistics.mean(bot)))
    out["quarters"] = len(rcs)
    if rcs:
        out["rank_corr"] = statistics.mean(v for _, v in rcs)
    if gaps:
        out["buy_gap"] = statistics.mean(v for _, v in gaps)
    return out


# ------------------------------------------------------------------- report --

def report(out: Path, panel: list, dev: list, res: dict, cov: dict, locked, meta: dict,
           tries: int, check: dict, bars: dict) -> str:
    f3, pc = s12.f3, s12.pc
    dd = [panel[i]["date"] for i in dev]
    L = ["# First letter-grade test: filings-based signals (try 9)", "",
         f"Run: {dt.date.today()}. Code: scripts/score_grades.py. Development: {len(dd)} quarter "
         f"ends, {dd[0]} to {dd[-1]}. Bars fixed from development years only, within the eight "
         "tech peer groups. Outcome: 12-month return minus the median of all tech filers. The 81 "
         f"as they were: S&P 500 members on each date in the eight groups ({meta['sp_source']}).",
         "", "## Coverage (tech filers, development average)", "",
         "| Measure | Area | Share with it |", "|---|---|---|"]
    for k, (a, _, lab) in MEASURES.items():
        L.append(f"| {lab} | {AREA_NAMES[a]} | {100 * cov.get(k, 0):.0f}% |")
    L += ["", "## Development quarters", ""]
    for u, title in UNIVERSES:
        s = res[u]
        L += [f"### {title}", "",
              "| Grade | Share of companies | Average 12-month return against all tech |",
              "|---|---|---|"]
        for l in LETTERS:
            L.append(f"| {l} | {100 * (s12.summ(s.get(f'share_{l}', [])).get('mean') or 0):.0f}% | "
                     f"{pc(s12.summ(s.get(f'mean_{l}', [])).get('mean'))} |")
        sp = s12.summ(s.get("spread", []))
        rc = s12.summ(s.get("rank_corr", []))
        L += ["", f"A+ and A minus C and D: {pc(sp.get('mean'))} ({pc(sp.get('low'))} to "
              f"{pc(sp.get('high'))}), {sp.get('quarters', 0)} quarters. Rank correlation of "
              f"overall points: {f3(rc.get('mean'))} ({f3(rc.get('low'))} to {f3(rc.get('high'))}).",
              ""]
        if u == "tech8":
            vs = s12.summ(s.get("top_vs_sp500", []))
            L += [f"A+ and A minus the S&P 500 (equal weight, all sectors): {pc(vs.get('mean'))} "
                  f"({pc(vs.get('low'))} to {pc(vs.get('high'))}). Tech beat the S&P 500 in most "
                  "of these years, so this flatters any tech list.", ""]
        if u == "pit":
            vs = s12.summ(s.get("top_vs_all", []))
            L += [f"A+ and A minus the 81 as they were (equal weight): {pc(vs.get('mean'))} "
                  f"({pc(vs.get('low'))} to {pc(vs.get('high'))}).", ""]
        L += ["Rank correlation of each area's points:", "", "| Area | Rank correlation |",
              "|---|---|"]
        for a, name in AREA_NAMES.items():
            L.append(f"| {name} | {f3(s12.summ(s.get(f'rc_{a}', [])).get('mean'))} |")
        L.append("")
    L += ["## Locked quarters", ""]
    verdict = "not decided"
    dev_sp = s12.summ(res["tech8"].get("spread", [])).get("mean") or -1
    if locked is None:
        L.append(f"Not opened in this run (already opened once). See {LOCK_LOG}.")
    else:
        lres, ldates = locked
        L += [f"Opened once: {len(ldates)} quarter ends, {ldates[0]} to {ldates[-1]}.", "",
              "| Universe | A+ and A minus C and D | Range | A+ and A minus all | Rank correlation |",
              "|---|---|---|---|---|"]
        for u, title in UNIVERSES:
            sp = s12.summ(lres[u].get("spread", []))
            ta = s12.summ(lres[u].get("top_vs_all", []))
            rc = s12.summ(lres[u].get("rank_corr", []))
            L.append(f"| {title} | {pc(sp.get('mean'))} | {pc(sp.get('low'))} to "
                     f"{pc(sp.get('high'))} | {pc(ta.get('mean'))} | {f3(rc.get('mean'))} |")
        vs = s12.summ(lres["tech8"].get("top_vs_sp500", []))
        L += ["", f"A+ and A minus the S&P 500 (equal weight): {pc(vs.get('mean'))}.", ""]
        t_lo = s12.summ(lres["tech8"].get("spread", [])).get("low")
        p_mean = s12.summ(lres["pit"].get("spread", [])).get("mean")
        ok = dev_sp > 0 and (t_lo or -1) > 0 and p_mean is not None and p_mean >= 0
        verdict = "passes" if ok else "does not pass"
        L.append("Pass rule (development spread across tech filers above zero; locked spread "
                 "across tech filers above zero across its range; locked spread inside the 81 "
                 f"as they were not below zero on average): **{verdict}**.")
    L += ["", "## Analyst ratings cross-check (not an input)", ""]
    if check.get("companies"):
        L.append(f"Finnhub monthly analyst counts for {check['companies']} of {check['of']} MVP "
                 f"companies, earliest month {check.get('earliest')}, median "
                 f"{check.get('median_months')} months per company. Quarters with both: "
                 f"{check.get('quarters', 0)}.")
        if "rank_corr" in check:
            L.append(f"Rank correlation between overall grade points and the share of analysts "
                     f"rating buy: {f3(check['rank_corr'])}. A+ and A minus C and D in that share: "
                     f"{pc(check.get('buy_gap'))}.")
    else:
        L.append(f"Not run: {check.get('note', 'no ratings returned')}.")
    L += ["", "## Notes", "",
          "- Bars are fixed from development years and never refit; only one try is used.",
          "- The Strategy rubric is counted by fixed word rules from each 10-K filed before the "
          "date; no language model reads the text.",
          "- R&D track record is a simple form of the published measure: sales growth per unit "
          "of earlier R&D.",
          f"- Candidate tries used so far, all rounds: {tries} of {sh.BUDGET}.",
          "- Per-company values stay on the runner; only these summaries are committed."]
    (out / "REPORT_GRADES.md").write_text("\n".join(L) + "\n")
    return verdict


def run_all(panel: list, out: Path, meta: dict, run_id: str, mvp: set,
            check_fn=ratings_crosscheck) -> dict:
    sh.TRAIN_GAP = s12.TRAIN_GAP
    out.mkdir(parents=True, exist_ok=True)
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    if not dev:
        raise SystemExit("No development quarters.")
    bars = fit_bars(panel, dev)
    res = evaluate(panel, dev, bars, mvp)
    cov = coverage(panel, dev)
    sh.write_csv(out, "bars_grades.csv", ["measure", "group", "bar_D_to_C", "bar_C_to_B",
                                          "bar_B_to_A", "bar_A_to_A+"],
                 [[k, g] + [s12.fmt(v, 6) for v in q] for k, by in sorted(bars.items())
                  for g, q in sorted(by.items())])
    window = f"{panel[dev[0]]['date']} to {panel[dev[-1]]['date']}"
    tries = log_try(out, run_id, res, window)
    locked = open_locked(out, panel, bars, mvp)
    check = check_fn(panel, bars, mvp) if check_fn else {}
    verdict = report(out, panel, dev, res, cov, locked, meta, tries, check, bars)
    return {"res": res, "bars": bars, "locked": locked, "verdict": verdict, "tries": tries,
            "check": check}


def main() -> int:
    t0 = time.time()
    if locked_done(OUT):
        print("The grades test already ran its locked quarters; nothing to do.")
        return 0
    if not fsig.COMPLETE.exists():
        raise SystemExit("Filings data isn't complete yet (scripts/filings_signals.py); "
                         "no try used.")
    tenk = tenk_index(fsig.TENK)
    ins = insider_index(fsig.INSIDER)
    print(f"10-K rows for {len(tenk):,} companies; insider trades for {len(ins):,}", flush=True)
    panel, meta = sg.load("grades", extra=make_extra(tenk, ins))
    run_id = f"{dt.date.today()} {os.environ.get('GITHUB_SHA', 'local')[:7]} grades"
    r = run_all(panel, OUT, meta, run_id, s12.mvp_tickers())
    print(f"grades test: verdict {r['verdict']}, tries {r['tries']}; done in "
          f"{time.time() - t0:,.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
