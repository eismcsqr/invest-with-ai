"""Offline check of the Actions lane (scripts/score_investors.py) on made-up
data: no network, no secrets, no real company or investor data.

Checks reading the holdings table (tech tickers only, non-share rows left
out, filings counted from any row), buys, sells and splits, the 45-day lag
before a call is judged, that an investor with planted skill passes and
skill-less investors rarely do (about as often as the sign-flip check
expects), that locked quarters are never read, and that the written files
hold investor names and summaries only, no ticker.

    python tests/score_investors_sample.py OUT_DIR
"""
from __future__ import annotations

import datetime as dt
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import score_12m as s12          # noqa: E402
import score_investors as si     # noqa: E402

D = lambda y, m, d: dt.date(y, m, d).toordinal()


def d2o(s):
    try:
        return dt.date.fromisoformat(s[:10]).toordinal()
    except ValueError:
        return None


def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def quarter_ends(n, start=(2013, 6, 30)):
    out, y, m = [], start[0], start[1]
    for _ in range(n):
        end = {3: 31, 6: 30, 9: 30, 12: 31}[m]
        out.append(dt.date(y, m, end))
        m += 3
        if m > 12:
            m, y = 3, y + 1
    return out


def check_reading() -> None:
    header = ["ticker", "investorname", "securitytype", "calendardate", "value", "units", "price"]
    rows = [
        ["AAA", "FUND ONE", "SHR", "2014-03-31", "1000", "10", "100"],
        ["AAA", "FUND ONE", "CALL", "2014-03-31", "1000", "10", "100"],   # option: left out
        ["ZZZ", "FUND ONE", "SHR", "2014-06-30", "50", "5", "10"],        # not tech: filing only
        ["AAA", "FUND ONE", "SHR", "2014-09-30", "1000", "40", "25"],     # 4-for-1 split
        ["BBB", "FUND ONE", "SHR", "2014-09-30", "1000", "10", "100"],
        ["AAA", "FUND TWO", "SHR", "2014-03-31", "1000", "10", "100"],
        ["AAA", "FUND TWO", "SHR", "2014-06-30", "1000", "20", "100"],    # buy
        ["short"],
    ]
    pos, filed, names, n = si.read_holdings(header, iter(rows), {"AAA", "BBB"}, d2o, num)
    assert n == 7, n
    one, two = names.index("FUND ONE"), names.index("FUND TWO")
    assert len(filed[one]) == 3, filed[one]
    assert pos[(one, "AAA")][D(2014, 3, 31)] == (10.0, 100.0)
    assert ("ZZZ" not in {t for _, t in pos}), "non-tech kept"
    cl = si.calls(pos, filed)
    # FUND ONE: June has no AAA -> sell in June; Sept AAA new again -> buy; BBB new -> buy.
    b, s = cl[(one, D(2014, 6, 30))]
    assert s == ["AAA"] and b == [], (b, s)
    b, s = cl[(one, D(2014, 9, 30))]
    assert sorted(b) == ["AAA", "BBB"], b
    b, s = cl[(two, D(2014, 6, 30))]
    assert b == ["AAA"] and s == [], (b, s)
    assert si.is_split(10, 100, 40, 25) and not si.is_split(10, 100, 20, 100)
    assert si.is_reverse_split(40, 25, 10, 100)
    # A split between filed quarters is a hold, not a buy.
    pos2 = {(0, "AAA"): {D(2014, 3, 31): (10, 100), D(2014, 6, 30): (40, 25)}}
    cl2 = si.calls(pos2, {0: {D(2014, 3, 31), D(2014, 6, 30)}})
    assert not any(v[0] or v[1] for v in cl2.values()), dict(cl2)
    print("holdings, buys, sells and splits: ok")


def check_ids() -> None:
    # The direct API gives investorid in place of investorname, and no price.
    header = ["ticker", "investorid", "securitytype", "date", "value", "units"]
    rows = [["AAA", "1649339", "SHR", "2014-03-31", "1000", "10"],
            ["AAA", "1649339", "SHR", "2014-06-30", "1000", "40"]]   # units x4, price /4
    pos, filed, names, _ = si.read_holdings(header, iter(rows), {"AAA"}, d2o, num)
    assert names == ["1649339"] and pos[(0, "AAA")][D(2014, 3, 31)] == (10.0, 100.0)
    assert not any(v[0] or v[1] for v in si.calls(pos, filed).values())
    atom = b"<feed><entry><content><cik>0001649339</cik></content></entry></feed>"
    assert si.sec_ciks("SCION ASSET", lambda u: atom) == {1649339}
    ids = si.known_ids(["1649339", "999"], {"Scion Asset Management (Michael Burry)": {1649339}})
    assert ids["Scion Asset Management (Michael Burry)"] == {0}
    fake = lambda u: b'{"name": "Scion Asset Management, LLC"}' if "0001649339" in u else None
    shown = si.display_names(["1649339", "999"], {0, 1}, fake)
    assert shown == ["Scion Asset Management, LLC (SEC 1649339)", "SEC filer 999"], shown
    assert si.code_of("Scion Asset") == "SCIONA"
    ids = si.known_ids(["SCIONA", "BERKS1", "COATUE", "XYZ"])
    assert ids["Scion Asset Management (Michael Burry)"] == {0}
    assert ids["Berkshire Hathaway (Warren Buffett)"] == {1}
    assert ids["Coatue"] == {2}
    print("investor ids, codes and SEC names: ok")


def check_lag() -> None:
    dates = [d.toordinal() for d in quarter_ends(6, (2014, 3, 31))]
    # Holdings for 2014-03-31 are public mid-May: judged from 2014-06-30.
    assert si.decision_index(D(2014, 3, 31), dates) == 1
    assert si.decision_index(D(2014, 12, 31), dates) == 4
    assert si.decision_index(D(2016, 3, 31), dates) is None
    print("45-day lag: ok")


def synthetic(seed=3, n_q=40, n_t=60, n_inv=60):
    rng = random.Random(seed)
    dates = [d.toordinal() for d in quarter_ends(n_q)]
    tickers = [f"T{i}" for i in range(n_t)]
    outcomes = [{t: rng.gauss(0, 0.3) for t in tickers} for _ in dates]
    names = ["SKILLED FUND"] + [f"PLAIN FUND {i}" for i in range(n_inv - 1)]
    cl = {}
    for k in range(n_inv):
        for i, q in enumerate(dates[:-1]):
            nxt = outcomes[i + 1]
            ranked = sorted(tickers, key=lambda t: nxt[t])
            if k == 0:      # buys from the top third, sells from the bottom third
                buys = rng.sample(ranked[-20:], 4)
                sells = rng.sample(ranked[:20], 4)
            else:
                buys, sells = rng.sample(tickers, 4), rng.sample(tickers, 4)
            cl[(k, q)] = (buys, sells)
    return dates, outcomes, names, cl


def check_skill(out: Path) -> None:
    dates, outcomes, names, cl = synthetic()
    series = si.skill_series(cl, outcomes, dates)
    assert all(len(v) > 30 for v in series.values())
    covered = sorted({i for v in series.values() for i, _, _ in v})
    cut = covered[len(covered) // 2]
    ev = si.evaluate(series, names, cut)
    skilled = [r for r in ev["rows"] if r["investor"] == "SKILLED FUND"][0]
    assert skilled["passed"], skilled
    plain_passed = sum(r["passed"] for r in ev["rows"] if r["investor"] != "SKILLED FUND")
    assert plain_passed <= 4, plain_passed
    assert ev["null"] < 5, ev["null"]
    assert ev["picked_new_mean"] is not None
    print(f"planted skill passes; {plain_passed} of 59 plain funds pass, "
          f"luck check expects {ev['null']:.1f}: ok")
    # Locked quarters: empty outcome dicts are never read.
    locked = [dict(o) for o in outcomes]
    for i in range(30, len(locked)):
        locked[i] = {}
    s_l = si.skill_series(cl, locked, dates)
    assert max(i for v in s_l.values() for i, _, _ in v) < 30
    # Report: names and summaries only, no ticker.
    ins = {"series": [(i, 0.01 * ((-1) ** i)) for i in range(12)]}
    names_k = list(names)
    names_k[1] = "SCION ASSET MANAGEMENT LLC"
    known = si.known_rows(cl, outcomes, dates, names_k, None, cut)
    assert known[0][1]["old_q"] > 0 and known[0][1]["new_q"] > 0
    assert known[0][0].startswith("Scion") and known[0][1]["buys"] > 10, known[0]
    assert known[1][1] is None
    si.report(out, ev, known, ins, dates, cut, list(range(len(dates))), 1234, len(names),
              sum(len(v) for v in series.values()), s12.summ)
    for f in (si.REPORT, si.TABLE):
        text = (out / f).read_text()
        assert "SKILLED FUND" in text
        for t in (f"T{i}" for i in range(60)):
            assert f"{t} " not in text and f"{t}," not in text and f"{t}|" not in text, (f, t)
    print("report: names and summaries only: ok")


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/score_investors_sample")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    check_reading()
    check_ids()
    check_lag()
    check_skill(out)
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
