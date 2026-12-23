"""Offline check of the large-company bars free check
(scripts/grades_large_check.py) on made-up data: bars come from index
members in development quarters only, a planted signal shows a positive rank
order inside the members, and the locked quarters are never graded.

    python tests/grades_large_sample.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import grades_large_check as glc    # noqa: E402
import score_12m as s12             # noqa: E402
import score_grades_sample as gs    # noqa: E402


def main() -> int:
    panel, mvp = gs.make_panel(1.0)
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    bars = glc.fit_large(panel, dev)
    # Locked fin_gross values are +50: bars from development only stay near zero.
    assert max(bars["fin_gross"]["all"]) < 10, bars["fin_gross"]["all"]
    # Members only: 100 members x 4 groups -> 25 per group per quarter.
    assert "Chips" in bars["fin_gross"], list(bars["fin_gross"])
    r = glc.run(panel, dev, bars, set(), mvp)
    rc = s12.summ(r["rank_corr"])
    assert rc["mean"] > 0.1, rc
    r2 = glc.run(panel, dev, bars, {"strat"}, mvp)
    assert len(r2["rank_corr"]) == len(dev)
    try:
        glc.run(panel, list(range(len(panel))), bars, set(), mvp)
    except AssertionError:
        pass
    else:
        raise AssertionError("locked quarters were graded")
    print(f"large-company bars: development only, planted rank order {rc['mean']:+.2f}, "
          "locked quarters refused: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
