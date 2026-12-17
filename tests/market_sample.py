"""Write a small made-up Analysts and investors file for the PR checks.

    python tests/market_sample.py OUT_DIR

The numbers are invented so the page layout can be checked without FINRA or
SEC access. AAPL has every piece, NVDA has insiders who only sold, CRWV has
no fund holdings (a newer listing), and the rest have nothing, so the page
shows "Not available this week".
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DATA = {
    "AAPL": {
        "short": {"date": "2026-11-28", "shares": 112_400_000, "prev": 104_900_000, "days": 1.9, "pct": 0.8},
        "insiders": {"to": "2026-12-12", "sellers": 3, "buyers": 0, "sold": 48_200_000, "bought": 0, "planned": 2},
        "funds": {"period": "2026-09-30", "shares": 8_900_000_000, "pct": 61.2, "pct_before": 60.4},
    },
    "NVDA": {
        "short": {"date": "2026-11-28", "shares": 260_000_000, "prev": 259_000_000, "days": 1.1, "pct": 1.1},
        "insiders": {"to": "2026-12-12", "sellers": 4, "buyers": 1, "sold": 310_000_000, "bought": 1_200_000,
                     "planned": 4},
        "funds": {"period": "2026-09-30", "shares": 16_100_000_000, "pct": 66.0, "pct_before": 66.2},
    },
    "CRWV": {
        "short": {"date": "2026-11-28", "shares": 41_000_000, "prev": 52_000_000, "days": 2.6, "pct": None},
        "insiders": {"to": "2026-12-12", "sellers": 0, "buyers": 0, "sold": 0, "bought": 0, "planned": 0},
    },
}


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    path = out / "market_2026-12-14.json"
    path.write_text(json.dumps({"asof": "2026-12-14", "companies": DATA}, indent=1), encoding="utf-8")
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
