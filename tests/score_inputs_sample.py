"""Offline check of round two of the 12-month score test
(scripts/score_inputs.py) on made-up data: no network, no secrets, no real
company data.

Checks that remaining performance obligations reach the EDGAR rows, the
valuation and Business outlook measures on hand-made filings
(momentum against a hand calculation, booked sales before days of inventory,
stale filings dropped), the group-then-broad percentile fallback, that a
planted valuation signal shows up in the valuation diagnostic and the
five-sub-score candidates while outlook (no signal) stays near zero, that the
finalist is a round-two candidate, that its locked quarters open only once,
that the try log counts only real candidates, that no ticker reaches the
written test files, and that the named-company rows are tech-peer
percentiles with Low confidence when a sub-score is missing.

    python tests/score_inputs_sample.py OUT_DIR
"""
from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import company_check as cc      # noqa: E402
import score_inputs as si       # noqa: E402

GROUPS = ["Computers", "Electronic Equipment", "Business Services", "Retail", "Banking",
          "Measuring and Control Equipment"]
PER_GROUP = 60


def qend(y: int, q: int) -> int:
    m = 3 * q
    d = (dt.date(y, m + 1, 1) if m < 12 else dt.date(y + 1, 1, 1)) - dt.timedelta(days=1)
    return d.toordinal()


class FakeCtx:
    """Just enough of company_measures.Ctx for the raw measures."""

    def __init__(self, rows, arq, mcap, fresh=True):
        self._rows, self.arq, self._m, self.fresh = rows, arq, mcap, fresh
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
    asof = dt.date(2026, 12, 1).toordinal()
    # Nine quarters, Q4 2024 back to Q4 2022: revenue 100 for the four
    # oldest, then growth of 10, 10, 10, 10 and 30 percent a year.
    revs = {(2022, 4): 100, (2023, 1): 100, (2023, 2): 100, (2023, 3): 100,
            (2023, 4): 110, (2024, 1): 110, (2024, 2): 110, (2024, 3): 110}
    arq = [(qend(y, q), 0, v, None) for (y, q), v in revs.items()]
    arq.append((qend(2024, 4), 0, 143.0, None))          # 143 / 110 = +30%
    mo = si.momentum_raw(arq, qend(2024, 4) + 60)
    assert mo is not None and abs(mo - 20.0) < 1e-9, mo   # 30 - mean(10, 10, 10, 10)
    assert si.momentum_raw(arq, qend(2024, 4) + 400) is None      # stale
    assert si.momentum_raw(arq[1:], qend(2024, 4) + 60) is None   # a quarter short

    rows = {0: {"netinc": 50, "fcf": 40, "revenue": 200, "debt": 100, "cashneq": 300,
                "rpo": 150, "inventory": 30, "cor": 100},
            1: {"revenue": 160, "rpo": 100, "inventory": 20, "cor": 100}}
    c = FakeCtx(rows, [], 1000.0)
    v = si.valuation_raw(c)
    assert abs(v["earnings_yield"] - 0.05) < 1e-12 and abs(v["fcf_yield"] - 0.04) < 1e-12
    assert abs(v["sales_to_ev"] - 200 / 800) < 1e-12, v
    o = si.outlook_raw(c, asof)
    assert abs(o["booked"] - (50.0 - 25.0)) < 1e-9 and "inventory" not in o, o
    rows[0].pop("rpo")
    o = si.outlook_raw(FakeCtx(rows, [], 1000.0), asof)
    assert "booked" not in o and abs(o["inventory"] + 50.0) < 1e-9, o   # days up 50%
    assert si.valuation_raw(FakeCtx(rows, [], 1000.0, fresh=False)) == {}
    assert si.valuation_raw(FakeCtx(rows, [], None)) == {}

    # Percentiles: a detailed group of 3 falls back to its broad group.
    feats = {f"A{i}": {"group": "Big", "broad": "B1", "val": {"fcf_yield": i}}
             for i in range(10)}
    feats.update({f"S{i}": {"group": "Tiny", "broad": "B1", "val": {"fcf_yield": 100 + i}}
                  for i in range(3)})
    p = si.group_pcts(feats, "val", ["fcf_yield"])
    assert p["A9"]["fcf_yield"] > p["A0"]["fcf_yield"]
    assert p["S2"]["fcf_yield"] > 95, p["S2"]        # top of the 13 in broad group B1


def check_rpo() -> None:
    """install_rpo: remaining performance obligations reach the EDGAR rows."""
    si.install_rpo()

    def fact(start, end, filed, val, accn, form="10-Q"):
        f = {"end": end, "filed": filed, "val": val, "accn": accn, "form": form}
        if start:
            f["start"] = start
        return f
    raw = {"us-gaap": {
        "Revenues": {"units": {"USD": [
            fact("2025-07-01", "2025-09-30", "2025-11-05", 100.0, "a1"),
            fact("2025-10-01", "2025-12-31", "2026-02-10", 110.0, "a2", "10-K")]}},
        si.RPO_TAG: {"units": {"USD": [
            fact(None, "2025-09-30", "2025-11-05", 500.0, "a1"),
            fact(None, "2025-12-31", "2026-02-10", 650.0, "a2", "10-K")]}}}}
    art, _, _ = si.ef.company_rows(raw, None)
    got = {dt.date.fromordinal(c).isoformat(): v.get("rpo") for c, _, v in art}
    assert got == {"2025-09-30": 500.0, "2025-12-31": 650.0}, got
    row = si.cm.FRow({k: x for k, x in art[-1][2].items() if k in si.cm.FIX})
    assert row.get("rpo") == 650.0, row.get("rpo")


def make_panel(seed: int = 7) -> tuple[list, set]:
    rng = random.Random(seed)
    tickers = [f"ZZ{i:04d}" for i in range(len(GROUPS) * PER_GROUP)]
    dates = cc.quarter_ends(dt.date(2011, 12, 31), dt.date(2025, 9, 30))
    panel = []
    for d in dates:
        features, outcomes = {}, {}
        for n, t in enumerate(tickers):
            sig = rng.random()
            f = {"group": GROUPS[n % len(GROUPS)], "broad": "Other",
                 "score": rng.choice([-1.0, 0.0, 1.0]),
                 "fpct": {"growth": 100 * rng.random(), "profitability": 100 * rng.random(),
                          "capital": 100 * rng.random()},
                 "mom": rng.random(),
                 "npct": {"valuation": 100 * min(1, max(0, sig + rng.gauss(0, 0.1)))},
                 "mp": {}}
            if rng.random() < 0.9:
                f["npct"]["outlook"] = 100 * rng.random()
            features[t] = f
            rel = 0.10 * (sig - 0.5) + rng.gauss(0, 0.15)
            outcomes[t] = (rel, rel)
        q = {"date": d, "features": features, "outcomes": outcomes,
             "members": frozenset(tickers[:150])}
        q["coverage"] = si.coverage(features)
        panel.append(q)
    return panel, set(tickers[::4][:81])


def check_round(out: Path) -> str:
    panel, mvp = make_panel()
    r = si.run_all(panel, out, {"sp_source": "made up"}, "sample", mvp)
    rc = {k: si.s12.summ(r["res"][k]["tech"]["rank_corr"]).get("mean")
          for k in ("current", "equal", "five", "ridge5", "valuation", "outlook")}
    assert rc["valuation"] > 0.15 and rc["five"] > 0.05 and rc["ridge5"] > 0.1, rc
    assert all(abs(rc[k]) < 0.05 for k in ("current", "equal", "outlook")), rc
    assert r["finalist"] in ("five", "ridge5"), r["finalist"]
    assert (r["finalist"], "tech") in r["bh_prior"], r["bh_prior"]
    assert r["locked"] is not None and r["verdict"] == "passes", r["verdict"]
    assert r["tries"] == 2, r["tries"]                      # diagnostics don't count
    assert si.open_locked(out, panel, r["finalist"], mvp) is None
    for m in si.ALL:
        for u, _ in si.s12.UNIVERSES:
            for d, _ in r["res"][m.key][u].get("rank_corr", []):
                assert d < si.s12.LOCK_FROM
    for name in ("REPORT_INPUTS.md", "summary_inputs.csv", "coverage_inputs.csv",
                 "test_log_12m.csv", "locked_log_inputs.csv"):
        assert (out / name).exists(), name
    for p in out.iterdir():
        assert "ZZ0" not in p.read_text(), f"ticker in {p.name}"
    return ", ".join(f"{k} {v:+.3f}" for k, v in rc.items())


def check_named(out: Path) -> None:
    feats = {}
    for i in range(100):
        feats[f"T{i}"] = {"group": "Computers", "broad": "Tech", "base_mp": {},
                          "fpct": {"growth": i, "profitability": i, "capital": i},
                          "npct": {"valuation": i, "outlook": i}, "mp": {"momentum": i}}
    feats["BANK"] = {"group": "Banking", "broad": "Fin", "base_mp": {}, "mp": {},
                     "fpct": {"growth": 99, "profitability": 99, "capital": 99},
                     "npct": {"valuation": 99, "outlook": 99}}
    feats["NEW"] = {"group": "Computers", "broad": "Tech", "base_mp": {}, "mp": {},
                    "fpct": {"profitability": 80, "capital": 80}, "npct": {"valuation": 80}}
    pool, rows = si.named_rows(feats, {"T90", "NEW", "LISTED"}, {"T90"},
                               names=["T90", "NEW", "LISTED", "GONE"])
    assert pool == 101, pool                  # 100 + NEW; the bank is not tech
    by = {r["ticker"]: r for r in rows}
    assert by["T90"]["stock_score"] == "91" and by["T90"]["confidence"] == "Medium", by["T90"]
    assert by["T90"]["on_mvp_list"] == "yes" and by["T90"]["valuation"] == "90"
    assert by["NEW"]["confidence"] == "Low" and "Growth" in by["NEW"]["missing"] \
        and "Business outlook" in by["NEW"]["missing"], by["NEW"]
    assert by["LISTED"]["stock_score"] == "" and "listed" in by["LISTED"]["note"]
    assert by["GONE"]["note"] == "no price on this date"
    p = si.write_private(rows, pool, dt.date(2026, 12, 16), out)
    assert p.exists() and "T90" in p.read_text()


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sample_inputs")
    out.mkdir(parents=True, exist_ok=True)
    check_measures()
    check_rpo()
    summary = check_round(out / "test")
    check_named(out / "named")
    print(f"Round-two score sample: ok ({summary})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
