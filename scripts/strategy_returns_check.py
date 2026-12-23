"""Strategy grades vs later returns, on years the last try never uses
(Kshitij, Dec 23: "run the returns check").

Input: config/strategy_grades_input.csv, one Strategy grade per 10-K of the 81
(from the real read of each 10-K; grades come from public SEC filings only).
Prices: Sharadar daily prices, read on the runner only. Only the summary in
data/company/strategy_returns/REPORT.md is committed; nothing per company.

Pass bar (written before the run, in the plan kept with the grades):
12-month, within filing year, average yearly rank correlation >= +0.10, its
90% range from resampling years above zero, and top third beating bottom
third on average.

No window may end on or after 2023-01-01, so the last try's held-out years
(2023 to 2025) stay untouched.
"""
from __future__ import annotations

import csv
import datetime as dt
import random
import statistics as st
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_company_data as fcd   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GRADES = ROOT / "config" / "strategy_grades_input.csv"
OUT = ROOT / "data" / "company" / "strategy_returns"
HOLDOUT = dt.date(2023, 1, 1)
HORIZONS = {"12 months": 365, "3 years": 3 * 365}
QUESTIONS = ["network", "switching", "scale", "unique", "users", "pricing", "disruption", "turning"]
MIN_PER_YEAR = 10
MIN_PER_GROUP = 4
BOOT = 5000


def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s[:10])


def ranks(v: list[float]) -> list[float]:
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def corr(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3:
        return None
    ma, mb = st.mean(a), st.mean(b)
    sa = sum((x - ma) ** 2 for x in a) ** 0.5
    sb = sum((y - mb) ** 2 for y in b) ** 0.5
    if not sa or not sb:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def spearman(a, b):
    return corr(ranks(a), ranks(b))


def resid(y: list[float], x: list[float]) -> list[float]:
    mx, my = st.mean(x), st.mean(y)
    vx = sum((v - mx) ** 2 for v in x)
    beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / vx if vx else 0.0
    return [b - my - beta * (a - mx) for a, b in zip(x, y)]


def load_prices(tickers: set) -> dict:
    key = fcd._api_key()
    path = fcd.download_table("stocks", key)
    del key
    header, rows = fcd.open_rows(path)
    ix = {h: i for i, h in enumerate(header)}
    pc = ix["closeadj"] if "closeadj" in ix else ix["close"]
    it, idt = ix["ticker"], ix["date"]
    px = defaultdict(list)
    for r in rows:
        if len(r) < len(header) or r[it] not in tickers:
            continue
        try:
            v = float(r[pc])
        except ValueError:
            continue
        if v > 0:
            px[r[it]].append((d(r[idt]), v))
    for t in px:
        px[t].sort()
    return px, ("closeadj" if "closeadj" in ix else "close")


def window_return(series, filed: dt.date, days: int):
    dates = [x[0] for x in series]
    i = bisect_right(dates, filed)          # first trading day strictly after filing
    if i >= len(dates):
        return None, None, None
    start_d, start_p = series[i]
    end_target = start_d + dt.timedelta(days=days)
    j = bisect_right(dates, end_target) - 1
    if j <= i or (end_target - dates[j]).days > 10:
        return None, start_d, end_target
    return series[j][1] / start_p - 1, start_d, end_target


def summarize(byyear: dict, key: str) -> dict:
    vals = [v for v in byyear.values() if v.get(key) is not None]
    xs = [v[key] for v in vals]
    if not xs:
        return {"mean": None}
    rnd = random.Random(7)
    boots = sorted(st.mean(rnd.choice(xs) for _ in xs) for _ in range(BOOT))
    return {"mean": st.mean(xs), "lo": boots[int(0.05 * BOOT)], "hi": boots[int(0.95 * BOOT) - 1],
            "pos": sum(x > 0 for x in xs) / len(xs), "n": len(xs)}


def year_stats(items: list[dict], score_key: str = "points") -> dict:
    s = [it[score_key] for it in items]
    r = [it["ret"] for it in items]
    out = {"rc": spearman(s, r)}
    order = sorted(items, key=lambda it: it[score_key])
    k = len(order) // 3
    if k:
        out["spread"] = st.mean(it["ret"] for it in order[-k:]) - st.mean(it["ret"] for it in order[:k])
    return out


def run(grades: list[dict], px: dict) -> tuple[dict, dict]:
    evals = {"lookahead_ok": True, "holdout_ok": True}
    res = {}
    for hname, days in HORIZONS.items():
        elig, priced, extreme = 0, [], 0
        for g in grades:
            filed = d(g["filed"])
            if filed < dt.date(2009, 1, 1):
                continue
            # The whole window must end before the holdout; a start can come a
            # few days after filing, so leave a margin of 15 days.
            if filed + dt.timedelta(days=days + 15) >= HOLDOUT:
                continue
            elig += 1
            series = px.get(g["ticker"])
            if not series:
                continue
            ret, start_d, end_t = window_return(series, filed, days)
            if ret is None:
                continue
            if start_d <= filed:
                evals["lookahead_ok"] = False
            if end_t >= HOLDOUT:
                evals["holdout_ok"] = False
                continue
            if ret > 10 or ret < -0.95:
                extreme += 1
            priced.append({**g, "ret": ret, "year": filed.year})
        by = defaultdict(list)
        for it in priced:
            by[it["year"]].append(it)
        years = {y: v for y, v in by.items() if len(v) >= MIN_PER_YEAR}
        ys = {y: year_stats(v) for y, v in years.items()}
        # Within peer group and year: points and returns ranked inside each group.
        wg = {}
        for y, v in years.items():
            groups = defaultdict(list)
            for it in v:
                groups[it["group"]].append(it)
            a, b = [], []
            for gl in groups.values():
                if len(gl) < MIN_PER_GROUP:
                    continue
                rp = ranks([x["points"] for x in gl])
                rr = ranks([x["ret"] for x in gl])
                n = len(gl)
                a += [(p - (n + 1) / 2) / n for p in rp]
                b += [(q - (n + 1) / 2) / n for q in rr]
            wg[y] = {"rc": corr(a, b) if len(a) >= 8 else None}
        # Beyond the filing's own revenue growth.
        ctrl = {}
        for y, v in years.items():
            vv = [it for it in v if it["rev_growth"] is not None]
            if len(vv) < MIN_PER_YEAR:
                continue
            e = resid(ranks([it["points"] for it in vv]), ranks([it["rev_growth"] for it in vv]))
            ctrl[y] = {"rc": corr(e, ranks([it["ret"] for it in vv])),
                       "growth_rc": spearman([it["rev_growth"] for it in vv], [it["ret"] for it in vv])}
        qs = {}
        for q in QUESTIONS:
            per = {y: {"rc": spearman([it[q] for it in v], [it["ret"] for it in v])} for y, v in years.items()}
            qs[q] = summarize(per, "rc")
        res[hname] = {
            "eligible": elig, "priced": len(priced), "extreme": extreme,
            "years": sorted(years), "per_year": {y: (len(years[y]), ys[y]) for y in sorted(years)},
            "rc": summarize(ys, "rc"), "spread": summarize(ys, "spread"),
            "within_group": summarize(wg, "rc"), "beyond_growth": summarize(ctrl, "rc"),
            "growth_alone": summarize({y: {"rc": c["growth_rc"]} for y, c in ctrl.items()}, "rc"),
            "questions": qs,
        }
    return res, evals


def pct(x):
    return "n/a" if x is None else f"{x * 100:+.1f}%"


def f3(x):
    return "n/a" if x is None else f"{x:+.3f}"


def rng(s, f=f3):
    if s.get("mean") is None:
        return "n/a"
    return f"{f(s['mean'])} ({f(s['lo'])} to {f(s['hi'])}), {s['pos'] * 100:.0f}% of {s['n']} years above zero"


def verdict(r: dict) -> str:
    rc, sp = r["rc"], r["spread"]
    if rc.get("mean") is None:
        return "No result"
    ok = rc["mean"] >= 0.10 and rc["lo"] > 0 and (sp.get("mean") or 0) > 0
    if ok:
        return "PASS: worth keeping"
    if rc["mean"] > 0:
        return "WEAK: above zero but a bar missed; context only, not for a score"
    return "DROP: zero or below"


def write_report(res: dict, evals: dict, price_col: str) -> str:
    L = ["# Strategy grades vs later returns", "",
         f"Run {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC. Prices: Sharadar daily ({price_col}). "
         "Compared within each filing year. No window ends on or after 2023-01-01.", ""]
    for h, r in res.items():
        L += [f"## {h}", "",
              f"- 10-Ks eligible: {r['eligible']}; priced: {r['priced']} "
              f"({(r['priced'] / r['eligible'] * 100 if r['eligible'] else 0):.0f}%); extreme returns: {r['extreme']}",
              f"- Filing years used: {r['years'][0] if r['years'] else '-'} to {r['years'][-1] if r['years'] else '-'} "
              f"({len(r['years'])} years with {MIN_PER_YEAR}+ companies)",
              f"- Rank correlation of points with return, average of years: {rng(r['rc'])}",
              f"- Top third minus bottom third, average of years: {rng(r['spread'], pct)}",
              f"- Within peer group and year: {rng(r['within_group'])}",
              f"- Beyond the filing's own revenue growth: {rng(r['beyond_growth'])}",
              f"- Revenue growth alone, for comparison: {rng(r['growth_alone'])}",
              f"- Verdict against the pass bar: **{verdict(r)}**" if h == "12 months" else
              f"- Second look (no pass bar): {verdict(r)}",
              "", "Each question alone (reading only, nothing tuned):", "",
              "| Question | Rank correlation, average of years | Years above zero |", "| --- | --- | --- |"]
        for q, s in r["questions"].items():
            L.append(f"| {q} | {f3(s.get('mean'))} | {('%.0f%%' % (s['pos'] * 100)) if s.get('mean') is not None else 'n/a'} |")
        L += ["", "| Filing year | 10-Ks | Rank correlation | Top minus bottom third |", "| --- | --- | --- | --- |"]
        for y, (n, s) in r["per_year"].items():
            L.append(f"| {y} | {n} | {f3(s.get('rc'))} | {pct(s.get('spread'))} |")
        L.append("")
    cov = res["12 months"]["priced"] / max(1, res["12 months"]["eligible"])
    L += ["## Evals", "",
          f"1. Price coverage (12 months) at least 90%: {'pass' if cov >= 0.9 else 'FAIL'} ({cov * 100:.0f}%)",
          f"2. No look-ahead (every start after its filing date): {'pass' if evals['lookahead_ok'] else 'FAIL'}",
          f"3. Holdout untouched (no window ends on or after 2023-01-01): {'pass' if evals['holdout_ok'] else 'FAIL'}",
          f"4. Extreme returns counted: {res['12 months']['extreme']} (12 months), {res['3 years']['extreme']} (3 years)",
          "5. Nothing per company committed: only this summary.", ""]
    return "\n".join(L)


def main() -> int:
    grades = []
    with open(GRADES, newline="") as fh:
        for r in csv.DictReader(fh):
            g = {k: r[k] for k in ("ticker", "group", "filed")}
            for k in QUESTIONS + ["power", "points"]:
                g[k] = float(r[k])
            g["disruption"] = -g["disruption"]      # higher threat is worse
            g["rev_growth"] = float(r["rev_growth"]) if r["rev_growth"] else None
            grades.append(g)
    tickers = {g["ticker"] for g in grades} | {"GOOGL"}
    px, col = load_prices(tickers)
    if "GOOG" not in px and "GOOGL" in px:
        px["GOOG"] = px["GOOGL"]
    print(f"{len(grades)} grades, prices for {len(px)} of {len(tickers)} tickers")
    res, evals = run(grades, px)
    report = write_report(res, evals, col)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REPORT.md").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
