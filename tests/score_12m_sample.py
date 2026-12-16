"""Offline check of the 12-month stock score test (scripts/score_12m.py) and
the named-company scores (scripts/named_scores.py) on made-up data: no
network, no secrets, no real company data.

Checks that a fitted method learns only from quarters five or more back and
sits out the warm-up, that development never reads locked quarters, that the
locked period opens only once, that a planted momentum signal shows up (and
the ridge model finds it) while random scores don't, that no ticker reaches
the written test files, and that the named-company score is a tech-peer
percentile with Low confidence when a sub-score is missing.

    python tests/score_12m_sample.py OUT_DIR
"""
from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import company_check as cc      # noqa: E402
import named_scores as ns       # noqa: E402
import score_12m as s12         # noqa: E402

GROUPS = ["Computers", "Electronic Equipment", "Business Services", "Retail", "Banking",
          "Measuring and Control Equipment"]
PER_GROUP = 60


def make_panel(seed: int = 11) -> tuple[list, set]:
    rng = random.Random(seed)
    tickers = [f"ZZ{i:04d}" for i in range(len(GROUPS) * PER_GROUP)]
    dates = cc.quarter_ends(dt.date(2011, 12, 31), dt.date(2025, 9, 30))
    panel = []
    for d in dates:
        features, outcomes = {}, {}
        for n, t in enumerate(tickers):
            sig = rng.random()
            features[t] = {"group": GROUPS[n % len(GROUPS)], "broad": "Other",
                           "score": rng.choice([-1.0, 0.0, 1.0]),
                           "fpct": {"growth": 100 * rng.random(),
                                    "profitability": 100 * rng.random(),
                                    "capital": 100 * rng.random()},
                           "mom": sig - 0.5 + rng.gauss(0, 0.1)}
            rel = 0.10 * (sig - 0.5) + rng.gauss(0, 0.15)
            outcomes[t] = (rel, rel - (0.3 if rng.random() < 0.01 else 0))
        panel.append({"date": d, "features": features, "outcomes": outcomes,
                      "members": frozenset(tickers[:150])})
    return panel, set(tickers[::4][:81])


def check_12m(out: Path) -> str:
    panel, mvp = make_panel()
    seen = {}
    base_past = s12.View.past

    def spy(self):
        p = base_past(self)
        seen.setdefault(self.index, [d for d, _, _ in p])
        return p

    s12.View.past = spy
    try:
        r = s12.run_all(panel, out, {"sp_source": "made up"}, "sample", mvp)
    finally:
        s12.View.past = base_past
    dev = [i for i, q in enumerate(panel) if q["date"] < s12.LOCK_FROM]
    assert len(dev) == 47 and len(panel) == 56, (len(dev), len(panel))
    assert min(seen) == s12.sh.WARMUP, min(seen)
    for i, ds in seen.items():
        if i in dev:
            assert ds[-1] == panel[i - s12.TRAIN_GAP]["date"], (i, ds[-1])
            assert all(d < s12.LOCK_FROM for d in ds)
    for m in s12.BASELINES + s12.CANDIDATES:
        for u, _ in s12.UNIVERSES:
            for d, _ in r["res"][m.key][u].get("rank_corr", []):
                assert d < s12.LOCK_FROM
    rc = {k: s12.summ(r["res"][k]["tech"]["rank_corr"]).get("mean")
          for k in ("current", "none", "equal", "momentum", "ridge")}
    assert rc["momentum"] > 0.1 and rc["ridge"] > 0.1, rc
    assert all(abs(rc[k]) < 0.05 for k in ("current", "none", "equal")), rc
    assert r["finalist"] in ("momentum", "ridge"), r["finalist"]
    assert ("momentum", "tech") in r["bh_pass"], r["bh_pass"]
    assert r["locked"] is not None and r["verdict"] == "passes", r["verdict"]
    assert s12.open_locked(out, panel, r["finalist"], s12.BASELINES + s12.CANDIDATES,
                           mvp) is None
    mvp_n = s12.summ(r["res"]["current"]["mvp"]["n"]).get("mean")
    assert mvp_n == 81, mvp_n
    for name in ("REPORT_12M.md", "summary_12m.csv", "counts_12m.csv", "test_log_12m.csv",
                 "locked_log_12m.csv"):
        assert (out / name).exists(), name
    for p in out.iterdir():
        assert "ZZ0" not in p.read_text(), f"ticker in {p.name}"
    return ", ".join(f"{k} {v:+.3f}" for k, v in rc.items())


def check_named(out: Path) -> None:
    def comp(group, g, p, c, peer=True):
        facs = {}
        for f, x in (("growth", g), ("profitability", p), ("capital", c)):
            facs[f] = ({"reading": None, "measures": 4, "have": 1} if x is None else
                       {"reading": 1, "pct": x, "confidence": "High", "measures": 4, "have": 4})

        class Ctx:
            cur = (0, dt.date(2026, 11, 1).toordinal())
        return {"info": {"group": group, "peer": peer, "ctx": Ctx()}, "factors": facs,
                "score": 1.0}

    C = {f"T{i}": comp("Computers", i, i, i) for i in range(100)}
    C["BANK"] = comp("Banking", 99, 99, 99)
    C["NEW"] = comp("Computers", 80, 80, None)
    res = {"companies": C, "pct": {t: {} for t in C}}
    n, rows = ns.build(res, {"T90": ("T90", "Ninety"), "NEW": ("NEW", "New co"),
                             "GONE": (None, "No filings")}, {"T90"})
    assert n == 101, n                 # 100 + NEW; the bank is not a tech peer
    by = {r["ticker"]: r for r in rows}
    assert by["T90"]["stock_score"] == "91" and by["T90"]["confidence"] == "High", by["T90"]
    assert by["T90"]["on_mvp_list"] == "yes"
    assert by["NEW"]["confidence"] == "Low" and "Capital use" in by["NEW"]["missing"]
    assert by["GONE"]["stock_score"] == "" and by["GONE"]["confidence"] == "Low"
    ns.write(out, dt.date(2026, 12, 16), n, rows)
    assert (out / "named_scores_2026-12-16.md").exists()


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sample_12m")
    out.mkdir(parents=True, exist_ok=True)
    summary = check_12m(out / "test")
    check_named(out / "named")
    print(f"12-month score sample: ok ({summary})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
