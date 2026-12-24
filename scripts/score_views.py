"""Views lane, phase 4 of the stock score plan: whose forward claims came true,
and does it say anything about the stock? No try is used.

Reads raw/views/ (scripts/views_signals.py): revenue guidance for the
quarter in progress from each earnings release, the chief executive quoted
in it, tone word counts, and quarterly revenue as first reported to SEC.

1. Claims: each guidance range is matched to the first quarter ending after
   the release (within TARGET_DAYS) and scored on the revenue later
   reported: beat (above the range), met (inside it) or missed (below).
   A claim more than PLAUSIBLE times away from the last reported quarter is
   dropped as a misread.
2. Voices: each chief executive quoted in the releases gets a record: claims,
   share met or beaten, older (before SPLIT_YEAR) and newer, and how
   promotional their releases read (promotional words per 1,000).
3. Does it matter for the stock? On development quarters only (the locked
   quarters are not read), four signals known on each date are ranked
   against the 12-month return against all tech: credibility (share of the
   last claims met or beaten), the last surprise, the shift in tone from the
   release before, and promotional talk.

Writes REPORT_VIEWS.md and views_voices.csv: chief executives' records from
public SEC filings and summaries only; no per-company Sharadar value.

    python scripts/score_views.py
"""
from __future__ import annotations

import csv
import datetime as dt
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import views_signals as vsig          # noqa: E402

TARGET_DAYS = 120
PLAUSIBLE = 2.0
MISREAD = 0.4             # reported revenue this far from the guided middle:
                          # most likely a segment's guidance read as the total
SPLIT_YEAR = "2019"
MIN_CLAIMS = 8
MIN_HALF = 3
CRED_LAST = 8
CRED_MIN = 4
SURPRISE_DAYS = 200
SHORTLIST = 20
REPORT = "REPORT_VIEWS.md"
TABLE = "views_voices.csv"
MVP_TABLE = "views_mvp.csv"      # one row per MVP company, for the stock page design
MVP_MIN = 4                      # fewer scored forecasts than this: too few to show
RECENT_DAYS = 400                # a name shows only if quoted this close to the latest release
KNOWN = ["Jensen Huang", "Lisa Su", "Satya Nadella", "Hock Tan", "Marc Benioff", "Andy Jassy",
         "Jeff Bezos", "Mark Zuckerberg", "Sundar Pichai", "Tim Cook", "Arvind Krishna",
         "Pat Gelsinger", "Michael Dell", "Safra Catz", "Frank Slootman", "Jayshree Ullal",
         "Shantanu Narayen", "Chuck Robbins", "Cristiano Amon", "Sanjay Mehrotra"]


# --------------------------------------------------------------------- read --

def rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def add_days(d: str, n: int) -> str:
    return (dt.date.fromisoformat(d) + dt.timedelta(days=n)).isoformat()


# ------------------------------------------------------------------- claims --

def score_claims(claims: list, actuals: list) -> list[dict]:
    acts = defaultdict(list)
    for a in actuals:
        acts[a["cik"]].append((a["end"], float(a["value"]), a["filed"]))
    for v in acts.values():
        v.sort()
    out = []
    for c in claims:
        lo, hi, filed = float(c["low"]), float(c["high"]), c["filed"]
        mid = (lo + hi) / 2
        a = acts.get(c["cik"], [])
        known = [x for x in a if x[0] < filed and x[2] <= filed]
        if not known or not (known[-1][1] > 0 and
                             1 / PLAUSIBLE <= mid / known[-1][1] <= PLAUSIBLE):
            continue
        limit = add_days(filed, TARGET_DAYS)
        target = next((x for x in a if filed < x[0] <= limit), None)
        if target is None:
            continue
        end, actual, a_filed = target
        if abs(actual / mid - 1) > MISREAD:
            continue
        status = "beat" if actual > hi else "met" if actual >= lo else "missed"
        out.append({"cik": c["cik"], "accession": c["accession"], "filed": filed, "end": end,
                    "known": a_filed, "status": status, "err": actual / mid - 1})
    return out


# ------------------------------------------------------------------- voices --

def per_thousand(r: dict, k: str) -> float:
    w = float(r["words"])
    return 1000 * float(r[k]) / w if w > 0 else 0.0


def voices(scored: list, tones: list, names: dict) -> dict:
    ceo_of = {t["accession"]: t["ceo"] for t in tones if t.get("ceo")}
    promo = defaultdict(list)
    comp = defaultdict(set)
    for t in tones:
        if t.get("ceo") and float(t["words"]) >= 200:
            promo[t["ceo"]].append(per_thousand(t, "promo"))
            comp[t["ceo"]].add(names.get(t["cik"], t["cik"]))
    rec = defaultdict(list)
    for c in scored:
        ceo = ceo_of.get(c["accession"])
        if ceo:
            rec[ceo].append(c)
    out = {}
    for ceo, cs in rec.items():
        old = [c for c in cs if c["filed"] < SPLIT_YEAR]
        new = [c for c in cs if c["filed"] >= SPLIT_YEAR]
        ok = lambda xs: (sum(c["status"] != "missed" for c in xs) / len(xs)) if xs else None
        out[ceo] = {"claims": len(cs), "hit": ok(cs), "old_n": len(old), "old_hit": ok(old),
                    "new_n": len(new), "new_hit": ok(new),
                    "beat": sum(c["status"] == "beat" for c in cs) / len(cs),
                    "err": statistics.median(c["err"] for c in cs),
                    "promo": statistics.mean(promo[ceo]) if promo[ceo] else None,
                    "companies": sorted(comp[ceo]) or sorted({names.get(c["cik"], c["cik"]) for c in cs})}
    return out


def shortlist(v: dict) -> list:
    ok = [(k, r) for k, r in v.items() if r["claims"] >= MIN_CLAIMS
          and r["old_n"] >= MIN_HALF and r["new_n"] >= MIN_HALF]
    return sorted(ok, key=lambda kr: (-min(kr[1]["old_hit"], kr[1]["new_hit"]), -kr[1]["hit"],
                                      -kr[1]["claims"]))


# -------------------------------------------------------------- MVP records --

def mvp_records(scored: list, tones: list, mvp: list) -> list[dict]:
    """One row per MVP company: its latest quoted chief executive and the
    company's and that person's guidance records, from SEC filings only."""
    key = lambda c: str(int(c)) if str(c).strip().isdigit() else str(c)
    by_co = defaultdict(list)
    for c in scored:
        by_co[key(c["cik"])].append(c)
    rel = defaultdict(list)
    latest = {}
    for t in tones:
        k = key(t["cik"])
        latest[k] = max(latest.get(k, ""), t["filed"])
        if t.get("ceo"):
            rel[k].append(t)
    ceo_of = {t["accession"]: t["ceo"] for t in tones if t.get("ceo")}
    ok = lambda xs: sum(c["status"] != "missed" for c in xs) / len(xs) if xs else None
    out = []
    for m in mvp:
        k = key(m.get("cik", ""))
        cs = sorted(by_co.get(k, []), key=lambda c: c["filed"])
        rs = sorted(rel.get(k, []), key=lambda t: t["filed"])
        ceo = rs[-1]["ceo"] if rs and rs[-1]["filed"] >= add_days(latest[k], -RECENT_DAYS) else ""
        mine = [c for c in cs if ceo_of.get(c["accession"]) == ceo] if ceo else []
        new = [c for c in cs if c["filed"] >= SPLIT_YEAR]
        status = ("no revenue guidance in releases" if not cs else
                  "too few forecasts to show" if len(cs) < MVP_MIN else "record")
        out.append({"ticker": m["ticker"], "company": m.get("name", ""), "group": m.get("group", ""),
                    "chief_executive": ceo, "chief_executive_first_quoted":
                    next((t["filed"] for t in rs if t["ceo"] == ceo), "") if ceo else "",
                    "forecasts": len(cs), "met_or_beaten": ok(cs),
                    "forecasts_from_2019": len(new), "met_or_beaten_from_2019": ok(new),
                    "ceo_forecasts": len(mine), "ceo_met_or_beaten": ok(mine),
                    "last_forecast_filed": cs[-1]["filed"] if cs else "",
                    "last_quarter_checked": cs[-1]["end"] if cs else "", "status": status})
    return out


def write_mvp(out: Path, recs: list) -> None:
    cols = ["ticker", "company", "group", "chief_executive", "chief_executive_first_quoted",
            "forecasts", "met_or_beaten", "forecasts_from_2019", "met_or_beaten_from_2019",
            "ceo_forecasts", "ceo_met_or_beaten", "last_forecast_filed", "last_quarter_checked",
            "status"]
    with (out / MVP_TABLE).open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in recs:
            w.writerow(["" if r[c] is None else (f"{r[c]:.3f}" if isinstance(r[c], float) else r[c])
                        for c in cols])


# ------------------------------------------------------------------ signals --

def index_by_cik(scored: list, tones: list) -> tuple[dict, dict]:
    sc = defaultdict(list)
    for c in scored:
        sc[c["cik"]].append(c)
    for v in sc.values():
        v.sort(key=lambda c: c["known"])
    tn = defaultdict(list)
    for t in tones:
        if float(t["words"]) >= 200:
            tn[t["cik"]].append(t)
    for v in tn.values():
        v.sort(key=lambda t: t["filed"])
    return sc, tn


def signals(cik: str, asof: str, sc: dict, tn: dict) -> dict:
    """What was known about a company's leaders' claims and tone on asof."""
    out = {}
    known = [c for c in sc.get(cik, []) if c["known"] <= asof]
    last = known[-CRED_LAST:]
    if len(last) >= CRED_MIN:
        out["credibility"] = sum(c["status"] != "missed" for c in last) / len(last)
    if known and known[-1]["known"] >= add_days(asof, -SURPRISE_DAYS):
        out["surprise"] = known[-1]["err"]
    rel = [t for t in tn.get(cik, []) if t["filed"] <= asof]
    if rel and rel[-1]["filed"] >= add_days(asof, -SURPRISE_DAYS):
        net = lambda t: per_thousand(t, "confident") - per_thousand(t, "cautious")
        out["promo"] = per_thousand(rel[-1], "promo")
        if len(rel) >= 2:
            out["tone_shift"] = net(rel[-1]) - net(rel[-2])
    return out


SIGNALS = [("credibility", "Credibility: share of the last claims met or beaten", 1),
           ("surprise", "Last surprise: reported revenue against the guidance", 1),
           ("tone_shift", "Tone shift: confident minus cautious words, against the last release", 1),
           ("promo", "Promotional talk (counted against)", -1)]


def rank_check(panel: list, dev: list, cik_of: dict, sc: dict, tn: dict, mvp: set,
               spearman, universe) -> dict:
    res = defaultdict(lambda: defaultdict(list))
    cnt = defaultdict(lambda: defaultdict(list))
    cov = defaultdict(list)
    for i in dev:
        q = panel[i]
        asof = q["date"].isoformat()
        sig = {}
        for t, f in q["features"].items():
            if f.get("g8") is None or q["outcomes"][t][0] is None:
                continue
            sig[t] = signals(cik_of.get(t, ""), asof, sc, tn)
        for key, _, sign in SIGNALS:
            cov[key].append(sum(key in s for s in sig.values()) / max(1, len(sig)))
        for u in ("tech8", "pit"):
            keep = set(universe(q, u, mvp))
            for key, _, sign in SIGNALS:
                pairs = [(sign * s[key], q["outcomes"][t][0]) for t, s in sig.items()
                         if t in keep and key in s]
                if len(pairs) >= (30 if u == "pit" else 100):
                    r = spearman([a for a, _ in pairs], [b for _, b in pairs])
                    if r is not None:
                        res[u][key].append((q["date"], r))
                        cnt[u][key].append(len(pairs))
    return {"res": res, "count": cnt,
            "coverage": {k: statistics.mean(v) for k, v in cov.items()}}


# ------------------------------------------------------------------- report --

def pct(x) -> str:
    return "" if x is None else f"{x * 100:+.1f}%"


def num2(x) -> str:
    return "" if x is None else f"{x:.2f}"


def share(x) -> str:
    return "" if x is None else f"{x:.0%}"


def report(out: Path, scored: list, n_claims: int, v: dict, rc: dict | None, summ, spearman,
           n_rel: int, n_ceo: int) -> None:
    st = defaultdict(int)
    for c in scored:
        st[c["status"]] += 1
    n = max(1, len(scored))
    lines = ["# Views lane: whose forward claims came true (phase 4)", "",
             f"Run: {dt.date.today()}. Code: scripts/views_signals.py and scripts/score_views.py. "
             f"Source: free SEC filings only: {n_rel:,} earnings releases from 2009 on, "
             f"{n_ceo:,} of them quoting a named chief executive, and quarterly revenue as first "
             "reported to SEC. Claims are revenue guidance for the quarter in progress, read by "
             "fixed rules (no language model).", "",
             "## Claims", "",
             f"{n_claims:,} guidance ranges read; {len(scored):,} matched to a reported quarter. "
             f"Beat {st['beat'] / n:.0%}, met {st['met'] / n:.0%}, missed {st['missed'] / n:.0%}. "
             f"Median reported revenue against the middle of the range: "
             f"{pct(statistics.median(c['err'] for c in scored) if scored else None)}.", "",
             f"## Shortlist: chief executives with {MIN_CLAIMS}+ claims and {MIN_HALF}+ in each "
             f"half (before and from {SPLIT_YEAR}), most reliable first", "",
             "| Chief executive | Company | Claims | Met or beaten | Before 2019 | From 2019 | "
             "Median vs middle | Promotional words per 1,000 |",
             "|---|---|---|---|---|---|---|---|"]
    sl = shortlist(v)
    promos = sorted(r["promo"] for r in v.values() if r["promo"] is not None)
    p75 = promos[int(0.75 * len(promos))] if promos else None
    for k, r in sl[:SHORTLIST]:
        flag = " (high)" if p75 is not None and r["promo"] is not None and r["promo"] >= p75 else ""
        lines.append(f"| {k} | {'; '.join(r['companies'][:2])} | {r['claims']} | {share(r['hit'])} | "
                     f"{share(r['old_hit'])} ({r['old_n']}) | {share(r['new_hit'])} ({r['new_n']}) | "
                     f"{pct(r['err'])} | "
                     f"{num2(r['promo'])}{flag} |")
    if not sl:
        lines.append("| None with enough claims | | | | | | | |")
    keep_old = [r["old_hit"] for _, r in sl]
    keep_new = [r["new_hit"] for _, r in sl]
    if len(sl) >= 10:
        lines += ["", f"Do records carry forward? Across the {len(sl)} chief executives with claims "
                  f"in both halves, rank correlation of the share met or beaten before {SPLIT_YEAR} "
                  f"and from {SPLIT_YEAR}: {spearman(keep_old, keep_new):+.2f}."]
    both = [(r["promo"], r["hit"]) for r in v.values() if r["promo"] is not None and r["claims"] >= MIN_CLAIMS]
    if len(both) >= 10:
        lines.append(f"Promotional talk against reliability, across {len(both)} chief executives: "
                     f"rank correlation {spearman([a for a, _ in both], [b for _, b in both]):+.2f} "
                     "(below zero means the more promotional miss more).")
    lines += ["", "## Names you may know", "",
              "| Chief executive | Claims | Met or beaten | Before 2019 | From 2019 | Promotional words per 1,000 |",
              "|---|---|---|---|---|---|"]
    for name in KNOWN:
        r = next((r for k, r in v.items() if k.lower() == name.lower()), None)
        if r is None:
            lines.append(f"| {name} | no revenue guidance read in releases quoting them | | | | |")
        else:
            lines.append(f"| {name} | {r['claims']} | {share(r['hit'])} | {share(r['old_hit'])} "
                         f"({r['old_n']}) | {share(r['new_hit'])} ({r['new_n']}) | "
                         f"{num2(r['promo'])} |")
    if rc:
        lines += ["", "## Does it matter for the stock? (development quarters only, no try)", "",
                  "Rank correlation of each signal known on the date with the 12-month return "
                  "against all tech filers.", "",
                  "| Signal | Share of tech filers with it | All tech filers | Range | The 81 as they were | Range | Quarters inside the 81 | Companies a quarter inside the 81 |",
                  "|---|---|---|---|---|---|---|---|"]
        for key, label, _ in SIGNALS:
            a = summ(rc["res"]["tech8"].get(key, []))
            b = summ(rc["res"]["pit"].get(key, []))
            f = lambda s: (f"{s['mean']:+.3f}", f"{s['low']:+.3f} to {s['high']:+.3f}") \
                if s.get("mean") is not None else ("", "")
            nq = rc.get("count", {}).get("pit", {}).get(key, [])
            lines.append(f"| {label} | {share(rc['coverage'].get(key))} | {f(a)[0]} | {f(a)[1]} | "
                         f"{f(b)[0]} | {f(b)[1]} | {len(nq)} | "
                         f"{'' if not nq else round(statistics.mean(nq))} |")
    lines += ["", "## Notes", "",
              "- Only revenue guidance for the quarter in progress is scored; yearly guidance, "
              "margins and product claims are not yet read.",
              "- Many companies, Apple and Alphabet among them, give no guidance in their "
              "releases, so their leaders have no record here.",
              "- Industry leaders, experts, analysts on television, podcasts and social posts need "
              "dated transcripts; no free archive gives them in a form that can be scored yet.",
              "- Records come from public SEC filings; no per-company Sharadar value is written."]
    (out / REPORT).write_text("\n".join(lines) + "\n")
    with (out / TABLE).open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["chief_executive", "companies", "claims", "met_or_beaten", "before_2019",
                    "before_2019_claims", "from_2019", "from_2019_claims", "median_vs_middle",
                    "promo_per_1000"])
        for k, r in sorted(v.items(), key=lambda kr: -kr[1]["claims"]):
            if r["claims"] < MIN_CLAIMS:
                continue
            w.writerow([k, "; ".join(r["companies"][:3]), r["claims"], f"{r['hit']:.3f}",
                        "" if r["old_hit"] is None else f"{r['old_hit']:.3f}", r["old_n"],
                        "" if r["new_hit"] is None else f"{r['new_hit']:.3f}", r["new_n"],
                        f"{r['err']:.4f}", "" if r["promo"] is None else f"{r['promo']:.3f}"])


# --------------------------------------------------------------------- main --

def main() -> int:
    import edgar_compare as ec
    import score_12m as s12
    import score_signals as sg
    t0 = time.time()
    if not vsig.COMPLETE.exists():
        raise SystemExit("Views data isn't complete yet (scripts/views_signals.py).")
    claims, tones = rows(vsig.CLAIMS), rows(vsig.TONE_CSV)
    actuals = rows(vsig.ACTUALS)
    names = {r["cik"]: r["name"] for r in rows(vsig.NAMES) if r.get("name")}
    scored = score_claims(claims, actuals)
    v = voices(scored, tones, names)
    print(f"{len(claims):,} claims, {len(scored):,} scored, {len(v):,} chief executives",
          flush=True)
    with s12.MVP_FILE.open() as fh:
        mvp = list(csv.DictReader(fh))
    s12.OUT.mkdir(parents=True, exist_ok=True)
    recs = mvp_records(scored, tones, mvp)
    write_mvp(s12.OUT, recs)
    print(f"MVP records: {sum(r['status'] == 'record' for r in recs)} with a record, "
          f"{sum(r['status'] != 'record' for r in recs)} without", flush=True)
    panel, _ = sg.load("rnd")
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    cik_map, _ = ec.sharadar_ciks()
    cik_of = {t: c for c, ts in cik_map.items() for t in ts}
    sc, tn = index_by_cik(scored, tones)
    rc = rank_check(panel, dev, cik_of, sc, tn, s12.mvp_tickers(), ec.spearman, sg.dc.universe)
    s12.OUT.mkdir(parents=True, exist_ok=True)
    report(s12.OUT, scored, len(claims), v, rc, s12.summ, ec.spearman, len(tones),
           sum(1 for t in tones if t.get("ceo")))
    print(f"done in {time.time() - t0:,.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
