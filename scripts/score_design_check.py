"""Free design check for the 12-month stock score: development quarters only.

Two lead's calls from Dec 17 (Decisions rows 93 and 94) are read here before
any new method spends a try:

1. Peer groups. Measures are ranked inside eight tech peer groups (chips,
   chip equipment, software, hardware and storage, networking, electronic
   parts, IT services, internet platforms) instead of French's 48 groups.
2. Who the 81 are. Besides today's MVP list, the check reads "the 81 as they
   were": companies that were S&P 500 members on each date (Sharadar's
   S&P 500 table) and sit in one of the eight tech groups. Nasdaq-100-only
   members are left out, since no free history of that index is loaded.

It also reads two outcomes: the 12-month return against the company's French
group (as rounds one and two did) and against the median of all tech filers
(what an invest-or-not score across groups needs).

Nothing here opens the locked quarters: only quarter ends before LOCK_FROM are
built. Nothing is logged as a try. Per-company values stay on the runner;
only summaries are written.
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

import company_check as cc            # noqa: E402
import company_measures as cm         # noqa: E402
import edgar_compare as ec            # noqa: E402
import score_12m as s12               # noqa: E402
import score_harness as sh            # noqa: E402
import score_inputs as si             # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = s12.OUT

GROUPS8 = ["Chips", "Chip equipment", "Software", "Hardware and storage", "Networking",
           "Electronic parts", "IT services", "Internet platforms"]

# Hand-kept lists where one SEC code mixes groups (lead's call, Dec 17).
CHIP_EQUIPMENT = {"AMAT", "LRCX", "KLAC", "TER", "Q", "ACLS", "ONTO", "FORM", "COHU",
                  "KLIC", "UCTT", "ICHR", "ACMR", "VECO", "AEIS", "MKSI", "ENTG",
                  "PLAB", "BRKS", "AZTA", "CCMP", "NANO", "RTEC", "AXTI", "ATOM"}
INTERNET = {"GOOGL", "GOOG", "META", "AMZN", "NFLX", "DASH", "PINS", "SNAP", "UBER",
            "LYFT", "ABNB", "EBAY", "ETSY", "BKNG", "EXPE", "TRIP", "YELP", "ZG", "Z",
            "MTCH", "IAC", "ROKU", "CHWY", "W", "RDDT", "CARG", "CARS", "GRPN", "ANGI",
            "TWTR", "FB", "PCLN", "GRUB", "OPEN", "BMBL"}

UNIVERSES = [("tech8", "Eight tech groups"), ("pit", "The 81 as they were"),
             ("mvp", "Today's MVP list")]
MIN_N = {"tech8": 50, "pit": 25, "mvp": 25}
OUTCOMES = [("group", "against the company's French group"),
            ("tech", "against the median of all tech filers")]


def group8(ticker: str, sic, mvp_groups: dict) -> str | None:
    """The tech peer group, or None for a non-tech filer."""
    if ticker in mvp_groups:
        return mvp_groups[ticker]
    if ticker in INTERNET:
        return "Internet platforms"
    if ticker in CHIP_EQUIPMENT:
        return "Chip equipment"
    try:
        code = int(float(sic))
    except (TypeError, ValueError):
        return None
    if code == 3674:
        return "Chips"
    if code in (3576, 3661, 3663, 3669):
        return "Networking"
    if 3570 <= code <= 3579:
        return "Hardware and storage"
    if code == 7372:
        return "Software"
    if code in (7370, 7371, 7373, 7374, 7379):
        return "IT services"
    if 3600 <= code <= 3699 or 3810 <= code <= 3829 or code == 3357:
        return "Electronic parts"
    return None


def mvp_groups(path: Path = s12.MVP_FILE) -> dict:
    with open(path, newline="") as fh:
        return {r["ticker"]: r["group"] for r in csv.DictReader(fh)
                if r.get("group") in GROUPS8}


def sic_codes() -> dict:
    """{ticker: SEC industry code} from the runner's tickers table."""
    p = cm.find_table("tickers")
    header, rows = cm.open_rows(p)
    ix = {h: i for i, h in enumerate(header)}
    out = {}
    for r in rows:
        if len(r) < len(header):
            continue
        if r[ix["table"]].strip().lower() not in ("fundamentals", "sf1"):
            continue
        out.setdefault(r[ix["ticker"]], r[ix["siccode"]])
    return out


def assign(info: dict, sics: dict, mvpg: dict) -> dict:
    """{ticker: eight-group name} for every tech filer in info."""
    return {t: g for t in info if (g := group8(t, sics.get(t), mvpg))}


class Override:
    """Puts the eight tech groups into data.info for one cm.run, then restores.
    Internet platforms also get the tech broad group, so a small group falls
    back to tech peers, not retailers."""

    def __init__(self, info: dict, g8: dict):
        self.info, self.g8, self.saved = info, g8, {}

    def __enter__(self):
        for t, g in self.g8.items():
            u = self.info[t]
            self.saved[t] = (u["group"], u["broad"])
            u["group"] = g
            if g == "Internet platforms":
                u["broad"] = "BusEq"
        return self

    def __exit__(self, *exc):
        for t, (g, b) in self.saved.items():
            self.info[t]["group"], self.info[t]["broad"] = g, b
        return False


def tech_relative(data, tickers: set, asof: int) -> dict:
    """12-month return minus the median of all tech filers, winsorized."""
    rets = {t: r for t in sorted(tickers) if (r := cc.forward_return(data, t, asof)) is not None}
    if len(rets) < 5:
        return {}
    med = statistics.median(rets.values())
    keys = list(rets)
    return dict(zip(keys, cc.winsorize([rets[t] - med for t in keys])))


def tag(q: dict, g8: dict, tech_out: dict) -> None:
    """Adds the eight-group name and both outcomes to a built quarter.
    outcomes[t] becomes (against French group, against all tech)."""
    for t, f in q["features"].items():
        f["g8"] = g8.get(t)
    q["outcomes"] = {t: (x[0], tech_out.get(t)) for t, x in q["outcomes"].items()}


def universe(q: dict, u: str, mvp: set) -> set:
    f = q["features"]
    tech = {t for t, x in f.items() if x.get("g8")}
    if u == "tech8":
        return tech
    if u == "pit":
        return tech & set(q["members"])
    return set(f) & mvp


def measures(q: dict, s100: dict, u: str, mvp: set, which: int) -> dict:
    rows = [(s100[t], q["outcomes"][t][which]) for t in universe(q, u, mvp)
            if t in s100 and q["outcomes"].get(t, (None, None))[which] is not None]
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
    return out


def evaluate(panel: list, methods: list, mvp: set) -> dict:
    """{method: {outcome: {universe: {measure: [(date, value)]}}}}."""
    res = {}
    for m in methods:
        series = {o: defaultdict(lambda: defaultdict(list)) for o, _ in OUTCOMES}
        for i, q in enumerate(panel):
            raw = m.scores(s12.View(panel, i))
            if not raw:
                continue
            s100 = s12.pct_within(raw)
            for w, (o, _) in enumerate(OUTCOMES):
                for u, _ in UNIVERSES:
                    for k, val in measures(q, s100, u, mvp, w).items():
                        series[o][u][k].append((q["date"], val))
        res[m.key] = series
    return res


METHODS = [s12.CURRENT, si.PRIOR, si.CANDIDATES[0]]   # today's, round one, five
LABEL = {"current": "Today's Basic score", "equal": "Round one: three sub-scores",
         "five": "Five sub-scores"}


def load(first_lock: dt.date = s12.LOCK_FROM):
    """Development quarters only, built twice: French groups and eight groups."""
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
    g8 = assign(ed.info, sic_codes(), mvp_groups())
    print(f"loaded in {time.time() - t0:,.0f}s; {len(g8):,} filers in the eight groups", flush=True)
    dates = [d for d in cc.quarter_ends(sh.FIRST_DATE, today)
             if d < first_lock and d.toordinal() + cc.HORIZON <= last_px]
    french, eight, sizes = [], [], []
    for d in dates:
        t1 = time.time()
        asof = d.toordinal()
        with bsc.basic_mode():
            res_f = cm.run(ed, asof)
        members = bsc.members_on(spans, asof) if spans else bsc.largest(ed, res_f, asof)
        qf = sh.build_quarter(ed, res_f, asof, members)
        with Override(ed.info, g8), bsc.basic_mode():
            res_8 = cm.run(ed, asof)
            q8 = sh.build_quarter(ed, res_8, asof, members)
        tech_out = tech_relative(ed, {t for t in qf["features"] if t in g8}, asof)
        # Same companies and the same French-group outcome in both panels.
        common = set(qf["features"]) & set(q8["features"])
        for q, res in ((qf, res_f), (q8, res_8)):
            q["features"] = {t: f for t, f in q["features"].items() if t in common}
            q["outcomes"] = {t: qf["outcomes"][t] for t in common}
            q["members"] = frozenset(t for t in members if t in common)
            for t, f in q["features"].items():
                f["mom"] = s12.momentum(ed, t, asof)
            si.enrich(ed, res, asof, q["features"])
            tag(q, g8, tech_out)
            q["date"] = d
        french.append(qf)
        eight.append(q8)
        sizes.append(group_sizes(q8))
        print(f"{d}: {len(common):,} tested in {time.time() - t1:,.0f}s", flush=True)
    meta = {"sp_source": ("Sharadar's S&P 500 table (members on each date)" if spans else
                          f"largest 500 by market value (S&P 500 table not available: {sp_err})"),
            "quarters": len(dates), "first": dates[0] if dates else None,
            "last": dates[-1] if dates else None}
    return french, eight, sizes, meta


def group_sizes(q: dict) -> dict:
    """Per eight-group: filers tested, and of them point-in-time 81."""
    out = defaultdict(lambda: [0, 0])
    mem = set(q["members"])
    for t, f in q["features"].items():
        if f.get("g8"):
            out[f["g8"]][0] += 1
            out[f["g8"]][1] += t in mem
    return dict(out)


# ------------------------------------------------------------------- report --

def f3(x):
    return "–" if x is None else f"{x:+.3f}"


def pc(x):
    return "–" if x is None else f"{100 * x:+.1f}%"


def cell(s: dict) -> str:
    if s.get("mean") is None:
        return "–"
    return f"{f3(s['mean'])} ({f3(s.get('low'))} to {f3(s.get('high'))})"


def gain(a: dict, b: dict) -> dict:
    da, db = dict(a), dict(b)
    return s12.summ([(d, da[d] - db[d]) for d in da if d in db])


def report(out: Path, fr: dict, ei: dict, sizes: list, meta: dict) -> str:
    lines = ["# Stock score design check: peer groups and the 81 as they were", "",
             f"Run: {dt.date.today()}. Code: scripts/score_design_check.py. Development "
             f"quarters only ({meta['quarters']}, {meta['first']} to {meta['last']}); the "
             "locked quarters are not built or read, and no try is used.", "",
             "Methods are unchanged from rounds one and two. What changes is the peer "
             "groups the measures are ranked in (French's 48 groups or the eight tech "
             "groups) and who is tested. The 81 as they were: S&P 500 members on each "
             f"date that sit in the eight tech groups ({meta['sp_source']}; "
             "Nasdaq-100-only members left out).", ""]
    lines += ["## Group sizes (development average)", "",
              "| Group | Tech filers tested | Of them, S&P 500 members then |", "|---|---|---|"]
    for g in GROUPS8:
        a = [s.get(g, [0, 0]) for s in sizes]
        n = max(1, len(a))
        lines.append(f"| {g} | {sum(x[0] for x in a) / n:,.0f} | {sum(x[1] for x in a) / n:,.1f} |")
    for o, otitle in OUTCOMES:
        lines += ["", f"## Rank correlation, 12-month return {otitle}", "",
                  "| Method | Peer groups | " + " | ".join(t for _, t in UNIVERSES) + " |",
                  "|---|---|" + "---|" * len(UNIVERSES)]
        for m in METHODS:
            for name, res in (("French 48", fr), ("Eight tech", ei)):
                row = [cell(s12.summ(res[m.key][o][u].get("rank_corr", []))) for u, _ in UNIVERSES]
                lines.append(f"| {LABEL[m.key]} | {name} | " + " | ".join(row) + " |")
        lines += ["", "Returns by fifth of score, lowest to highest, eight tech groups:", "",
                  "| Method | Universe | 1 | 2 | 3 | 4 | 5 |", "|---|---|---|---|---|---|---|"]
        for m in METHODS:
            for u, utitle in UNIVERSES:
                s = ei[m.key][o][u]
                vals = [pc(s12.summ(s.get(f"band{b}", [])).get("mean")) for b in range(1, 6)]
                lines.append(f"| {LABEL[m.key]} | {utitle} | " + " | ".join(vals) + " |")
        lines += ["", "Gain from the eight tech groups over French's groups, same companies "
                  "each quarter:", "", "| Method | " + " | ".join(t for _, t in UNIVERSES) + " |",
                  "|---|" + "---|" * len(UNIVERSES)]
        for m in METHODS:
            row = [cell(gain(ei[m.key][o][u].get("rank_corr", []),
                             fr[m.key][o][u].get("rank_corr", []))) for u, _ in UNIVERSES]
            lines.append(f"| {LABEL[m.key]} | " + " | ".join(row) + " |")
    lines += ["", "## Notes", "",
              "- Diagnostic only: development quarters, no locked quarters, no try used.",
              "- Peer lists for chip equipment and internet platforms are hand-kept from "
              "today's companies, so older peers that have since gone are missing from "
              "those two groups' peer sets.",
              "- Per-company values stay on the runner; only these summaries are committed."]
    text = "\n".join(lines) + "\n"
    (out / "REPORT_DESIGN_CHECK.md").write_text(text)
    rows = [["outcome", "method", "groups", "universe", "rank_corr", "lo", "hi", "quarters"]]
    for o, _ in OUTCOMES:
        for m in METHODS:
            for name, res in (("french", fr), ("eight", ei)):
                for u, _ in UNIVERSES:
                    s = s12.summ(res[m.key][o][u].get("rank_corr", []))
                    rows.append([o, m.key, name, u, s.get("mean"), s.get("low"), s.get("high"),
                                 s.get("quarters")])
    with open(out / "summary_design_check.csv", "w", newline="") as fh:
        csv.writer(fh).writerows(rows)
    return text


def run_all(french: list, eight: list, sizes: list, meta: dict, out: Path, mvp: set) -> str:
    out.mkdir(parents=True, exist_ok=True)
    for q in french + eight:
        assert q["date"] < s12.LOCK_FROM, "locked quarter in the design check"
    fr = evaluate(french, METHODS, mvp)
    ei = evaluate(eight, METHODS, mvp)
    return report(out, fr, ei, sizes, meta)


def main() -> int:
    french, eight, sizes, meta = load()
    if not french:
        print("no development quarters built")
        return 1
    run_all(french, eight, sizes, meta, OUT, s12.mvp_tickers())
    print(f"wrote {OUT / 'REPORT_DESIGN_CHECK.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
