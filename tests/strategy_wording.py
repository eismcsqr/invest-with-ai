"""The line under the Product strategy heading, one per case (design approved
Dec 22): a main push; small lines quoted but no main push; business lines but
no recent quote; no business lines found. Runs on made-up data, no network."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sections_view as sv  # noqa: E402

LINE = {"name": "Mac", "share": 7.9, "tag": "New products", "serves": [], "quote": "We brought Touch to Mac.",
        "kind": "release", "filed": "2026-11-02", "url": "https://www.sec.gov/x", "change": "", "before": None,
        "fresh": True}
SEG = {"lines": {"rows": [{"name": "iPhone", "share": 50}]}}
CASES = [
    ("main push", {"segments": SEG, "strategy": {"lines": [LINE], "push": {"name": "Mac", "tag": "New products"}}},
     "Main push: <strong>Mac</strong>"),
    ("small lines", {"segments": SEG, "strategy": {"lines": [LINE], "push": None}},
     "hasn&#x27;t said lately where its biggest business lines are heading"),
    ("no quote", {"segments": SEG, "strategy": {"lines": [dict(LINE, fresh=False)], "push": None}},
     "in its filings from the past six months"),
    ("no lines", {"segments": {}, "strategy": {"lines": [], "push": None}},
     "We couldn&#x27;t find Apple&#x27;s sales split into business lines"),
    ("no data", None, "We couldn&#x27;t find Apple&#x27;s sales split into business lines"),
]
bad = 0
for label, sec, want in CASES:
    html = sv.product_part(sec, "Apple")
    ok = want in html and "couldn&#x27;t match" not in html
    print(("pass" if ok else "FAIL") + f": {label}")
    bad += not ok
sys.exit(1 if bad else 0)
