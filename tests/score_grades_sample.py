"""Offline check of the first letter-grade test (scripts/score_grades.py) on
made-up data: no network, no secrets, no real company data.

Checks the opportunistic-insider rule (routine traders left out, insiders
without 3 years of history left out, only trades filed by the date), the R&D
track record and 10-K rubric rates (only 10-Ks filed by the date), that bars
come from development quarters only (changing locked values leaves them
alone), the points and letter cut-offs, that a planted signal passes and a
reversed one fails, that the locked quarters open only once with one try
logged, that the ratings cross-check is aggregates only, and that no ticker
reaches the written files.

    python tests/score_grades_sample.py OUT_DIR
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
import score_grades as sgr       # noqa: E402

D = lambda y, m, d: dt.date(y, m, d).toordinal()


class FakeCtx:
    def __init__(self, rows, fresh=True):
        self._rows, self.fresh = rows, fresh
        self.cur = (0, 0) if rows else None

    def row(self, lag):
        r = self._rows.get(lag)
        return None if r is None else (0, 0, r)

    def v(self, lag, f):
        r = self._rows.get(lag)
        return None if r is None else r.get(f)


def check_raw() -> None:
    # Owner A trades every March (routine); owner B trades in different months
    # each year (opportunistic); owner C has no 3-year history.
    trades = []
    for y in (2012, 2013, 2014, 2015):
        trades.append((D(y, 3, 10), D(y, 3, 12), "A", "S"))
    for y, m in ((2012, 1), (2013, 5), (2014, 9)):
        trades.append((D(y, m, 10), D(y, m, 12), "B", "S"))
    trades.append((D(2015, 2, 10), D(2015, 2, 12), "B", "P"))
    trades.append((D(2015, 2, 11), D(2015, 2, 13), "C", "S"))
    trades.append((D(2015, 7, 1), D(2015, 7, 3), "B", "S"))   # filed after the date
    s = sgr.insider_signal(trades, D(2015, 6, 30))
    assert s == 1.0, s                       # only B's February buy counts
    assert sgr.insider_signal(trades, D(2016, 6, 30)) is None

    rows = {k: {"revenue": 100 * 1.1 ** (6 - k), "rnd": 10 * 1.1 ** (6 - k)} for k in range(7)}
    tr = sgr.track_record(FakeCtx(rows))
    assert abs(tr - 0.10 / 0.10) < 1e-9, tr
    assert sgr.track_record(FakeCtx({0: {"revenue": 1}})) is None

    tenk = [(D(2014, 2, 1), 5000, 0.9, {k: 1 for k in sgr.fsig.FAMILIES}),
            (D(2015, 2, 1), 10000, 0.5, {k: 5 for k in sgr.fsig.FAMILIES})]
    st = sgr.strat_text(tenk, D(2014, 12, 31))
    assert abs(st["str_network"] - 2.0) < 1e-9 and st["str_same"] == 0.9, st
    st = sgr.strat_text(tenk, D(2015, 3, 1))
    assert abs(st["str_network"] - 5.0) < 1e-9 and st["str_same"] == 0.5, st
    assert sgr.strat_text(tenk, D(2017, 3, 1)) == {}, "stale 10-K"
    assert sgr.letter(3.3) == "A+" and sgr.letter(2.8) == "A" and sgr.letter(2.0) == "B"
    assert sgr.letter(1.3) == "C" and sgr.letter(0.0) == "D"
    print("raw ok")


def make_panel(sign: float, seed: int = 5) -> tuple[list, set]:
    rng = random.Random(seed)
    groups = ["Chips", "Software", "IT services", "Hardware and storage"]
    tickers = [f"T{i:03d}" for i in range(320)]
    start = dt.date(2011, 12, 31).toordinal()
    panel = []
    for k in range(56):
        d = dt.date.fromordinal(start + 91 * k)
        feats, outs = {}, {}
        for i, t in enumerate(tickers):
            z = rng.gauss(0, 1)
            raw = {m: rng.gauss(0, 1) + (0.8 * z * sgr.MEASURES[m][1]) for m in sgr.MEASURES}
            if d >= s12.LOCK_FROM:
                raw["fin_gross"] += 50       # locked values far off: bars must not move
            feats[t] = {"g8": groups[i % 4], "group": groups[i % 4], "score": 1, "graw": raw}
            x = sign * 0.06 * z + rng.gauss(0, 0.2)
            outs[t] = (x, x)
        panel.append({"date": d, "features": feats, "outcomes": outs,
                      "members": frozenset(tickers[:100])})
    return panel, set(tickers[200:260])


def check_run(out: Path) -> None:
    meta = {"sp_source": "made up"}
    panel, mvp = make_panel(1.0)
    fake_check = lambda p, b, m: {"companies": 3, "of": 60, "earliest": "2019-01-01",
                                  "median_months": 40, "max_months": 80, "quarters": 4,
                                  "rank_corr": 0.1, "buy_gap": 0.05}
    r = sgr.run_all(panel, out, meta, "sample", mvp, check_fn=fake_check)
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    bars2 = sgr.fit_bars(panel, dev)
    assert r["bars"]["fin_gross"]["all"][3] < 5, "bars moved with locked values"
    assert bars2 == r["bars"]
    assert r["verdict"] == "passes", r["verdict"]
    assert r["tries"] == 1
    assert "rank correlation between overall grade points" in \
        (out / "REPORT_GRADES.md").read_text().lower()
    again = sgr.run_all(panel, out, meta, "sample", mvp, check_fn=None)
    assert again["locked"] is None and again["tries"] == 1, "locked opened twice"
    written = "".join(p.read_text() for p in out.iterdir() if p.is_file())
    assert "T0" not in written and "T1" not in written, "ticker in written files"

    bad = out.parent / (out.name + "_reversed")
    shutil.rmtree(bad, ignore_errors=True)
    panel2, mvp2 = make_panel(-1.0, seed=6)
    r2 = sgr.run_all(panel2, bad, meta, "sample", mvp2, check_fn=None)
    assert r2["verdict"] == "does not pass", r2["verdict"]
    print("run ok")


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/grades_sample")
    shutil.rmtree(out, ignore_errors=True)
    check_raw()
    check_run(out)
    print("score grades sample: all passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
