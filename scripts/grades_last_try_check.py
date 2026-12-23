"""Free dry run, no try: which letter-grade design is worth the last try?

Rules, designs and the pass bar for the last try are written down first in
data/company/harness_12m/PLAN_LAST_TRY.md. This script reads development
quarters only (quarter ends before the locked start) and refuses any later
quarter, so it uses no try.

Inside development it splits a pick window (bars and measure choices) from a
check window (judging), four quarters apart so no 12-month return overlaps.

Designs (bars x signals):
- try9: bars across all tech filers in each of the eight groups, all measures
  (the reference).
- peer_all: bars within each peer group, where a peer group is one of the
  eight groups split into thirds by market value on each date.
- peer_nowords: peer bars without the Strategy word-count measures.
- peer_picked: peer bars, only measures whose pick-window rank order is above
  zero both across tech filers and inside the 81 as they were.
- curve_nowords / curve_picked: grades by position inside each peer group on
  each date (10% A+, 20% A, 40% B, 20% C, 10% D).
Today's Basic score is shown as a reference (rank order only).

Only summaries are written (REPORT_LAST_TRY_CHECK.md); per-company values stay
on the runner.

    python scripts/grades_last_try_check.py
"""
from __future__ import annotations

import datetime as dt
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edgar_compare as ec            # noqa: E402
import score_12m as s12               # noqa: E402
import score_grades as sgr            # noqa: E402

REPORT = "REPORT_LAST_TRY_CHECK.md"
PICK_END = dt.date(2017, 6, 30)
CHECK_FROM = dt.date(2018, 6, 30)
CELL_MIN = 150          # values a peer-group cell needs for its own bars
CURVE = [(0.10, "A+"), (0.30, "A"), (0.70, "B"), (0.90, "C"), (1.01, "D")]
CURVE_MIN = 10          # companies a cell needs on a date for its own curve
WORDS = {k for k in sgr.MEASURES if k.startswith("str_") and k != "str_insider"}
NEED_RC = 0.05          # PLAN_LAST_TRY.md rule 1


# -------------------------------------------------------------- peer groups --

def add_size(q: dict) -> None:
    """f["cell"] = (eight group, size third by market value on this date)."""
    by = defaultdict(list)
    for t, f in q["features"].items():
        if f.get("g8") and f.get("mcap"):
            by[f["g8"]].append((f["mcap"], t))
    for g, xs in by.items():
        xs.sort()
        n = len(xs)
        for i, (_, t) in enumerate(xs):
            q["features"][t]["cell"] = (g, ("small", "mid", "large")[min(2, 3 * i // n)])


def make_extra(tenk: dict, ins: dict):
    base = sgr.make_extra(tenk, ins)

    def extra(ed, res, asof, q, cik_of):
        base(ed, res, asof, q, cik_of)
        for t, f in q["features"].items():
            try:
                m = res["universe"][t]["ctx"].mcap(0)
            except Exception:              # noqa: BLE001 - market value missing
                m = None
            if m and m > 0:
                f["mcap"] = m
        add_size(q)
    return extra


# --------------------------------------------------------------------- bars --

def check_dev(panel: list, idx: list) -> None:
    for i in idx:
        if panel[i]["date"] >= s12.LOCK_FROM:
            raise AssertionError("a locked quarter reached the free dry run")


def fit_cell_bars(panel: list, idx: list) -> dict:
    """{measure: {cell, group or "all": [4 bars]}} from the quarters in idx."""
    check_dev(panel, idx)
    pool = defaultdict(lambda: defaultdict(list))
    for i in idx:
        for f in panel[i]["features"].values():
            g = f.get("g8")
            if not g:
                continue
            for k, x in f.get("graw", {}).items():
                y = sgr.MEASURES[k][1] * x
                pool[k]["all"].append(y)
                pool[k][g].append(y)
                if f.get("cell"):
                    pool[k][f["cell"]].append(y)
    out = {}
    for k, by in pool.items():
        out[k] = {c: sgr.quantiles(v) for c, v in by.items()
                  if c == "all" or (isinstance(c, tuple) and len(v) >= CELL_MIN)
                  or (not isinstance(c, tuple) and len(v) >= sgr.BAR_MIN)}
    return out


def cell_points(bars: dict, k: str, f: dict, x: float):
    b = bars.get(k, {})
    q = b.get(f.get("cell")) or b.get(f.get("g8")) or b.get("all")
    if not q:
        return None
    return sum(sgr.MEASURES[k][1] * x >= v for v in q)


def overall(by_area: dict):
    areas = {a: statistics.mean(v) for a, v in by_area.items()
             if v and (a != "fin" or len(v) >= 2)}
    if "fin" not in areas or len(areas) < 2:
        return None
    w = sum(sgr.WEIGHTS[a] for a in areas)
    return areas, sum(sgr.WEIGHTS[a] * p for a, p in areas.items()) / w


def bar_grades(q: dict, bars: dict, keep: set, cell: bool) -> dict:
    out = {}
    for t, f in q["features"].items():
        if not f.get("g8"):
            continue
        by_area = defaultdict(list)
        for k, x in f.get("graw", {}).items():
            if k not in keep:
                continue
            p = cell_points(bars, k, f, x) if cell else sgr.points(bars, k, f.get("g8"), x)
            if p is not None:
                by_area[sgr.MEASURES[k][0]].append(p)
        r = overall(by_area)
        if r:
            out[t] = {"areas": r[0], "overall": r[1], "letter": sgr.letter(r[1])}
    return out


def curve_grades(q: dict, keep: set) -> dict:
    """Per date: each measure ranked inside its peer cell (0 to 4 points by
    position), area and overall points as for bars, then letters by position
    of overall points inside the cell."""
    cells = defaultdict(list)
    for t, f in q["features"].items():
        if f.get("g8"):
            cells[f.get("cell") or f["g8"]].append(t)
    groups = defaultdict(list)
    for c, ts in cells.items():
        groups[c[0] if isinstance(c, tuple) else c].extend(ts)

    def home(t):
        c = q["features"][t].get("cell")
        if c and len(cells[c]) >= CURVE_MIN:
            return cells[c]
        return groups[q["features"][t]["g8"]]

    pts = defaultdict(lambda: defaultdict(list))
    done = {}
    for t in [t for ts in cells.values() for t in ts]:
        peers = tuple(sorted(home(t)))
        if peers not in done:
            by_k = {}
            for k in keep:
                xs = [(sgr.MEASURES[k][1] * q["features"][p]["graw"][k], p) for p in peers
                      if k in q["features"][p].get("graw", {})]
                if len(xs) >= CURVE_MIN:
                    xs.sort()
                    n = len(xs)
                    by_k[k] = {p: min(4, 5 * j // n) for j, (_, p) in enumerate(xs)}
            done[peers] = by_k
        for k, m in done[peers].items():
            if t in m:
                pts[t][sgr.MEASURES[k][0]].append(m[t])
    scores = {}
    for t, by_area in pts.items():
        r = overall(by_area)
        if r:
            scores[t] = r
    out = {}
    for t, (areas, o) in scores.items():
        peers = [p for p in home(t) if p in scores]
        if len(peers) < CURVE_MIN:
            continue
        below = sum(scores[p][1] > o for p in peers)
        pos = below / len(peers)                    # share ranked above
        out[t] = {"areas": areas, "overall": o,
                  "letter": next(l for cut, l in CURVE if pos < cut)}
    return out


# ---------------------------------------------------------- measure picking --

def pick_measures(panel: list, idx: list, mvp: set) -> set:
    """Measures with a pick-window rank order above zero both across tech
    filers and inside the 81 as they were (raw signed values)."""
    check_dev(panel, idx)
    rc = defaultdict(lambda: defaultdict(list))
    for i in idx:
        q = panel[i]
        for u in ("tech8", "pit"):
            keep = sgr.sg.dc.universe(q, u, mvp)
            for k in sgr.MEASURES:
                rows = [(sgr.MEASURES[k][1] * q["features"][t]["graw"][k], q["outcomes"][t][0])
                        for t in keep if k in q["features"][t].get("graw", {})
                        and q["outcomes"].get(t, (None,))[0] is not None]
                v = (ec.spearman([a for a, _ in rows], [b for _, b in rows])
                     if len(rows) >= sgr.sg.MIN_N[u] else None)
                if v is not None:
                    rc[k][u].append(v)
    return {k for k, by in rc.items()
            if by["tech8"] and by["pit"] and statistics.mean(by["tech8"]) > 0
            and statistics.mean(by["pit"]) > 0}


# ----------------------------------------------------------------- evaluate --

def evaluate(panel: list, idx: list, grade_fn, mvp: set) -> dict:
    check_dev(panel, idx)
    res = defaultdict(lambda: defaultdict(list))
    for i in idx:
        q = panel[i]
        grades = grade_fn(q)
        for u in ("tech8", "pit"):
            for k, v in sgr.quarter_stats(q, grades, u, mvp).items():
                res[u][k].append((q["date"], v))
    return res


def basic_ref(panel: list, idx: list, mvp: set) -> dict:
    check_dev(panel, idx)
    res = defaultdict(list)
    for i in idx:
        q = panel[i]
        for u in ("tech8", "pit"):
            rows = [(q["features"][t]["score"], q["outcomes"][t][0])
                    for t in sgr.sg.dc.universe(q, u, mvp)
                    if q["features"][t].get("score") is not None
                    and q["outcomes"].get(t, (None,))[0] is not None]
            rc = (ec.spearman([a for a, _ in rows], [b for _, b in rows])
                  if len(rows) >= sgr.sg.MIN_N[u] else None)
            if rc is not None:
                res[u].append((q["date"], rc))
    return res


def qualifies(r: dict) -> bool:
    rc, sp = s12.summ(r["tech8"].get("rank_corr", [])), s12.summ(r["tech8"].get("spread", []))
    prc = s12.summ(r["pit"].get("rank_corr", [])).get("mean")
    psp = s12.summ(r["pit"].get("spread", [])).get("mean")
    return ((rc.get("mean") or -1) >= NEED_RC and (rc.get("low") or -1) > 0
            and (sp.get("low") or -1) > 0 and prc is not None and prc >= 0
            and psp is not None and psp >= 0)


def designs(panel: list, pick: list, mvp: set) -> list:
    """[(key, label, grade_fn, measures)] with bars from the pick window."""
    all_k = set(sgr.MEASURES)
    nowords = all_k - WORDS
    picked = pick_measures(panel, pick, mvp)
    try9 = sgr.fit_bars(panel, pick)
    cellb = fit_cell_bars(panel, pick)
    return [
        ("try9", "Try 9: bars across all tech filers, all measures",
         lambda q: bar_grades(q, try9, all_k, False), all_k),
        ("peer_all", "Peer bars, all measures", lambda q: bar_grades(q, cellb, all_k, True), all_k),
        ("peer_nowords", "Peer bars, no word counts",
         lambda q: bar_grades(q, cellb, nowords, True), nowords),
        ("peer_picked", "Peer bars, picked measures",
         lambda q: bar_grades(q, cellb, picked, True), picked),
        ("curve_nowords", "Curve, no word counts", lambda q: curve_grades(q, nowords), nowords),
        ("curve_picked", "Curve, picked measures", lambda q: curve_grades(q, picked), picked),
    ]


def run_all(panel: list, mvp: set) -> dict:
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    pick = [i for i in dev if panel[i]["date"] <= PICK_END]
    check = [i for i in dev if panel[i]["date"] >= CHECK_FROM]
    check_dev(panel, dev)
    out = {"pick": pick, "check": check, "rows": []}
    for key, label, fn, keep in designs(panel, pick, mvp):
        r = evaluate(panel, check, fn, mvp)
        out["rows"].append((key, label, r, sorted(keep), qualifies(r)))
        print(f"{key}: tech rc {s12.summ(r['tech8'].get('rank_corr', [])).get('mean')}, "
              f"pit rc {s12.summ(r['pit'].get('rank_corr', [])).get('mean')}", flush=True)
    out["basic"] = basic_ref(panel, check, mvp)
    q = [x for x in out["rows"] if x[4]]
    if q:
        best = max(s12.summ(x[2]["pit"].get("rank_corr", [])).get("mean") or -1 for x in q)
        tied = [x for x in q if (s12.summ(x[2]["pit"].get("rank_corr", [])).get("mean") or -1)
                >= best - 0.01]
        order = [k for k in ("peer_picked", "peer_nowords", "peer_all", "try9",
                             "curve_picked", "curve_nowords")]
        tied.sort(key=lambda x: (len(x[3]), order.index(x[0])))
        out["choice"] = tied[0][0]
    else:
        out["choice"] = None
    return out


# ------------------------------------------------------------------- report --

def cell(st: dict, pct: bool = False) -> str:
    f = s12.pc if pct else s12.f3
    if st.get("mean") is None:
        return "n/a"
    return f"{f(st['mean'])} ({f(st.get('low'))} to {f(st.get('high'))})"


def report(panel: list, r: dict, meta: dict) -> str:
    p, c = [panel[i]["date"] for i in r["pick"]], [panel[i]["date"] for i in r["check"]]
    L = ["# Free dry run: letter-grade designs for the last try (no try)", "",
         f"Run: {dt.date.today()}. Code: scripts/grades_last_try_check.py. Rules written first: "
         "PLAN_LAST_TRY.md. Development quarters only; the locked quarters are not read.", "",
         f"Pick window (bars and measure choices): {p[0]} to {p[-1]} ({len(p)} quarter ends). "
         f"Check window (judging): {c[0]} to {c[-1]} ({len(c)}). Outcome: 12-month return minus "
         f"the median of all tech filers. The 81 as they were: {meta['sp_source']}.", "",
         "## Check window", "",
         "| Design | Tech filers: rank order | Tech filers: A+/A minus C/D | "
         "The 81: rank order | The 81: A+/A minus C/D | The 81: share A+/A, C/D | Qualifies |",
         "|---|---|---|---|---|---|---|"]
    for key, label, res, keep, ok in r["rows"]:
        sh = {l: statistics.mean([v for _, v in res["pit"].get(f"share_{l}", [])] or [0])
              for l in sgr.LETTERS}
        L.append(f"| {label} | {cell(s12.summ(res['tech8'].get('rank_corr', [])))} | "
                 f"{cell(s12.summ(res['tech8'].get('spread', [])), True)} | "
                 f"{cell(s12.summ(res['pit'].get('rank_corr', [])))} | "
                 f"{cell(s12.summ(res['pit'].get('spread', [])), True)} | "
                 f"{sh['A+'] + sh['A']:.0%}, {sh['C'] + sh['D']:.0%} | {'yes' if ok else 'no'} |")
    b = r["basic"]
    L += [f"| Today's Basic score (reference, not a grade) | {cell(s12.summ(b['tech8']))} | "
          f"| {cell(s12.summ(b['pit']))} | | | |", ""]
    picked = next(x[3] for x in r["rows"] if x[0] == "peer_picked")
    L += ["Picked measures (pick window, above zero across tech filers and inside the 81): " +
          (", ".join(sgr.MEASURES[k][2] for k in picked) or "none") + ".", ""]
    L += ["## Grade averages inside the 81, check window", "",
          "| Design | A+ | A | B | C | D |", "|---|---|---|---|---|---|"]
    for key, label, res, keep, ok in r["rows"]:
        L.append(f"| {label} | " + " | ".join(
            s12.pc(s12.summ(res['pit'].get(f'mean_{l}', [])).get('mean')) or "n/a"
            for l in sgr.LETTERS) + " |")
    choice = r["choice"]
    L += ["", "## Verdict (PLAN_LAST_TRY.md rules 1 and 2)", "",
          (f"Design that goes forward: {next(x[1] for x in r['rows'] if x[0] == choice)}."
           if choice else "No design qualifies: keep the last try and start a forward record."),
          "", "- Per-company values stay on the runner; only these summaries are committed.",
          "- No try was used; the locked quarters were not read."]
    (s12.OUT / REPORT).write_text("\n".join(L) + "\n")
    return choice or "none"


def main() -> int:
    t0 = time.time()
    if not sgr.fsig.COMPLETE.exists():
        raise SystemExit("Filings data isn't complete yet.")
    tenk = sgr.tenk_index(sgr.fsig.TENK)
    ins = sgr.insider_index(sgr.fsig.INSIDER)
    panel, meta = sgr.sg.load("grades", extra=make_extra(tenk, ins))
    panel = [q for q in panel if q["date"] < s12.LOCK_FROM]     # locked never kept
    r = run_all(panel, s12.mvp_tickers())
    choice = report(panel, r, meta)
    print(f"dry run: design going forward {choice}; done in {time.time() - t0:,.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
