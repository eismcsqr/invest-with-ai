"""Company scores built on free SEC EDGAR data, compared with Sharadar.

Can the company pillar run on EDGAR alone? This builds every company's
fundamentals from SEC's bulk XBRL file (scripts/edgar_fundamentals.py),
swaps them in for Sharadar's fundamentals, and reruns:

  1. Today's weekly calculation (scripts/company_measures.py), to count how
     many companies get a score and how close the readings are.
  2. The measured check (scripts/company_check.py) on every quarter end from
     2011 (when every listed company filed in XBRL), once with Sharadar's
     fundamentals and once with EDGAR's, over the same quarters.

Only the fundamentals change. Everything else still comes from the Sharadar
tables on the runner and stands in for whatever source replaces them:
the company list and industry groups, daily prices (market value, yields,
next-quarter returns), 8-K results days, insider trades and institutional
holdings. docs/edgar-scores.md says which inputs depend on prices.

Writes only aggregate results to data/company/edgar/ (the repository is
public and the Sharadar personal licence doesn't allow redistributing its
data). Needs the Sharadar tables in raw/sharadar/ (scripts/fetch_company_data.py)
and downloads SEC's companyfacts.zip and company_tickers.json to raw/edgar/.

  python scripts/edgar_compare.py [--skip-check] [--first 2011-12-31]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import statistics
import sys
import time
import urllib.parse
from array import array
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_check as cc  # noqa: E402
import company_measures as cm  # noqa: E402
import edgar_fundamentals as ef  # noqa: E402

RAW_EDGAR = cm.ROOT / "raw" / "edgar"
OUT = cm.ROOT / "data" / "company" / "edgar"
LOAD_FROM = dt.date(2007, 1, 1)
FIRST_DATE = dt.date(2011, 12, 31)
FUND = ["growth", "profitability", "balance", "capital"]
NAN = float("nan")
COMPARE_FIELDS = ["revenue", "netinc", "equity", "assets", "debt", "cashneq",
                  "ebit", "opinc", "gp", "ncfo", "capex", "depamor", "ncfdiv",
                  "ncfcommon", "sbcomp", "rnd", "inventory", "deferredrev",
                  "deposits", "intangibles", "sharesbas", "marketcap"]
PERIODS = [("2012 to 2019", 2012, 2019), ("2020 on", 2020, 2100)]


# ------------------------------------------------------------------- inputs --

def sharadar_ciks() -> tuple[dict, dict]:
    """CIK (10 digits) -> tickers, from Sharadar's SEC filings link, plus
    ticker -> (category, delisted)."""
    header, rows = cm.open_rows(cm.find_table("tickers"))
    ix = {h: i for i, h in enumerate(header)}
    out, meta = defaultdict(list), {}
    for r in rows:
        if len(r) < len(header):
            continue
        if r[ix["table"]].strip().lower() not in ("fundamentals", "sf1"):
            continue
        t = r[ix["ticker"]]
        meta[t] = (r[ix["category"]].strip(),
                   r[ix["isdelisted"]].strip().upper() in ("Y", "YES", "TRUE", "1"))
        link = r[ix["secfilings"]] if "secfilings" in ix else ""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(link).query)
        cik = (q.get("CIK") or q.get("cik") or [""])[0]
        if not cik.isdigit():
            m = re.search(r"(?:cik[=/]?|/data/)0*(\d{1,10})", link, re.I)
            cik = m.group(1) if m else ""
        if cik.isdigit():
            out[cik.zfill(10)].append(t)
    return dict(out), meta


def unadjusted_prices(tickers: set, start: int) -> tuple[dict, str]:
    """ticker -> (dates, unadjusted closes) from Sharadar's daily prices."""
    p = cm.find_table("stocks", "sep")
    header, rows = cm.open_rows(p)
    ix = {h: i for i, h in enumerate(header)}
    col = "closeunadj" if "closeunadj" in ix else "close"
    i_t, i_d, i_c = ix["ticker"], ix["date"], ix[col]
    tmp = defaultdict(list)
    for r in rows:
        if len(r) < len(header) or r[i_t] not in tickers:
            continue
        day = cm.d2o(r[i_d])
        c = cm.num(r[i_c])
        if day is None or day < start or not c or c <= 0:
            continue
        tmp[r[i_t]].append((day, c))
    out = {}
    for t, v in tmp.items():
        v.sort()
        out[t] = (array("i", (a for a, _ in v)), array("d", (b for _, b in v)))
    return out, col


def build_edgar(data: cm.Data, cik_map: dict, prices: dict, start: int):
    """A copy of `data` with EDGAR fundamentals in place of Sharadar's."""
    zp = RAW_EDGAR / "companyfacts.zip"
    source = "bulk file (companyfacts.zip)"
    if not zp.exists():
        try:
            ef.download(ef.FACTS_ZIP, zp)
            print(f"companyfacts.zip: {zp.stat().st_size / 1e9:,.2f} GB")
        except RuntimeError as e:
            # SEC refuses the bulk file without a named contact (the
            # SEC_USER_AGENT secret); its per-company API takes the generic one.
            print(f"{e}; fetching each company from SEC's API instead")
            zp.unlink(missing_ok=True)
            zp = RAW_EDGAR / "facts"
            # Only companies with a price since the start (the rest can't be scored).
            want = sorted(c for c, ts in cik_map.items()
                          if any(t in data.px_d for t in ts))
            got = ef.fetch_each(want, zp)
            print(f"SEC API: {got}")
            source = f"SEC's per-company API ({got.get('ok', 0) + got.get('cached', 0):,} companies)"
    data.notes.append(source)
    ed = cm.Data()
    for k, v in vars(data).items():
        if k not in ("art", "arq", "notes"):
            setattr(ed, k, v)
    ed.art, ed.arq, ed.notes = defaultdict(list), defaultdict(list), []
    ed.variants = {}
    notes = {}
    tag_use = Counter()
    in_zip = set()
    t0 = time.time()
    n = 0
    for cik, facts in ef.iter_companies(zp, set(cik_map)):
        in_zip.add(cik)
        tickers = [t for t in cik_map[cik] if t in data.info]
        if not tickers:
            continue
        for tag in facts.get("us-gaap", {}):
            if tag in ef.NEEDED:
                tag_use[tag] += 1
        for t in tickers:
            px = prices.get(t)
            fn = ef.price_lookup(*px) if px else None
            art, arq, note = ef.company_rows(facts, fn)
            notes[t] = dict(note, rows=len(art))
            ed.art[t] = [(c, f, cm.FRow({k: x for k, x in v.items() if k in cm.FIX}))
                         for c, f, v in art if c >= start]
            ed.variants[t] = {c: v["variants"] for c, f, v in art if c >= start}
            ed.arq[t] = [r for r in arq if r[0] >= start]
        n += 1
        if n % 2000 == 0:
            print(f"  {n:,} companies parsed in {time.time() - t0:,.0f}s", flush=True)
    print(f"EDGAR: {n:,} companies, {sum(map(len, ed.art.values())):,} rows "
          f"in {time.time() - t0:,.0f}s")
    return ed, notes, in_zip, tag_use


def edgar_ticker_map() -> dict:
    """ticker -> CIK from SEC's own list (current tickers only)."""
    p = RAW_EDGAR / "company_tickers.json"
    try:
        if not p.exists():
            ef.download(ef.TICKERS_JSON, p)
        raw = json.loads(p.read_text())
    except Exception as e:      # noqa: BLE001 - the comparison goes on without it
        print(f"SEC ticker list not read: {e}")
        return {}
    return {v["ticker"].upper().replace("-", "."): str(v["cik_str"]).zfill(10)
            for v in raw.values()}


def choose_variants(sh: cm.Data, ed: cm.Data, asof: int) -> dict:
    """Which version of debt and of EBIT matches Sharadar best on the latest
    filing both have; that version then goes into every EDGAR row."""
    kinds = {"debt": [k for k in ef_variant_names() if k.startswith("debt:")],
             "ebit": [k for k in ef_variant_names() if k.startswith("ebit:")]}
    fields = {"debt": ["debt", "debtc"], "ebit": ["ebit"]}
    score = {k: {f: [0, 0, 0] for f in ("debt", "debtc", "ebit")}
             for ks in kinds.values() for k in ks}

    def close(x, y, tol):
        d = max(abs(x), abs(y))
        return d == 0 or abs(x - y) / d <= tol
    for t, var in ed.variants.items():
        ra = [r for r in sh.art.get(t, []) if r[1] <= asof]
        if not ra or ra[-1][0] not in var:
            continue
        cal, row = ra[-1][0], ra[-1][2]
        vs = var[cal]
        for kind, ks in kinds.items():
            for k in ks:
                got = vs.get(k)
                vals = got if isinstance(got, tuple) else (got,)
                for f, y in zip(fields[kind], vals):
                    x = row.get(f)
                    if x is None or y is None:
                        continue
                    sc = score[k][f]
                    sc[0] += 1
                    sc[1] += close(x, y, 0.01)
                    sc[2] += close(x, y, 0.10)
    best = {}
    for kind, ks in kinds.items():
        f0 = fields[kind][0]
        best[kind] = max(ks, key=lambda k: (score[k][f0][1] / max(score[k][f0][0], 1),
                                            score[k][f0][2] / max(score[k][f0][0], 1)))
    ix = cm.FIX
    for t, rows in ed.art.items():
        var = ed.variants.get(t, {})
        for cal, _, fr in rows:
            vs = var.get(cal)
            if not vs:
                continue
            debt, debtc = vs[best["debt"]]
            ebit = vs[best["ebit"]]
            a = fr.a
            a[ix["debt"]] = NAN if debt is None else debt
            a[ix["debtc"]] = NAN if debtc is None else debtc
            eq = fr.get("equity")
            a[ix["invcap"]] = NAN if debt is None or eq is None else debt + eq
            a[ix["ebit"]] = NAN if ebit is None else ebit
            a[ix["ebitda"]] = NAN if ebit is None else ebit + (fr.get("depamor") or 0)
    print("chosen:", best)
    return {"best": best, "score": score}


def ef_variant_names():
    return ["debt:core", "debt:banks", "debt:finance leases", "debt:all leases",
            "ebit:pretax", "ebit:net income"]


# ------------------------------------------------------------------ helpers --

def fund_score(c: dict) -> float | None:
    """Company score from the four fundamentals factors only."""
    w, facs = c["weights"], c["factors"]
    got = [f for f in FUND if facs[f]["reading"] is not None]
    if not got:
        return None
    sw = sum(w[f] for f in got)
    return 3 * sum(w[f] * facs[f]["reading"] for f in got) / sw if sw else None


def spearman(xs, ys):
    if len(xs) < 10:
        return None

    def ranks(v):
        order = sorted(range(len(v)), key=v.__getitem__)
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    return pearson(ranks(xs), ranks(ys))


def pearson(xs, ys):
    if len(xs) < 10:
        return None
    try:
        return statistics.correlation(xs, ys)
    except statistics.StatisticsError:
        return None


def pct(a, b):
    return "" if not b else f"{100 * a / b:.0f}%"


def f2(x, nd=2):
    return "" if x is None else f"{x:.{nd}f}"


def pc(x, nd=2):
    return "–" if x is None else f"{100 * x:+.{nd}f}"


def rng(s):
    return "–" if s.get("low") is None else f"{pc(s['low'])} to {pc(s['high'])}"


# -------------------------------------------------------------- today's run --

def compare_today(sh: cm.Data, ed: cm.Data, asof: int, check: set, notes: dict,
                  cik_map: dict, in_zip: set, sec_map: dict, meta: dict):
    a, b = cm.run(sh, asof, check), cm.run(ed, asof, check)
    uni = a["universe"]
    t2cik = {t: c for c, ts in cik_map.items() for t in ts}
    res = {"asof": asof, "universe": len(uni)}

    def fresh(r, t):
        c = r["universe"][t]["ctx"]
        return bool(c.cur and c.fresh)

    fa = {t for t in uni if fresh(a, t)}
    fb = {t for t in uni if fresh(b, t)}
    res.update(sh_fresh=len(fa), ed_fresh=len(fb), both_fresh=len(fa & fb),
               ed_only=len(fb - fa), sh_only=len(fa - fb))

    # Why Sharadar has a company EDGAR doesn't.
    why = Counter()
    for t in fa - fb:
        cik = t2cik.get(t)
        n = notes.get(t)
        if not cik:
            why["no SEC number (CIK) in Sharadar's company list"] += 1
        elif cik not in in_zip:
            why["no XBRL facts at SEC for that CIK"] += 1
        elif n and n["ifrs_only"]:
            why["files in IFRS, not US GAAP"] += 1
        elif n and n["non_usd"]:
            why["reports in another currency"] += 1
        elif n and n["rows"] == 0:
            why["facts found but no 10-K or 10-Q period could be read"] += 1
        else:
            why["latest EDGAR filing older than 200 days"] += 1
    res["why"] = why
    cats = Counter()
    for t in fa - fb:
        cats[meta.get(t, ("", False))[0] or "(unknown)"] += 1
    res["gap_categories"] = cats

    # SEC's own ticker list (current tickers): would an EDGAR-only build
    # find these companies without Sharadar's links?
    in_sec = sum(1 for t in uni if t.upper() in sec_map)
    same = sum(1 for t in uni if t.upper() in sec_map and t2cik.get(t) == sec_map[t.upper()])
    res.update(sec_listed=in_sec, sec_same_cik=same)

    # Factor and score coverage.
    cov = {}
    for f in cm.FACTORS:
        cov[f] = (sum(1 for c in a["companies"].values() if c["factors"][f]["reading"] is not None),
                  sum(1 for c in b["companies"].values() if c["factors"][f]["reading"] is not None))
    cov["score"] = (sum(1 for c in a["companies"].values() if c["score"] is not None),
                    sum(1 for c in b["companies"].values() if c["score"] is not None))
    cov["fund_score"] = (sum(1 for c in a["companies"].values() if fund_score(c) is not None),
                         sum(1 for c in b["companies"].values() if fund_score(c) is not None))
    res["coverage"] = cov
    res["peers"] = (sum(1 for u in uni.values() if u["peer"]),
                    sum(1 for u in b["universe"].values() if u["peer"]))
    res["floor"] = (a["floor"], b["floor"])
    res["conf"] = (Counter(c["confidence"] for c in a["companies"].values() if c["score"] is not None),
                   Counter(c["confidence"] for c in b["companies"].values() if c["score"] is not None))

    # Agreement: factors and scores.
    agree = {}
    for f in cm.FACTORS:
        xs, ys, same_b, near = [], [], 0, 0
        for t in uni:
            fa_, fb_ = a["companies"][t]["factors"][f], b["companies"][t]["factors"][f]
            if fa_["reading"] is None or fb_["reading"] is None:
                continue
            xs.append(fa_["pct"])
            ys.append(fb_["pct"])
            same_b += fa_["reading"] == fb_["reading"]
            near += abs(fa_["reading"] - fb_["reading"]) <= 0.5
        agree[f] = (len(xs), same_b, near, pearson(xs, ys))
    for key, fn in (("score", lambda c: c["score"]), ("fund_score", fund_score)):
        xs, ys = [], []
        for t in uni:
            x, y = fn(a["companies"][t]), fn(b["companies"][t])
            if x is not None and y is not None:
                xs.append(x)
                ys.append(y)
        sign = sum(1 for x, y in zip(xs, ys) if (x > 0) == (y > 0) or (x == 0 and y == 0))
        near = sum(1 for x, y in zip(xs, ys) if abs(x - y) <= 0.5)
        mad = statistics.mean(abs(x - y) for x, y in zip(xs, ys)) if xs else None
        # Top-fifth overlap.
        top = None
        if len(xs) >= 50:
            k = len(xs) // 5
            ia = set(sorted(range(len(xs)), key=lambda i: -xs[i])[:k])
            ib = set(sorted(range(len(ys)), key=lambda i: -ys[i])[:k])
            top = len(ia & ib) / k
        agree[key] = (len(xs), sign, near, pearson(xs, ys), mad, top)
    res["agree"] = agree

    # Measures: coverage and rank agreement.
    mrows = []
    for m in cm.MEASURES:
        if m.fn is None:
            continue
        app = [t for t in uni if cm.applies(m, uni[t])]
        va, vb = a["vals"].get(m.key, {}), b["vals"].get(m.key, {})
        both = [t for t in app if t in va and t in vb]
        rho = spearman([va[t][0] for t in both], [vb[t][0] for t in both])
        pa = [a["pct"][t][m.key]["pct"] for t in both
              if a["pct"][t].get(m.key, {}).get("pct") is not None
              and b["pct"][t].get(m.key, {}).get("pct") is not None]
        pb = [b["pct"][t][m.key]["pct"] for t in both
              if a["pct"][t].get(m.key, {}).get("pct") is not None
              and b["pct"][t].get(m.key, {}).get("pct") is not None]
        gap = statistics.mean(abs(x - y) for x, y in zip(pa, pb)) if pa else None
        mrows.append([m.key, m.label, cm.FACTOR_NAMES[m.factor], "yes" if m.scored else "no",
                      len(app), sum(1 for t in app if t in va), sum(1 for t in app if t in vb),
                      len(both), f2(rho), f2(gap, 1)])
    res["measures"] = mrows

    # Field-level match on the same period.
    fm = {f: [0, 0, 0, 0] for f in COMPARE_FIELDS}   # both, within 1%, within 10%, one only
    for t in fa & fb:
        ra, rb = sh.art.get(t, []), ed.art.get(t, [])
        ra = [r for r in ra if r[1] <= asof]
        rb = {r[0]: r for r in rb if r[1] <= asof}
        if not ra:
            continue
        row_a = ra[-1]
        row_b = rb.get(row_a[0])
        if not row_b:
            continue
        for f in COMPARE_FIELDS:
            x, y = row_a[2].get(f), row_b[2].get(f)
            if x is None and y is None:
                continue
            if x is None or y is None:
                fm[f][3] += 1
                continue
            fm[f][0] += 1
            denom = max(abs(x), abs(y))
            dif = 0 if denom == 0 else abs(x - y) / denom
            fm[f][1] += dif <= 0.01
            fm[f][2] += dif <= 0.10
    res["fields"] = fm

    # Coverage by broad group.
    grp = defaultdict(lambda: [0, 0, 0])
    for t, u in uni.items():
        g = grp[u["broad"]]
        g[0] += 1
        g[1] += fund_score(a["companies"][t]) is not None
        g[2] += fund_score(b["companies"][t]) is not None
    res["groups"] = grp
    return res


# -------------------------------------------------------- the measured check --

def run_check(sh: cm.Data, ed: cm.Data, first: dt.date, last_px: int, gone: set):
    dates = [d for d in cc.quarter_ends(first, dt.date.today())
             if d.toordinal() + cc.HORIZON <= last_px]
    items = cm.FACTORS + ["score", "fund_score"] + ["m:" + m.key for m in cm.MEASURES]
    series = {"sh": defaultdict(list), "ed": defaultdict(list)}
    hist = []
    for d in dates:
        asof = d.toordinal()
        t1 = time.time()
        counts = {}
        for name, data in (("sh", sh), ("ed", ed)):
            res = cm.run(data, asof)
            # The same rows company_check builds, plus the fundamentals-only score.
            rows = _rows(data, res, asof)
            fresh = {t for t, u in res["universe"].items()
                     if u["ctx"].cur and u["ctx"].fresh}
            counts[name] = (len(res["universe"]), len(fresh),
                            sum(1 for t in fresh if t in gone),
                            sum(1 for t in res["universe"] if t in gone), len(rows))
            for it in items:
                tl = cc.tails(rows, it)
                s = cc.spread(tl, None, cc.MIN_TAIL_MEASURE if it.startswith("m:") else cc.MIN_TAIL)
                if s is not None:
                    series[name][it].append((d, s))
        hist.append((d, counts))
        print(f"{d}: Sharadar {counts['sh'][4]:,} tested, EDGAR {counts['ed'][4]:,} "
              f"in {time.time() - t1:,.0f}s", flush=True)
    stats = {n: {it: summ(series[n][it]) for it in items} for n in series}
    corr = {}
    for it in items:
        da, db = dict(series["sh"][it]), dict(series["ed"][it])
        common = sorted(set(da) & set(db))
        corr[it] = pearson([da[x] for x in common], [db[x] for x in common])
    return dates, stats, corr, hist


def _rows(data, res, asof):
    rets = {}
    for t, c in res["companies"].items():
        if not c["info"]["peer"]:
            continue
        r = cc.forward_return(data, t, asof)
        if r is not None:
            rets[t] = r
    by_group = defaultdict(list)
    for t, r in rets.items():
        by_group[res["companies"][t]["info"]["group"]].append(r)
    med = {g: statistics.median(v) for g, v in by_group.items() if len(v) >= 5}
    keep = [t for t in rets if res["companies"][t]["info"]["group"] in med]
    rel = dict(zip(keep, cc.winsorize([rets[t] - med[res["companies"][t]["info"]["group"]]
                                       for t in keep]))) if keep else {}
    rows = []
    for t, x in rel.items():
        c = res["companies"][t]
        items = {}
        for f in cm.FACTORS:
            fa = c["factors"][f]
            if fa["reading"] is not None:
                items[f] = fa["pct"]
        if c["score"] is not None:
            items["score"] = c["score"]
        fs = fund_score(c)
        if fs is not None:
            items["fund_score"] = fs
        for k, p in res["pct"][t].items():
            if p.get("pct") is not None:
                items["m:" + k] = p["pct"]
        rows.append((c["info"]["group"], c["info"]["broad"], x, items, {}))
    return rows


def summ(series):
    s = cc.summarize(series)
    for name, a, b in PERIODS:
        sub = [x for d, x in series if a <= d.year <= b]
        s[name] = statistics.mean(sub) if len(sub) >= 4 else None
    return s


# ------------------------------------------------------------------- report --

def write_csv(name, header, rows):
    cm.write_csv(OUT / name, header, rows)


def report(today_res, check, run_date, tag_use, prices_col):
    L = ["# Company scores on EDGAR alone", "",
         f"Run: {run_date}. Fundamentals from SEC's XBRL company facts, "
         "swapped in for Sharadar's; the company list, industry groups, prices, 8-K "
         "results days, insider trades and institutional holdings still come from the "
         "Sharadar tables on the runner (they stand in for whatever replaces them). "
         "Write-up: docs/edgar-scores.md. Code: scripts/edgar_compare.py, "
         "scripts/edgar_fundamentals.py.", ""]
    r = today_res
    if r:
        d = dt.date.fromordinal(r["asof"])
        u = r["universe"]
        L += [f"EDGAR facts read from {r.get('source', '')}.", "", f"## Today ({d})", "",
              "| | Sharadar | EDGAR |", "|---|---|---|",
              f"| Listed common stocks | {u:,} | {u:,} |",
              f"| With a filing in the last 200 days | {r['sh_fresh']:,} | {r['ed_fresh']:,} |",
              f"| Peer-set companies (above the size floor) | {r['peers'][0]:,} | {r['peers'][1]:,} |"]
        for k, name in (("fund_score", "Score from the four fundamentals factors"),
                        ("score", "Company score (all six factors)")):
            x, y = r["coverage"][k]
            L.append(f"| {name} | {x:,} | {y:,} |")
        for f in cm.FACTORS:
            x, y = r["coverage"][f]
            L.append(f"| {cm.FACTOR_NAMES[f]} reading | {x:,} | {y:,} |")
        ca, cb = r["conf"]
        L.append(f"| Confidence High / Medium / Low | {ca['High']:,} / {ca['Medium']:,} / "
                 f"{ca['Low']:,} | {cb['High']:,} / {cb['Medium']:,} / {cb['Low']:,} |")
        L += ["", f"Both have a fresh filing for {r['both_fresh']:,} companies; Sharadar only "
              f"{r['sh_only']:,}; EDGAR only {r['ed_only']:,}.", "",
              "**Why Sharadar has a company EDGAR doesn't:**", ""]
        for k, n in r["why"].most_common():
            L.append(f"- {k}: {n:,}")
        L += ["", "By Sharadar category: " + ", ".join(
            f"{k} {n:,}" for k, n in r["gap_categories"].most_common(6)) + ".", "",
              f"**Finding companies without Sharadar:** {r['sec_listed']:,} of {u:,} listed "
              f"tickers are in SEC's own ticker list (company_tickers.json), "
              f"{r['sec_same_cik']:,} with the same SEC number Sharadar links. SEC's list "
              "has current tickers only, so history needs another link (see the write-up).",
              "", "### How close the readings are (companies scored by both)", "",
              "| | Companies | Same band | Within one band step | Correlation |",
              "|---|---|---|---|---|"]
        for f in cm.FACTORS:
            n, same, near, rho = r["agree"][f]
            L.append(f"| {cm.FACTOR_NAMES[f]} | {n:,} | {pct(same, n)} | {pct(near, n)} | {f2(rho)} |")
        L += ["", "| Score | Companies | Same sign | Within 0.5 | Correlation | Mean gap | Top-fifth overlap |",
              "|---|---|---|---|---|---|---|"]
        for k, name in (("fund_score", "Fundamentals only"), ("score", "All six factors")):
            n, sign, near, rho, mad, top = r["agree"][k]
            L.append(f"| {name} | {n:,} | {pct(sign, n)} | {pct(near, n)} | {f2(rho)} | "
                     f"{f2(mad)} | {'' if top is None else f'{100 * top:.0f}%'} |")
        L += ["", "### Measures", "",
              "| Measure | Factor | Applies to | Sharadar has | EDGAR has | Rank correlation | Mean percentile gap |",
              "|---|---|---|---|---|---|---|"]
        for row in r["measures"]:
            L.append(f"| {row[1]}{'' if row[3] == 'yes' else ' (not scored)'} | {row[2]} | {row[4]:,} | "
                     f"{pct(row[5], row[4])} | {pct(row[6], row[4])} | {row[8]} | {row[9]} |")
        var = r.get("variants")
        if var:
            L += ["", "### Which lines count as debt and EBIT", "",
                  "Each version was tried on the latest filing both have; the one "
                  f"closest to Sharadar is used everywhere below: **{var['best']['debt']}**, "
                  f"**{var['best']['ebit']}**.", "",
                  "| Version | Debt within 1% | Debt within 10% | Due within a year, within 1% | EBIT within 1% |",
                  "|---|---|---|---|---|"]
            for k, sc in var["score"].items():
                d, c, e = sc["debt"], sc["debtc"], sc["ebit"]
                L.append(f"| {k} | {pct(d[1], d[0])} | {pct(d[2], d[0])} | "
                         f"{pct(c[1], c[0])} | {pct(e[1], e[0])} |")
        L += ["", "### Numbers on the same filing", "",
              "Latest period both have, companies with a fresh filing in both. "
              "Gaps here are mostly definitions (which lines count as debt, how "
              "revenue is taken for banks) rather than wrong numbers.", "",
              "| Field | Both have | Within 1% | Within 10% | Only one has |",
              "|---|---|---|---|---|"]
        for f, (n, w1, w10, one) in r["fields"].items():
            L.append(f"| {f} | {n:,} | {pct(w1, n)} | {pct(w10, n)} | {one:,} |")
        L += ["", "### By broad group (fundamentals score)", "",
              "| Broad group | Listed | Sharadar | EDGAR |", "|---|---|---|---|"]
        for b in cc.BROADS:
            g = r["groups"].get(b)
            if g:
                L.append(f"| {cc.BROAD_NAMES[b]} | {g[0]:,} | {pct(g[1], g[0])} | {pct(g[2], g[0])} |")
    if check:
        dates, stats, corr, hist = check
        L += ["", f"## Measured check, {dates[0]} to {dates[-1]} ({len(dates)} quarter ends)", "",
              "Top fifth minus bottom fifth inside each detailed group, next-quarter return "
              "relative to the group's median, percent per quarter, as in "
              "docs/company-check.md. Same quarters, same prices and returns; only the "
              "fundamentals differ. Range: 95% bootstrap. The last column is how closely "
              "the two quarterly spread series move together.", "",
              "| Item | Sharadar | Range | EDGAR | Range | Sharadar 2012-19 / 2020 on | EDGAR 2012-19 / 2020 on | Same-quarter correlation |",
              "|---|---|---|---|---|---|---|---|"]
        names = dict(cm.FACTOR_NAMES, score="Company score (six factors)",
                     fund_score="Score from fundamentals only")
        for it in cm.FACTORS + ["fund_score", "score"]:
            a, b = stats["sh"][it], stats["ed"][it]
            L.append(f"| {names[it]} | {pc(a.get('mean'))} | {rng(a)} | "
                     f"{pc(b.get('mean'))} | {rng(b)} | "
                     f"{pc(a.get(PERIODS[0][0]))} / {pc(a.get(PERIODS[1][0]))} | "
                     f"{pc(b.get(PERIODS[0][0]))} / {pc(b.get(PERIODS[1][0]))} | {f2(corr[it])} |")
        L += ["", "### Every measure", "",
              "| Measure | Scored | Sharadar | Range | EDGAR | Range | Correlation |",
              "|---|---|---|---|---|---|---|"]
        for m in cm.MEASURES:
            it = "m:" + m.key
            a, b = stats["sh"][it], stats["ed"][it]
            L.append(f"| {m.label} | {'yes' if m.scored else 'no'} | {pc(a.get('mean'))} | "
                     f"{rng(a)} | {pc(b.get('mean'))} | {rng(b)} | {f2(corr[it])} |")
        L += ["", "### Companies with fundamentals, by quarter", "",
              "Listed companies with a filing in the last 200 days. 'Later left' counts "
              "companies that no longer trade today: the survivorship check.", "",
              "| Quarter end | Listed | Sharadar | EDGAR | Later left: listed | Sharadar | EDGAR |",
              "|---|---|---|---|---|---|---|"]
        for d, c in hist[::4] + ([hist[-1]] if (len(hist) - 1) % 4 else []):
            s, e = c["sh"], c["ed"]
            L.append(f"| {d} | {s[0]:,} | {pct(s[1], s[0])} | {pct(e[1], s[0])} | {s[3]:,} | "
                     f"{pct(s[2], s[3])} | {pct(e[2], s[3])} |")
    L += ["", "## Notes", "",
          f"- Market value for EDGAR rows: shares on the filing's cover page times the "
          f"Sharadar `{prices_col}` price on the filing date. Any price source can replace it.",
          "- Per-company results are not saved: the repository is public and the Sharadar "
          "licence doesn't allow redistributing its data.",
          f"- The tags each field uses and how many of today's companies report them: "
          f"tag_usage.csv ({len(tag_use)} tags)."]
    (OUT / "EDGAR_REPORT.md").write_text("\n".join(L) + "\n")


# --------------------------------------------------------------------- main --

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-check", action="store_true")
    ap.add_argument("--first", default=FIRST_DATE.isoformat())
    args = ap.parse_args()
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    start = LOAD_FROM.toordinal()
    sh = cm.load(today.toordinal(), start=start)
    print(f"Sharadar loaded in {time.time() - t0:,.0f}s")
    cik_map, meta = sharadar_ciks()
    mapped = {t for ts in cik_map.values() for t in ts if t in sh.info}
    print(f"CIK links: {len(cik_map):,} SEC numbers, {len(mapped):,} of "
          f"{len(sh.info):,} common stocks")
    prices, col = unadjusted_prices(mapped, start)
    ed, notes, in_zip, tag_use = build_edgar(sh, cik_map, prices, start)
    sec_map = edgar_ticker_map()

    last_px = max((ds[-1] for ds in sh.px_d.values() if len(ds)), default=0)
    asof = last_px
    check, _ = cm.load_check()
    var = choose_variants(sh, ed, asof)
    r = compare_today(sh, ed, asof, check, notes, cik_map, in_zip, sec_map, meta)
    r["variants"] = var
    r["source"] = sh.notes[-1] if sh.notes else ""
    print(f"today: Sharadar {r['coverage']['fund_score'][0]:,}, EDGAR "
          f"{r['coverage']['fund_score'][1]:,} fundamentals scores")
    gone = {t for t, ds in sh.px_d.items() if len(ds) and ds[-1] < last_px - 30}

    rows = []
    for field, opts in ef.TAGS.items():
        for o in opts:
            for tag in (o if isinstance(o, list) else [o]):
                rows.append([field, tag, tag_use.get(tag, 0)])
    write_csv("tag_usage.csv", ["field", "tag", "companies_reporting"], rows)
    write_csv("measures_today.csv",
              ["key", "measure", "factor", "scored", "applies_to", "sharadar_has",
               "edgar_has", "both_have", "rank_correlation", "mean_percentile_gap"],
              r["measures"])
    write_csv("fields_today.csv", ["field", "both_have", "within_1pct", "within_10pct",
                                   "only_one_has"],
              [[f] + v for f, v in r["fields"].items()])

    chk = None
    if not args.skip_check:
        chk = run_check(sh, ed, dt.date.fromisoformat(args.first), last_px, gone)
        dates, stats, corr, hist = chk
        rows = []
        for it in cm.FACTORS + ["fund_score", "score"] + ["m:" + m.key for m in cm.MEASURES]:
            a, b = stats["sh"][it], stats["ed"][it]
            rows.append([it, a.get("quarters"), cc.fmt(a.get("mean")), cc.fmt(a.get("low")),
                         cc.fmt(a.get("high")), b.get("quarters"), cc.fmt(b.get("mean")),
                         cc.fmt(b.get("low")), cc.fmt(b.get("high")), cc.fmt(corr[it])])
        write_csv("check_compare.csv",
                  ["item", "sharadar_quarters", "sharadar_spread", "sharadar_low",
                   "sharadar_high", "edgar_quarters", "edgar_spread", "edgar_low",
                   "edgar_high", "quarterly_correlation"], rows)
        write_csv("history_coverage.csv",
                  ["quarter_end", "listed", "sharadar_fresh", "edgar_fresh",
                   "later_left_listed", "later_left_sharadar", "later_left_edgar"],
                  [[d.isoformat(), c["sh"][0], c["sh"][1], c["ed"][1], c["sh"][3],
                    c["sh"][2], c["ed"][2]] for d, c in hist])
    report(r, chk, today.isoformat(), tag_use, col)
    print(f"done in {time.time() - t0:,.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
