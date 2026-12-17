"""Offline check of the free score design check (scripts/score_design_check.py)
on made-up data: no network, no secrets, no real company data.

Checks the eight tech peer groups (the MVP list wins, then the hand lists,
then SEC codes; non-tech codes map to nothing), that the peer-group override
restores data.info exactly, that "the 81 as they were" is S&P 500 members on
the date inside the eight groups, that a planted signal shows in both outcomes
and every universe, that a locked quarter is refused, and that no ticker
reaches the written files.

    python tests/score_design_check_sample.py OUT_DIR
"""
from __future__ import annotations

import copy
import datetime as dt
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import score_12m as s12             # noqa: E402
import score_design_check as dc     # noqa: E402


def check_groups() -> None:
    mvpg = dc.mvp_groups()
    assert mvpg.get("AVGO") == "Chips" and mvpg.get("META") == "Internet platforms", mvpg.get("META")
    cases = [("AVGO", "3674", "Chips"), ("XCHIP", "3674", "Chips"),
             ("XSOFT", "7372", "Software"), ("XITS", "7373", "IT services"),
             ("XNET", "3576", "Networking"), ("XHW", "3572", "Hardware and storage"),
             ("XPART", "3678", "Electronic parts"), ("XMEAS", "3826", "Electronic parts"),
             ("PINS", "7370", "Internet platforms"), ("ONTO", "3827", "Chip equipment"),
             ("XBANK", "6021", None), ("XRET", "5961", None), ("XBAD", "", None)]
    for t, sic, want in cases:
        got = dc.group8(t, sic, mvpg)
        assert got == want, (t, sic, got, want)
    print("groups ok")


def check_override() -> None:
    info = {"PINS": {"group": "Business Services", "broad": "BusEq"},
            "AMZN": {"group": "Retail", "broad": "Shops"},
            "XCHIP": {"group": "Electronic Equipment", "broad": "BusEq"},
            "XBANK": {"group": "Banking", "broad": "Money"}}
    before = copy.deepcopy(info)
    g8 = {"PINS": "Internet platforms", "AMZN": "Internet platforms", "XCHIP": "Chips"}
    with dc.Override(info, g8):
        assert info["AMZN"] == {"group": "Internet platforms", "broad": "BusEq"}
        assert info["XCHIP"]["group"] == "Chips" and info["XCHIP"]["broad"] == "BusEq"
        assert info["XBANK"] == before["XBANK"]
    assert info == before, info
    try:
        with dc.Override(info, g8):
            raise RuntimeError
    except RuntimeError:
        pass
    assert info == before
    print("override ok")


def make_panel(n_q: int, start: dt.date, seed: int = 3):
    rng = random.Random(seed)
    groups = dc.GROUPS8 + [None, None]
    tickers = [f"T{i:03d}" for i in range(400)]
    g8 = {t: groups[i % len(groups)] for i, t in enumerate(tickers)}
    panel = []
    for k in range(n_q):
        d = dt.date.fromordinal(start.toordinal() + 91 * k)
        feats, outs = {}, {}
        for t in tickers:
            sig = rng.gauss(0, 1)
            pcts = {f: max(0.0, min(100.0, 50 + 15 * sig + rng.gauss(0, 10)))
                    for f in s12.FACTORS}
            feats[t] = {"group": "X", "broad": "Y", "score": 50 + 10 * sig, "fpct": pcts,
                        "npct": {"valuation": 50 + 10 * sig, "outlook": rng.uniform(0, 100)},
                        "g8": g8[t]}
            x = 0.05 * sig + rng.gauss(0, 0.2)
            outs[t] = (x, x + rng.gauss(0, 0.05))
        members = frozenset(t for t in tickers[:150])
        panel.append({"date": d, "features": feats, "outcomes": outs, "members": members})
    return panel, set(tickers[200:240])


def check_run(out: Path) -> None:
    start = dt.date(2012, 3, 31)
    fr, mvp = make_panel(12, start)
    ei, _ = make_panel(12, start, seed=4)
    q = ei[0]
    pit = dc.universe(q, "pit", mvp)
    assert pit == {t for t in q["members"] if q["features"][t]["g8"]}, "pit universe"
    assert all(q["features"][t]["g8"] for t in dc.universe(q, "tech8", mvp))
    sizes = [dc.group_sizes(x) for x in ei]
    meta = {"sp_source": "made up", "quarters": 12, "first": fr[0]["date"], "last": fr[-1]["date"]}
    text = dc.run_all(fr, ei, sizes, meta, out, mvp)
    fres = dc.evaluate(ei, dc.METHODS, mvp)
    for m in dc.METHODS:
        for o, _ in dc.OUTCOMES:
            for u, _ in dc.UNIVERSES:
                s = s12.summ(fres[m.key][o][u].get("rank_corr", []))
                assert s.get("mean", 0) > 0.1, (m.key, o, u, s)
    written = text + (out / "summary_design_check.csv").read_text()
    assert "T0" not in written and "T1" not in written, "ticker in written files"
    locked = make_panel(1, s12.LOCK_FROM)[0]
    try:
        dc.run_all(locked, locked, sizes[:1], meta, out / "locked", mvp)
    except AssertionError as e:
        assert "locked" in str(e)
    else:
        raise AssertionError("a locked quarter was accepted")
    print("run ok")


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/designcheck")
    check_groups()
    check_override()
    check_run(out)
    print("score design check sample: all passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
