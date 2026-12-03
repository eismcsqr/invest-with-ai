"""Offline check of the score-test harness (scripts/score_harness.py) on a
made-up panel: no network, no secrets, no real company data.

Checks that a method never sees the scored quarter's returns or any quarter
less than two back, that fitted methods sit out the warm-up, that development
results never touch the locked quarters, that the locked period opens only
once, that a planted signal shows up and random scores don't, and that no
ticker reaches the written files.

    python tests/score_harness_sample.py OUT_DIR
"""
from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import company_check as cc      # noqa: E402
import score_harness as sh      # noqa: E402

GROUPS = [f"Group {i}" for i in range(6)]
PER_GROUP = 60
MEMBERS = 200


def make_panel(seed: int = 7) -> list:
    rng = random.Random(seed)
    tickers = [f"ZZ{i:04d}" for i in range(len(GROUPS) * PER_GROUP)]
    dates = cc.quarter_ends(dt.date(2011, 12, 31), dt.date(2026, 6, 30))
    panel = []
    for d in dates:
        features, outcomes = {}, {}
        for n, t in enumerate(tickers):
            g = GROUPS[n % len(GROUPS)]
            signal = rng.random()
            score = round(6 * (0.7 * signal + 0.3 * rng.random()) - 3) / 1.0
            features[t] = {"group": g, "broad": "Other", "score": score,
                           "fpct": {"capital": 100 * signal, "growth": 100 * rng.random()},
                           "mpct": {}, "mlevel": {}, "weights": {}}
            rel = 0.03 * (signal - 0.5) + rng.gauss(0, 0.08)
            outcomes[t] = (rel, rel - (0.3 if rng.random() < 0.01 else 0))
        members = frozenset(tickers[:MEMBERS])
        panel.append({"date": d, "features": features, "outcomes": outcomes,
                      "members": members,
                      "counts": {"listed": len(tickers), "tested": len(tickers),
                                 "sp_members": MEMBERS, "sp_scored": MEMBERS,
                                 "left_market": 0, "lookahead": 0}})
    return panel


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sample_harness")
    panel = make_panel()
    seen = {}

    def demo_fit(v: sh.View) -> dict:
        past = v.past()
        seen[v.index] = [d for d, _, _ in past]
        assert all("rel" not in f and not isinstance(f, tuple) for f in v.today.values())
        return {t: f["fpct"]["growth"] for t, f in v.today.items()}

    demo = sh.Method("demo_fit", "Demo fitted method", demo_fit, fitted=True)
    methods = sh.BASELINES + [demo]
    r = sh.run_all(panel, methods, out, {"sp_source": "made up"}, "sample", pub={})

    dev = [i for i, q in enumerate(panel) if q["date"] < sh.LOCK_FROM]
    assert len(dev) == 47 and len(panel) == 59, (len(dev), len(panel))
    # Walk-forward: warm-up skipped, and past ends exactly TRAIN_GAP quarters back.
    assert min(seen) == sh.WARMUP, min(seen)
    for i, ds in seen.items():
        assert ds and ds[-1] == panel[i - sh.TRAIN_GAP]["date"], (i, ds[-1])
        assert all(d < sh.LOCK_FROM for d in ds)
    # Development never reads locked quarters.
    for m in methods:
        for s in r["res"][m.key]["series"].values():
            assert all(d < sh.LOCK_FROM for d, _ in s)
    rc = {m.key: sh.mean_of(r["res"], m.key, "all", "rank_corr") for m in methods}
    assert rc["capital"] > 0.05, rc
    assert abs(rc["none"]) < 0.03 and abs(rc["demo_fit"]) < 0.03, rc
    assert r["repro"]["all"]["reproduced"] is None
    # Locked period opens once.
    assert sh.open_locked(out, panel, "capital", methods) == 0
    assert sh.open_locked(out, panel, "capital", methods) == 1
    # Summaries only.
    for p in out.iterdir():
        text = p.read_text()
        assert "ZZ0" not in text, f"ticker in {p.name}"
    for name in ("HARNESS_REPORT.md", "harness_summary.csv", "harness_paired.csv",
                 "harness_counts.csv", "test_log.csv", "locked_log.csv"):
        assert (out / name).exists(), name
    print(f"score harness sample: ok ({', '.join(f'{k} {v:+.3f}' for k, v in rc.items())})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
