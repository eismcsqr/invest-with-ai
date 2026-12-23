"""Actions lane, phase 3 of the stock score plan (Kshitij, Dec 23: "Add it to
the plan"): which investors' tech calls have held up, judged on their record.

Source: the 13F holdings table already in the licensed data download
(raw/sharadar/holdings.zip, one row per investor, stock and quarter end), so
no new download. A call is a change in an investor's tech holdings:

- a buy: a new position, or units up by at least BUY_UP;
- a sell: a position closed while the investor still filed, or units down by
  at least SELL_DOWN.

Share splits are not trades: a units jump with a matching price drop is read
as a hold (is_split).

Each call is judged on the stock's 12-month return against all tech filers
from the first quarter end after the holdings were public (13F is due 45 days
after the quarter, so a call made in Q is judged from the end of Q+1). An
investor's quarter counts when it has at least MIN_CALLS buys and MIN_CALLS
sells; its skill is the average buy minus the average sell, which takes out
the market and the tech sector.

Development years only: decision quarters before the locked quarters
(score_12m.LOCK_FROM), so the kept score try stays unread. They are split in
two: an investor is picked on the older half (t at least T_MIN, using a
quarter of the quarters as independent readings because 12-month returns
overlap), then checked on the newer half. A sign-flip check counts how many
would pass by luck alone.

Only investor-level summaries are written (investor names are public 13F
filers); no per-company value leaves the runner.

    python scripts/score_investors.py
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import random
import re
import statistics
import sys
import time
import urllib.parse
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

BUY_UP = 0.25
SELL_DOWN = 0.25
MIN_CALLS = 2
MIN_QUARTERS = 8          # quarters with calls, in each half
T_MIN = 2.0
OVERLAP = 4               # 12-month outcomes on quarterly calls overlap by 4
NULL_RUNS = 200
SPLIT_UNITS = 1.8         # units at least this many times the last quarter's
SPLIT_PRICE = 0.7         # and price at most this share of the last quarter's
LAG_DAYS = 46             # 13F is public 45 days after the quarter end
SHORTLIST = 20
KNOWN = {                 # names people may know: investorname must contain
    "Scion Asset Management (Michael Burry)": "SCION ASSET",
    "Berkshire Hathaway (Warren Buffett)": "BERKSHIRE HATHAWAY INC",
    "ARK Investment Management (Cathie Wood)": "ARK INVESTMENT",
    "Pershing Square (Bill Ackman)": "PERSHING SQUARE",
    "Tiger Global": "TIGER GLOBAL",
    "Coatue": "COATUE",
    "Duquesne Family Office (Stanley Druckenmiller)": "DUQUESNE FAMILY",
    "Baillie Gifford": "BAILLIE GIFFORD",
    "Appaloosa (David Tepper)": "APPALOOSA",
    "Third Point (Dan Loeb)": "THIRD POINT",
    "Lone Pine Capital": "LONE PINE",
    "Soros Fund Management": "SOROS FUND",
    "Renaissance Technologies": "RENAISSANCE TECH",
    "Fundsmith": "FUNDSMITH",
    "Altimeter Capital (Brad Gerstner)": "ALTIMETER",
}
REPORT = "REPORT_INVESTORS.md"
TABLE = "investors_shortlist.csv"


# ------------------------------------------------------------------ holdings --

def is_split(u0: float, p0: float | None, u1: float, p1: float | None) -> bool:
    """A units jump with a matching price drop: a split, not a buy."""
    if not (u0 > 0 and u1 > 0 and p0 and p1):
        return False
    return u1 / u0 >= SPLIT_UNITS and p1 / p0 <= SPLIT_PRICE


def is_reverse_split(u0: float, p0: float | None, u1: float, p1: float | None) -> bool:
    if not (u0 > 0 and u1 > 0 and p0 and p1):
        return False
    return u0 / u1 >= SPLIT_UNITS and p0 / p1 <= SPLIT_PRICE


def read_holdings(header: list, rows, keep: set, d2o, num):
    """positions[(investor, ticker)] = {quarter: (units, price)} for tech
    tickers in keep; filed[investor] = quarters with any holding; names."""
    ix = {h: i for i, h in enumerate(header)}
    if "calendardate" not in ix and "date" in ix:
        ix["calendardate"] = ix["date"]
    if "investorname" not in ix and "investorid" in ix:
        ix["investorname"] = ix["investorid"]     # the direct API gives an id
    need = ("ticker", "investorname", "calendardate", "units")
    if any(c not in ix for c in need):
        raise SystemExit("holdings table columns not recognised: " + ", ".join(header[:12]))
    i_t, i_n, i_d, i_u = (ix[c] for c in need)
    i_p, i_v, i_s = ix.get("price"), ix.get("value"), ix.get("securitytype")
    inv_id, names = {}, []
    positions = defaultdict(dict)
    filed = defaultdict(set)
    n = 0
    for r in rows:
        if len(r) < len(header):
            continue
        n += 1
        name = r[i_n].strip()
        if not name:
            continue
        q = d2o(r[i_d])
        if q is None:
            continue
        k = inv_id.get(name)
        if k is None:
            k = inv_id[name] = len(names)
            names.append(name)
        filed[k].add(q)
        t = r[i_t]
        if t not in keep:
            continue
        if i_s is not None and r[i_s].strip().upper() not in ("SHR", ""):
            continue
        u = num(r[i_u])
        if u is None or u <= 0:
            continue
        p = num(r[i_p]) if i_p is not None else None
        if not p and i_v is not None:
            v = num(r[i_v])
            p = v / u if v else None
        old = positions[(k, t)].get(q)
        positions[(k, t)][q] = (u + (old[0] if old else 0), p)
    return positions, filed, names, n


def quarter_before(q: int, qset: set) -> int | None:
    """The investor's filed quarter about 3 months before q, if any."""
    for back in range(80, 100):
        if q - back in qset:
            return q - back
    return None


def calls(positions: dict, filed: dict) -> dict:
    """{(investor, quarter): ([buys], [sells])} of tickers."""
    prev_of, next_of = {}, {}
    for k, fq in filed.items():
        pm, nm = {}, {}
        for q in fq:
            p = quarter_before(q, fq)
            if p is not None:
                pm[q] = p
                nm[p] = q
        prev_of[k], next_of[k] = pm, nm
    out = defaultdict(lambda: ([], []))
    for (k, t), qs in positions.items():
        pm, nm = prev_of[k], next_of[k]
        cand = set(qs) | {nm[q] for q in qs if q in nm}
        for q in cand:
            prev = pm.get(q)
            if prev is None:
                continue
            now, before = qs.get(q), qs.get(prev)
            if now and not before:
                out[(k, q)][0].append(t)
            elif before and not now:
                out[(k, q)][1].append(t)
            elif now and before:
                (u1, p1), (u0, p0) = now, before
                if is_split(u0, p0, u1, p1) or is_reverse_split(u0, p0, u1, p1):
                    continue
                if u1 >= u0 * (1 + BUY_UP):
                    out[(k, q)][0].append(t)
                elif u1 <= u0 * (1 - SELL_DOWN):
                    out[(k, q)][1].append(t)
    return out


# -------------------------------------------------------------------- skill --

def decision_index(q: int, dates: list) -> int | None:
    """First panel quarter end at least LAG_DAYS after the holdings quarter."""
    for i, d in enumerate(dates):
        if d >= q + LAG_DAYS:
            return i
    return None


def skill_series(cl: dict, outcomes: list, dates: list) -> dict:
    """{investor: [(decision index, buys mean - sells mean, n calls)]}."""
    out = defaultdict(list)
    cache = {}
    for (k, q), (buys, sells) in cl.items():
        i = cache.get(q)
        if q not in cache:
            i = cache[q] = decision_index(q, dates)
        if i is None:
            continue
        o = outcomes[i]
        b = [o[t] for t in buys if o.get(t) is not None]
        s = [o[t] for t in sells if o.get(t) is not None]
        if len(b) < MIN_CALLS or len(s) < MIN_CALLS:
            continue
        out[k].append((i, statistics.mean(b) - statistics.mean(s), len(b) + len(s)))
    return out


def tstat(xs: list) -> float | None:
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    if sd == 0:
        return None
    return statistics.mean(xs) / (sd / math.sqrt(max(1.0, len(xs) / OVERLAP)))


def halves(series: list, cut: int) -> tuple[list, list]:
    old = [x for i, x, _ in sorted(series) if i < cut]
    new = [x for i, x, _ in sorted(series) if i >= cut]
    return old, new


def passes(old: list, new: list) -> bool:
    t = tstat(old)
    return (len(old) >= MIN_QUARTERS and len(new) >= MIN_QUARTERS and t is not None
            and t >= T_MIN and statistics.mean(new) > 0)


def flip(xs: list, rng: random.Random) -> list:
    """Sign-flip in blocks of OVERLAP quarters (overlapping outcomes)."""
    out = []
    for s in range(0, len(xs), OVERLAP):
        sign = 1 if rng.random() < 0.5 else -1
        out.extend(sign * x for x in xs[s:s + OVERLAP])
    return out


def null_passers(series: dict, cut: int, runs: int = NULL_RUNS, seed: int = 7) -> float:
    rng = random.Random(seed)
    tot = 0
    split = {k: halves(v, cut) for k, v in series.items()}
    split = {k: v for k, v in split.items()
             if len(v[0]) >= MIN_QUARTERS and len(v[1]) >= MIN_QUARTERS}
    for _ in range(runs):
        tot += sum(passes(flip(o, rng), flip(n, rng)) for o, n in split.values())
    return tot / runs


def evaluate(series: dict, names: list, cut: int) -> dict:
    rows = []
    for k, ser in series.items():
        old, new = halves(ser, cut)
        if len(old) < MIN_QUARTERS or len(new) < MIN_QUARTERS:
            continue
        calls_q = statistics.mean(n for _, _, n in ser)
        rows.append({"k": k, "investor": names[k], "old_q": len(old), "old_mean": statistics.mean(old),
                     "old_t": tstat(old), "new_q": len(new), "new_mean": statistics.mean(new),
                     "new_t": tstat(new), "calls_per_q": calls_q,
                     "passed": passes(old, new)})
    picked_old = [r for r in rows if r["old_t"] is not None and r["old_t"] >= T_MIN
                  and r["old_q"] >= MIN_QUARTERS]
    rest = [r for r in rows if r not in picked_old]
    return {
        "rows": rows,
        "eligible": len(rows),
        "passed": sum(r["passed"] for r in rows),
        "null": null_passers(series, cut),
        "picked_old": len(picked_old),
        "picked_new_mean": statistics.mean([r["new_mean"] for r in picked_old]) if picked_old else None,
        "picked_new_hit": (sum(r["new_mean"] > 0 for r in picked_old) / len(picked_old)
                           if picked_old else None),
        "rest_new_mean": statistics.mean([r["new_mean"] for r in rest]) if rest else None,
        "rest_new_hit": sum(r["new_mean"] > 0 for r in rest) / len(rest) if rest else None,
    }


# ----------------------------------------------------------------- insiders --

def insider_check(panel_out: list, dates: list, ins: dict, cik_of: dict, dev: list,
                  signal) -> dict:
    """Group-level check: companies with opportunistic net insider buying
    (score_grades.insider_signal above zero) against the rest, development
    quarters only. Insiders trade only their own company, so a record per
    person rarely has enough calls; the group rule is the one with evidence."""
    diffs = []
    for i in dev:
        o = panel_out[i]
        asof = dates[i]
        pos, rest = [], []
        for t, v in o.items():
            if v is None:
                continue
            s = signal(ins.get(cik_of.get(t), []), asof)
            (pos if s is not None and s > 0 else rest).append(v)
        if len(pos) >= 5 and rest:
            diffs.append((i, statistics.mean(pos) - statistics.mean(rest)))
    return {"series": diffs}


# ---------------------------------------------------------------- SEC names --

CIK_RX = re.compile(r"<cik>\s*(\d+)\s*</cik>|CIK=(\d{10})", re.I)


def sec_name(cik: str, fetch) -> str | None:
    """A filer's name from SEC's submissions record."""
    body = fetch(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
    if not body:
        return None
    try:
        return json.loads(body).get("name") or None
    except ValueError:
        return None


def sec_ciks(name: str, fetch) -> set:
    """13F filers whose name contains name, from EDGAR's company search."""
    q = urllib.parse.quote_plus(name)
    body = fetch("https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&company="
                 f"{q}&type=13F-HR&dateb=&owner=include&count=40&output=atom")
    if not body:
        return set()
    text = body.decode("utf-8", "replace")
    return {int(a or b) for a, b in CIK_RX.findall(text)}


def display_names(names: list, wanted: set, fetch) -> list:
    """names with SEC filer names in place of numeric ids, for wanted only."""
    out = list(names)
    for k in wanted:
        n = names[k]
        if n.isdigit():
            nm = sec_name(n, fetch)
            out[k] = f"{nm} (SEC {int(n)})" if nm else f"SEC filer {int(n)}"
    return out


# ------------------------------------------------------------------- report --

def pct(x) -> str:
    return "" if x is None else f"{x * 100:+.1f}%"


def share(x) -> str:
    return "" if x is None else f"{x:.0%}"


def tfmt(x) -> str:
    return "" if x is None else f"{x:.1f}"


def code_of(name: str) -> str:
    """The holdings table's 6-character investor code: the first six letters
    and digits of the filer's name (a digit replaces the last on a clash)."""
    return re.sub(r"[^A-Z0-9]", "", name.upper())[:6]


def known_ids(names: list, ciks: dict | None = None) -> dict:
    """{label: {investor index}}: by name, or by SEC number when the table
    gives ids (ciks = {label: {cik as int}})."""
    ids = {}
    num_of = {}
    if ciks:
        for k, n in enumerate(names):
            if n.isdigit():
                num_of.setdefault(int(n), set()).add(k)
    for label, frag in KNOWN.items():
        code = code_of(frag)
        ks = {k for k, n in enumerate(names)
              if frag in n.upper() or n.upper() == code
              or (len(n) == 6 and n[:5].upper() == code[:5] and n[5].isdigit())}
        for c in (ciks or {}).get(label, ()):
            ks |= num_of.get(c, set())
        ids[label] = ks
    return ids


def known_rows(cl: dict, outcomes: list, dates: list, names: list,
               ids: dict | None = None, cut: int | None = None) -> list:
    """Every tech call of investors people may know, pooled over development
    years with no minimum per quarter: (label, None) or a summary."""
    if ids is None:
        ids = known_ids(names)
    want = set().union(*ids.values()) if ids else set()
    got = defaultdict(lambda: ([], [], [], []))
    cache = {}
    for (k, q), (buys, sells) in cl.items():
        if k not in want:
            continue
        if q not in cache:
            cache[q] = decision_index(q, dates)
        i = cache[q]
        if i is None:
            continue
        o = outcomes[i]
        bb = [o[t] for t in buys if o.get(t) is not None]
        ss_ = [o[t] for t in sells if o.get(t) is not None]
        got[k][0].extend(bb)
        got[k][1].extend(ss_)
        if cut is not None and bb and ss_:
            (got[k][2] if i < cut else got[k][3]).append(statistics.mean(bb) - statistics.mean(ss_))
    out = []
    for label, ks in ids.items():
        b = [x for k in ks for x in got[k][0]]
        s = [x for k in ks for x in got[k][1]]
        if len(b) < 10:
            out.append((label, None))
            continue
        old = [x for k in ks for x in got[k][2]]
        new = [x for k in ks for x in got[k][3]]
        out.append((label, {"buys": len(b), "buy_mean": statistics.mean(b),
                            "sells": len(s), "sell_mean": statistics.mean(s) if s else None,
                            "gap": statistics.mean(b) - statistics.mean(s) if s else None,
                            "old": statistics.mean(old) if old else None,
                            "new": statistics.mean(new) if new else None,
                            "old_q": len(old), "new_q": len(new)}))
    return out


def report(out: Path, ev: dict, known: list, ins: dict, dates: list, cut: int,
           dev: list, n_rows: int, n_inv: int, n_calls: int, summ) -> None:
    d = [dt.date.fromordinal(x) for x in dates]
    first = min(i for i in dev if i < cut) if dev else 0
    old_span = f"{d[first]} to {d[cut - 1]}"
    new_span = f"{d[cut]} to {d[dev[-1]]}"
    rows = sorted([r for r in ev["rows"] if r["passed"]], key=lambda r: -r["new_mean"])
    lines = [
        "# Actions lane: investors' tech calls (phase 3)",
        "",
        f"Run: {dt.date.today()}. Code: scripts/score_investors.py. Source: 13F holdings in the "
        f"licensed data ({n_rows:,} rows, {n_inv:,} investors). Calls: a new tech position or "
        f"units up {BUY_UP:.0%} or more is a buy; a closed position or units down "
        f"{SELL_DOWN:.0%} or more is a sell. Skill each quarter: the average 12-month return "
        "against all tech of the buys minus that of the sells, from the first quarter end after "
        "the 13F was public. Development years only; the locked quarters are not read.",
        "",
        f"Older half (pick): decisions {old_span}. Newer half (check): {new_span}. "
        f"An investor needs {MIN_QUARTERS} or more quarters with at least {MIN_CALLS} buys and "
        f"{MIN_CALLS} sells in each half. {n_calls:,} investor-quarters had enough calls.",
        "",
        "## Does a good record hold up?",
        "",
        "| | Investors | Newer-half skill (average) | Share positive in newer half |",
        "|---|---|---|---|",
        f"| Strong older record (t {T_MIN:.0f} or more) | {ev['picked_old']:,} | "
        f"{pct(ev['picked_new_mean'])} | {share(ev['picked_new_hit'])} |",
        f"| Everyone else | {ev['eligible'] - ev['picked_old']:,} | {pct(ev['rest_new_mean'])} | "
        f"{share(ev['rest_new_hit'])} |",
        "",
        f"Passed both halves: {ev['passed']:,} of {ev['eligible']:,} eligible investors. "
        f"By luck alone (sign-flip check, {NULL_RUNS} runs): {ev['null']:.1f}.",
        "",
        "## Shortlist: passed both halves, best newer half first",
        "",
        "| Investor | Older quarters | Older skill | Older t | Newer quarters | Newer skill | Newer t | Calls a quarter |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows[:SHORTLIST]:
        lines.append(f"| {r['investor']} | {r['old_q']} | {pct(r['old_mean'])} | {tfmt(r['old_t'])} | "
                     f"{r['new_q']} | {pct(r['new_mean'])} | {tfmt(r['new_t'])} | {r['calls_per_q']:.0f} |")
    if not rows:
        lines.append("| None passed | | | | | | | |")
    lines += ["", "## Names you may know", "",
              "Every tech call in development years, pooled, with no minimum per quarter "
              "(12-month return against all tech filers).", "",
              "| Investor | Buys | Sells | Buys minus sells | Older half (quarters) | Newer half (quarters) |",
              "|---|---|---|---|---|---|"]
    for label, k in known:
        if k is None:
            lines.append(f"| {label} | fewer than 10 tech buys | | | | |")
        else:
            lines.append(f"| {label} | {k['buys']:,} | {k['sells']:,} | {pct(k['gap'])} | "
                         f"{pct(k.get('old'))} ({k.get('old_q', 0)}) | "
                         f"{pct(k.get('new'))} ({k.get('new_q', 0)}) |")
    s = summ(ins["series"]) if ins["series"] else {}
    lines += ["", "## Insiders (group rule, not per person)", ""]
    if s.get("mean") is not None:
        lines.append(f"Companies with opportunistic net insider buying in the last 6 months minus the "
                     f"rest, development quarters: {pct(s['mean'])} ({pct(s['low'])} to "
                     f"{pct(s['high'])}), {s['quarters']} quarters.")
    else:
        lines.append("Not enough quarters with 5 or more companies showing opportunistic buying.")
    lines += ["", "## Notes", "",
              "- Analysts and banks: Finnhub's free plan keeps about 4 months of ratings, so no "
              "record can be scored yet; a paid history is the only route.",
              "- 13F shows long US stock positions at quarter ends only: no shorts, no options, "
              "no trades inside the quarter, and it is public 45 days late.",
              "- Skill is buys minus sells, so it takes out the market and the tech sector; an "
              "index fund scores near zero.",
              "- Only investor-level summaries are written here; no per-company value."]
    (out / REPORT).write_text("\n".join(lines) + "\n")
    with (out / TABLE).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["investor", "older_quarters", "older_skill", "older_t", "newer_quarters",
                    "newer_skill", "newer_t", "calls_per_quarter", "passed"])
        for r in sorted(ev["rows"], key=lambda r: (not r["passed"], -r["new_mean"]))[:200]:
            w.writerow([r["investor"], r["old_q"], f"{r['old_mean']:.4f}",
                        "" if r["old_t"] is None else f"{r['old_t']:.2f}", r["new_q"],
                        f"{r['new_mean']:.4f}", "" if r["new_t"] is None else f"{r['new_t']:.2f}",
                        f"{r['calls_per_q']:.1f}", "yes" if r["passed"] else "no"])


# --------------------------------------------------------------------- main --

def main() -> int:
    import company_measures as cm
    import edgar_compare as ec
    import filings_signals as fsig
    import score_12m as s12
    import score_grades as sgr
    import score_signals as sg
    t0 = time.time()
    p = cm.find_table("holdings", "sf3")
    if not p:
        print("holdings table not downloaded")
        return 1
    panel, _ = sg.load("rnd")
    dates = [q["date"].toordinal() for q in panel]
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    outcomes = []
    keep = set()
    for i, q in enumerate(panel):
        o = {}
        if i in dev:
            for t, f in q["features"].items():
                if f.get("g8") is not None:
                    o[t] = q["outcomes"][t][0]
                    keep.add(t)
        outcomes.append(o)            # locked quarters stay empty: never read
    print(f"panel: {len(dev)} development quarters, {len(keep):,} tech tickers", flush=True)
    header, rows = cm.open_rows(p)
    positions, filed, names, n_rows = read_holdings(header, rows, keep, cm.d2o, cm.num)
    print(f"holdings: {n_rows:,} rows, {len(names):,} investors, "
          f"{len(positions):,} tech positions", flush=True)
    cl = calls(positions, filed)
    del positions
    numeric = sum(n.isdigit() for n in names)
    print(f"investor ids that are numbers: {numeric:,} of {len(names):,}", flush=True)
    import new_products as npd
    ciks = {}
    if numeric:
        for label, frag in KNOWN.items():
            ciks[label] = sec_ciks(frag, npd.fetch_once)
        print("known investors found at SEC: "
              + ", ".join(f"{l.split(' (')[0]} {len(c)}" for l, c in ciks.items()), flush=True)
    kid = known_ids(names, ciks)
    print("known investors matched in holdings: "
          + ", ".join(f"{l.split(' (')[0]} {len(v)}" for l, v in kid.items()), flush=True)
    series = skill_series(cl, outcomes, dates)
    n_calls = sum(len(v) for v in series.values())
    covered = sorted({i for v in series.values() for i, _, _ in v})
    if not covered:
        print("no investor-quarters with enough calls")
        return 1
    cut = covered[len(covered) // 2]
    ev = evaluate(series, names, cut)
    known = known_rows(cl, outcomes, dates, names, kid, cut)
    wanted = {r["k"] for r in ev["rows"]
              if r["passed"] or (r["old_t"] is not None and r["old_t"] >= T_MIN)}
    wanted |= {r["k"] for r in sorted(ev["rows"], key=lambda r: (not r["passed"], -r["new_mean"]))[:200]}
    shown = display_names(names, wanted, npd.fetch_once)
    for r in ev["rows"]:
        r["investor"] = shown[r["k"]]
    print(f"eligible {ev['eligible']:,}, passed {ev['passed']:,}, by luck {ev['null']:.1f}",
          flush=True)
    cik_map, _ = ec.sharadar_ciks()
    cik_of = {t: c for c, ts in cik_map.items() for t in ts}
    ins = sgr.insider_index(fsig.INSIDER) if fsig.INSIDER.exists() else {}
    insd = insider_check(outcomes, dates, ins, cik_of, dev, sgr.insider_signal)
    out = s12.OUT
    out.mkdir(parents=True, exist_ok=True)
    report(out, ev, known, insd, dates, cut,
           [i for i in dev if i >= covered[0]],
           n_rows, len(names), n_calls, s12.summ)
    print(f"done in {time.time() - t0:,.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
