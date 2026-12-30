"""Synthetic companies for testing the site pipeline offline (no SEC access).

Builds fake EDGAR-style fundamentals for a few industry groups, scores them
with the Basic method (scripts/site_scores.py) and writes a company results
CSV for a handful of real tickers, so scripts/build_site.py can run
end to end in PR checks. Every number is made up.

    python tests/site_sample.py OUT_DIR
"""
from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import company_measures as cm   # noqa: E402
import site_scores as ss        # noqa: E402

GROUPS = [("Computers", "3571"), ("Electronic Equipment", "3674"),
          ("Business Services", "7372"), ("Retail", "5331")]
# Real tickers from the MVP list (config/mvp_list.csv), plus two that are not
# on it, which must get no page.
SAMPLE = {"AAPL": ("Apple Inc.", "Nasdaq", "3571"), "NVDA": ("Nvidia", "Nasdaq", "3674"),
          "MSFT": ("Microsoft", "Nasdaq", "7372"), "CRM": ("Salesforce", "NYSE", "7372"),
          "WMT": ("Walmart", "NYSE", "5331"), "TINY": ("Tiny Example Co", "NYSE", "9999"),
          # Unscored states the real run hits: too few peers, and no filings at all.
          "CRWV": ("CoreWeave", "Nasdaq", "9999"), "ALAB": ("Astera Labs", "Nasdaq", "3674")}
NO_FILINGS = {"ALAB"}


def quarter_ends(asof: dt.date, n: int) -> list[dt.date]:
    out, y, q = [], asof.year, (asof.month - 1) // 3
    for _ in range(n):
        q -= 1
        if q < 0:
            q, y = 3, y - 1
        m = 3 * (q + 1)
        out.append((dt.date(y, m % 12 + 1, 1) if m < 12 else dt.date(y + 1, 1, 1))
                   - dt.timedelta(days=1))
    return sorted(out)


def fake_rows(rng: random.Random, asof: dt.date):
    rev = rng.uniform(5e8, 5e10)
    growth = rng.uniform(-0.05, 0.25)
    margin = rng.uniform(0.02, 0.35)
    shares = rng.uniform(1e8, 2e9)
    art, arq = [], []
    for i, q in enumerate(quarter_ends(asof, 20)):
        r = rev * (1 + growth) ** (i / 4) * rng.uniform(0.97, 1.03)
        ni = r * margin * rng.uniform(0.8, 1.2)
        assets = r * rng.uniform(0.8, 2.5)
        equity = assets * rng.uniform(0.2, 0.6)
        v = {"revenue": r, "netinc": ni, "equity": equity, "assets": assets,
             "liabilities": assets - equity, "intangibles": assets * 0.1,
             "debt": assets * 0.2, "debtc": assets * 0.03, "cashneq": assets * 0.1,
             "ebit": ni * 1.3, "ebitda": ni * 1.6, "intexp": ni * 0.05,
             "opinc": ni * 1.25, "gp": r * (margin + 0.3), "cor": r * (0.7 - margin),
             "inventory": r * 0.1, "invcap": assets * 0.2 + equity,
             "ncfo": ni * 1.2, "fcf": ni * rng.uniform(0.6, 1.1), "capex": -ni * 0.3,
             "depamor": ni * 0.3, "ncfdiv": -ni * rng.uniform(0, 0.4),
             "ncfcommon": -ni * rng.uniform(-0.1, 0.4), "sbcomp": ni * 0.05,
             "rnd": r * 0.05, "deferredrev": r * 0.02, "deposits": assets * 0.5,
             "opex": r * 0.2, "sharesbas": shares * (1 - 0.005 * i)}
        filed = (q + dt.timedelta(days=40)).toordinal()
        art.append((q.toordinal(), filed, cm.FRow(v)))
        arq.append((q.toordinal(), filed, r / 4, ni / 3))
    return art, arq


def build(out: Path, asof: dt.date = dt.date(2026, 11, 28)) -> Path:
    rng = random.Random(7)
    ranges = ss.load_sic48()
    data = cm.Data()
    for g, sic in GROUPS:
        for i in range(30):
            key = f"{g[:3].upper()}{i}"
            data.info[key] = ss.info_for(f"{g} example {i}", "NYSE", sic, ranges)
            data.art[key], data.arq[key] = fake_rows(rng, asof)
    for t, (name, ex, sic) in SAMPLE.items():
        data.info[t] = ss.info_for(name, ex, sic, ranges)
        if t not in NO_FILINGS:
            data.art[t], data.arq[t] = fake_rows(rng, asof)
    res = ss.score(data, asof.toordinal())
    wanted = {t: (t, f"{i:010d}") for i, t in enumerate(SAMPLE, 1)}
    header, rows = ss.output_rows(res, asof.toordinal(), wanted)
    path = out / f"company_scores_{asof.isoformat()}.csv"
    cm.write_csv(path, header, rows)
    # Peer inputs for What if (as scripts/site_scores.py writes them).
    import json
    (out / f"peer_inputs_{asof.isoformat()}.json").write_text(
        json.dumps({"asof": asof.isoformat(), "companies": ss.peer_inputs(res, wanted)}), encoding="utf-8")
    return path


if __name__ == "__main__":
    p = build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "raw" / "sample_results")
    print(p)
