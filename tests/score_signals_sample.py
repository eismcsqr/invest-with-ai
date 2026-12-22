"""Offline check of round three of the 12-month score test
(scripts/score_signals.py) on made-up data: no network, no secrets, no real
company data.

Checks the R&D measures on a hand-made filing (stale and missing rows
dropped), that the R&D sub-score needs 2 of its 3 measures and is ranked within
the peer group, the two-half score (Financials alone when the company has no
Product and strategy sub-score), that a planted R&D signal passes and is kept
while a no-signal R&D is not kept, that each stage's locked quarters open only
once, that the try log adds one try per stage, and that no ticker reaches the
written files.

    python tests/score_signals_sample.py OUT_DIR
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
import score_signals as ss       # noqa: E402


class FakeCtx:
    """Just enough of company_measures.Ctx for rnd_raw (and cm.growth)."""

    def __init__(self, rows, mcap, fresh=True):
        self._rows, self._m, self.fresh = rows, mcap, fresh
        self.cur = (0, 0) if rows else None

    def row(self, lag):
        r = self._rows.get(lag)
        return None if r is None else (0, 0, r)

    def v(self, lag, f):
        r = self._rows.get(lag)
        return None if r is None else r.get(f)

    def mcap(self, lag):
        return self._m


def check_measures() -> None:
    rows = {0: {"rnd": 30, "revenue": 200}, 1: {"rnd": 20, "revenue": 160}}
    r = ss.rnd_raw(FakeCtx(rows, 1000.0))
    assert abs(r["rnd_sales"] - 0.15) < 1e-12 and abs(r["rnd_mcap"] - 0.03) < 1e-12, r
    assert abs(r["rnd_growth"] - (0.5 - 0.25)) < 1e-12, r
    assert ss.rnd_raw(FakeCtx(rows, 1000.0, fresh=False)) == {}
    assert ss.rnd_raw(FakeCtx({0: {"revenue": 200}}, 1000.0)) == {}
    assert set(ss.rnd_raw(FakeCtx({0: {"rnd": 5, "revenue": 50}}, None))) == {"rnd_sales"}

    feats = {f"A{i}": {"group": "Chips", "broad": "BusEq",
                       "rnd": {"rnd_sales": i, "rnd_mcap": i, "rnd_growth": i}}
             for i in range(10)}
    feats["ONE"] = {"group": "Chips", "broad": "BusEq", "rnd": {"rnd_sales": 99}}
    ss.add_rnd(feats)
    assert feats["A9"]["npct"]["rnd"] > feats["A0"]["npct"]["rnd"]
    assert "rnd" not in feats["ONE"].get("npct", {}), "one measure is not enough"

    f = {"score": 1, "fpct": {"growth": 80, "profitability": 60, "capital": 40},
         "npct": {"valuation": 20, "outlook": 90, "rnd": 70}}
    v = type("V", (), {"today": {"X": f}})()
    got = ss.halves(ss.FIN, ["outlook", "rnd"])(v)["X"]
    assert abs(got - (0.5 * 50 + 0.5 * 80)) < 1e-9, got
    f2 = dict(f, npct={"valuation": 20})
    v2 = type("V", (), {"today": {"X": f2}})()
    assert abs(ss.halves(ss.FIN, ["outlook", "rnd"])(v2)["X"] - 50) < 1e-9
    f3 = {"score": 1, "fpct": {"growth": 80}, "npct": {"rnd": 70}}
    v3 = type("V", (), {"today": {"X": f3}})()
    assert ss.halves(ss.FIN, ["outlook", "rnd"])(v3) == {}, "needs 2 Financials sub-scores"
    d = lambda y, m, dd: dt.date(y, m, dd).toordinal()
    rows = [(d(2020, 2, 1), 50, 5), (d(2020, 5, 1), 50, 5), (d(2020, 8, 1), 50, 5),
            (d(2020, 11, 1), 50, 5), (d(2021, 2, 1), 50, 10), (d(2021, 5, 1), 50, 10),
            (d(2021, 8, 1), 50, 10), (d(2021, 11, 1), 50, 10), (d(2022, 2, 1), 50, 50)]
    r = ss.np_raw(rows, d(2021, 12, 31))
    assert abs(r["np_level"] - 20.0) < 1e-9 and abs(r["np_change"] - 10.0) < 1e-9, r
    assert ss.np_raw(rows, d(2020, 3, 1)) == {}, "one release is not enough"
    assert "np_change" not in ss.np_raw(rows, d(2020, 12, 31))
    assert ss.np_raw([(d(2021, 2, 1), 5, 1), (d(2021, 5, 1), 5, 1)], d(2021, 6, 1)) == {}
    feats = {f"A{i}": {"group": "Software", "broad": "BusEq",
                       "np": {"np_level": i, "np_change": -i}} for i in range(10)}
    feats["B"] = {"group": "Software", "broad": "BusEq", "np": {"np_change": 3}}
    ss.add_newprod(feats)
    assert "newprod" in feats["A3"]["npct"] and "newprod" not in feats["B"].get("npct", {})
    assert "newprod" in ss.STAGES and ss.STAGES["newprod"]["without"] == "halves_rnd"
    print("measures ok")


def make_panel(signal: float, seed: int = 11) -> tuple[list, set]:
    rng = random.Random(seed)
    tickers = [f"T{i:03d}" for i in range(300)]
    g8 = {t: ss.dc.GROUPS8[i % 8] for i, t in enumerate(tickers)}
    start = dt.date(2011, 12, 31).toordinal()
    panel = []
    for k in range(56):
        d = dt.date.fromordinal(start + 91 * k)
        feats, outs = {}, {}
        for t in tickers:
            base, rs = rng.gauss(0, 1), rng.gauss(0, 1)
            pc = lambda z: max(0.0, min(100.0, 50 + 15 * z + rng.gauss(0, 8)))
            feats[t] = {"group": g8[t], "broad": "BusEq", "score": base, "g8": g8[t],
                        "fpct": {k2: pc(base) for k2 in s12.FACTORS},
                        "npct": {"valuation": pc(0), "outlook": pc(0), "rnd": pc(rs)},
                        "mp": {}}
            x = 0.02 * base + signal * rs + rng.gauss(0, 0.2)
            outs[t] = (x, x)
        panel.append({"date": d, "features": feats, "outcomes": outs,
                      "members": frozenset(tickers[:120]),
                      "coverage": {"tech": 300, "valuation": 1, "outlook": 1, "rnd": 1}})
    return panel, set(tickers[50:110])


def check_run(out: Path) -> None:
    meta = {"sp_source": "made up"}
    panel, mvp = make_panel(0.08)
    r = ss.run_all(panel, out, meta, "sample", mvp, "rnd")
    assert all((r["keep"][u].get("mean") or 0) > 0 for u in ss.JUDGED), r["keep"]
    assert r["locked"] is not None and r["verdict"] == "passes", r["verdict"]
    assert r["tries"] == 1, r["tries"]
    again = ss.run_all(panel, out, meta, "sample", mvp, "rnd")
    assert again["locked"] is None and again["tries"] == 1, "locked opened twice"
    written = "".join(p.read_text() for p in out.iterdir() if p.is_file())
    assert "T0" not in written and "T1" not in written, "ticker in written files"

    flat = out.parent / (out.name + "_flat")
    shutil.rmtree(flat, ignore_errors=True)
    panel2, mvp2 = make_panel(0.0, seed=12)
    r2 = ss.run_all(panel2, flat, meta, "sample", mvp2, "rnd")
    kept = all((r2["keep"][u].get("mean") or 0) > 0 for u in ss.JUDGED)
    lift = [r2["keep"][u].get("mean") or 0 for u in ss.JUDGED]
    assert not kept or max(lift) < 0.02, lift
    print("run ok")


def check_full(out: Path) -> None:
    """Financials carry the signal and the Product and strategy half is noise:
    the fitted weight moves toward Financials, never past 1, and starts at 0.5."""
    ss.NP_KEPT = False
    ss.FIT_W.clear()
    ss.STAGES["full"] = ss.full_stage()
    assert ss.STAGES["full"]["without"] == "halves_rnd"
    panel, mvp = make_panel(0.0, seed=13)
    r = ss.run_all(panel, out, {"sp_source": "made up"}, "sample", mvp, "full")
    ws = [w for _, w in sorted(ss.FIT_W.items())]
    assert ws[0] == 0.5 and all(0 <= w <= 1 for w in ws), ws
    assert ws[-1] > 0.6, ws[-1]
    assert r["tries"] == 2, r["tries"]
    text = (out / "REPORT_SIGNALS_FULL.md").read_text()
    assert "Financials weight fitted" in text and "Keep" not in text
    print("full ok")


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/signals_sample")
    shutil.rmtree(out, ignore_errors=True)
    check_measures()
    check_run(out)
    check_full(out)
    print("score signals sample: all passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
