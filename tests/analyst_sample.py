"""Write a small made-up analyst ratings file for the PR checks.

    python tests/analyst_sample.py OUT_DIR

The numbers are invented, so the ratings block can be built and checked
without Finnhub or Alpha Vantage keys. AAPL has four months and a target,
NVDA has ratings but no target, CRWV has only months with no ratings (so it
links out), and the rest have nothing (they link out too).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DATA = {
    "AAPL": {
        "recs": [
            {"period": "2026-12-01", "strongBuy": 11, "buy": 21, "hold": 14, "sell": 2, "strongSell": 1},
            {"period": "2026-11-01", "strongBuy": 10, "buy": 21, "hold": 15, "sell": 2, "strongSell": 1},
            {"period": "2026-10-01", "strongBuy": 10, "buy": 20, "hold": 16, "sell": 3, "strongSell": 1},
            {"period": "2026-09-01", "strongBuy": 9, "buy": 20, "hold": 17, "sell": 3, "strongSell": 1},
        ],
        "target": {"value": 301.5, "date": "2026-12-20"},
    },
    "NVDA": {
        "recs": [
            {"period": "2026-11-01", "strongBuy": 24, "buy": 38, "hold": 6, "sell": 1, "strongSell": 0},
            {"period": "2026-12-01", "strongBuy": 25, "buy": 39, "hold": 5, "sell": 1, "strongSell": 0},
        ],
    },
    "CRWV": {
        "recs": [{"period": "2026-12-01", "strongBuy": 0, "buy": 0, "hold": 0, "sell": 0, "strongSell": 0}],
    },
}


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    path = out / "analysts_2026-12-21.json"
    path.write_text(json.dumps({"asof": "2026-12-21", "companies": DATA}, indent=1), encoding="utf-8")
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
