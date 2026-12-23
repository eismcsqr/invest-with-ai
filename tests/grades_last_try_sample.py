"""Offline check of the last-try dry run (scripts/grades_last_try_check.py)
on made-up data: pick and check windows never overlap, peer cells split each
group into thirds by market value, bars come from the pick window only, a
planted signal qualifies and a reversed one does not, the curve hands out its
fixed shares, any locked quarter is refused, and no ticker reaches the report.

    python tests/grades_last_try_sample.py OUT_DIR
"""
from __future__ import annotations

import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import grades_last_try_check as glt   # noqa: E402
import score_12m as s12               # noqa: E402
import score_grades_sample as gs      # noqa: E402


def panel_with_size(sign: float, seed: int):
    panel, mvp = gs.make_panel(sign, seed=seed)
    rng = random.Random(seed)
    for q in panel:
        for t, f in q["features"].items():
            f["mcap"] = rng.uniform(1, 100)
        glt.add_size(q)
    return [q for q in panel if q["date"] < s12.LOCK_FROM], mvp, panel


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/last_try_sample")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    s12.OUT = out
    dev, mvp, full = panel_with_size(1.0, 5)
    sizes = {f["cell"][1] for f in dev[0]["features"].values()}
    assert sizes == {"small", "mid", "large"}, sizes
    r = glt.run_all(dev, mvp)
    pick = {dev[i]["date"] for i in r["pick"]}
    check = {dev[i]["date"] for i in r["check"]}
    assert not pick & check and max(pick) < min(check), "windows overlap"
    assert (min(check) - max(pick)).days >= 360, "12-month returns overlap"
    rows = {k: ok for k, _, _, _, ok in r["rows"]}
    assert rows["peer_nowords"] and rows["try9"], rows
    assert r["choice"] is not None
    cb = glt.fit_cell_bars(dev, r["pick"])
    assert ("Chips", "large") in cb["fin_gross"], list(cb["fin_gross"])
    # Curve shares inside the tech filers: about 10/20/40/20/10.
    g = glt.curve_grades(dev[-1], set(glt.sgr.MEASURES) - glt.WORDS)
    share = sum(x["letter"] == "B" for x in g.values()) / len(g)
    assert 0.3 < share < 0.5, share
    glt.report(dev, r, {"sp_source": "made up"})
    text = (out / glt.REPORT).read_text()
    assert "T0" not in text and "T1" not in text, "ticker in report"
    try:
        glt.evaluate(full, list(range(len(full))), lambda q: {}, mvp)
    except AssertionError:
        pass
    else:
        raise AssertionError("a locked quarter was read")
    bad, mvp2, _ = panel_with_size(-1.0, 6)
    r2 = glt.run_all(bad, mvp2)
    assert r2["choice"] is None, r2["choice"]
    print("last-try dry run sample: windows apart, peer cells, planted signal qualifies, "
          "reversed fails, locked refused: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
