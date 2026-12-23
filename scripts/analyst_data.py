"""Analyst ratings for the stock pages (design approved by Kshitij, Dec 22).

Pulls, for the companies on the MVP list (config/mvp_list.csv):

- rating counts from Finnhub's free plan (recommendation trends): strong buy,
  buy, hold, sell and strong sell, one row a month, newest first;
- the average analyst price target from Alpha Vantage's free plan (company
  overview, AnalystTargetPrice). The free plan allows 25 calls a day, so each
  run asks for the 25 companies checked longest ago and keeps the rest from
  earlier runs in raw/analysts_cache/targets.json.

Both free plans are for personal, non-commercial use, so the stock pages show
these only on the private site, and only when config/site_flags.json turns
analyst_ratings on. The data stays on the runner: raw/ is never committed.

The keys come from the repo secrets FINNHUB_API_KEY and ALPHAVANTAGE_API_KEY.
With neither set, this step says so and stops without failing. With one set,
it pulls that part only. Keys are never printed: a failed call prints the
source and the error, not the address.

Writes raw/analysts/analysts_<date>.json:
    {"asof": "2026-12-22", "companies": {"AAPL": {
        "recs": [{"period": "2026-12-01", "strongBuy": 14, "buy": 22, "hold": 12,
                  "sell": 2, "strongSell": 0}, ...],
        "target": {"value": 280.5, "date": "2026-12-20"}}}}

    python scripts/analyst_data.py [--av-per-run 25]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MVP_LIST = ROOT / "config" / "mvp_list.csv"
OUT = ROOT / "raw" / "analysts"
CACHE = ROOT / "raw" / "analysts_cache" / "targets.json"

FINNHUB = "https://finnhub.io/api/v1/stock/recommendation"
ALPHA = "https://www.alphavantage.co/query"
KEEP_MONTHS = 4
FINNHUB_GAP = 1.1      # free plan: 60 calls a minute
ALPHA_GAP = 13.0       # free plan: 25 calls a day, and no more than about 5 a minute


def tickers() -> list[str]:
    with MVP_LIST.open(newline="", encoding="utf-8") as f:
        return [r["ticker"].strip() for r in csv.DictReader(f) if r.get("ticker", "").strip()]


RETRY_CODES = {429, 500, 502, 503, 504}


def fetch(base: str, params: dict, source: str, retry_wait: float = 20.0):
    """GET JSON. Returns None on any failure, without printing the key.
    A rate-limit or server error (HTTP 429 or 5xx), a dropped connection or a
    timeout gets one more try after a pause."""
    url = base + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "invest-with-ai site build"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in RETRY_CODES and retry_wait:
            time.sleep(retry_wait)
            return fetch(base, params, source, retry_wait=0)
        print(f"  {source}: HTTP {e.code} for {params.get('symbol', '?')}")
    except (urllib.error.URLError, TimeoutError) as e:
        if retry_wait:
            time.sleep(retry_wait)
            return fetch(base, params, source, retry_wait=0)
        print(f"  {source}: {type(e).__name__} for {params.get('symbol', '?')}")
    except ValueError as e:
        print(f"  {source}: {type(e).__name__} for {params.get('symbol', '?')}")
    return None


def clean_recs(rows) -> list[dict]:
    """Keep well-formed monthly rows, newest first, at most KEEP_MONTHS."""
    out = {}
    for r in rows if isinstance(rows, list) else []:
        try:
            period = dt.date.fromisoformat(str(r["period"])[:10]).isoformat()
            row = {"period": period, **{k: int(r.get(k) or 0)
                   for k in ("strongBuy", "buy", "hold", "sell", "strongSell")}}
        except (KeyError, TypeError, ValueError):
            continue
        if any(v < 0 for k, v in row.items() if k != "period"):
            continue
        if sum(v for k, v in row.items() if k != "period"):
            out[period] = row          # a repeated month keeps the last copy
    return [out[p] for p in sorted(out, reverse=True)[:KEEP_MONTHS]]


def clean_target(raw) -> float | None:
    """Alpha Vantage gives the target as text, "None" or "-" when missing."""
    try:
        v = float(str(raw).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def finnhub_part(syms: list[str], key: str) -> dict[str, list[dict]]:
    got = {}
    for i, s in enumerate(syms):
        if i:
            time.sleep(FINNHUB_GAP)
        data = fetch(FINNHUB, {"symbol": s.replace("-", "."), "token": key}, "Finnhub")
        recs = clean_recs(data)
        if recs:
            got[s] = recs
    print(f"Finnhub rating counts: {len(got)} of {len(syms)} companies")
    return got


def alpha_part(syms: list[str], key: str, per_run: int, today: dt.date) -> dict[str, dict]:
    cache: dict[str, dict] = {}
    if CACHE.exists():
        try:
            cache = json.loads(CACHE.read_text(encoding="utf-8"))
        except ValueError:
            cache = {}
    # Never asked first, then the ones checked longest ago.
    order = sorted(syms, key=lambda s: cache.get(s, {}).get("checked", ""))
    asked = 0
    for s in order[:per_run]:
        if asked:
            time.sleep(ALPHA_GAP)
        asked += 1
        data = fetch(ALPHA, {"function": "OVERVIEW", "symbol": s.replace(".", "-"), "apikey": key},
                     "Alpha Vantage")
        if not isinstance(data, dict):
            print("  Alpha Vantage: no answer; keeping earlier targets")
            break
        if ("Note" in data or "Information" in data) and "Symbol" not in data:
            # Alpha Vantage's own notice (daily limit, key problem). It never holds
            # the key, but scrub anything that looks like one before printing.
            msg = str(data.get("Note") or data.get("Information"))[:200]
            print("  Alpha Vantage said: " + (msg.replace(key, "***") if key else msg))
            break
        if "Error Message" in data:
            print(f"  Alpha Vantage: no overview for {s}")
        cache[s] = {"value": clean_target(data.get("AnalystTargetPrice")), "checked": today.isoformat()}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True), encoding="utf-8")
    out = {s: {"value": c["value"], "date": c["checked"]} for s, c in cache.items()
           if s in syms and c.get("value")}
    print(f"Alpha Vantage targets: asked {asked}, {len(out)} of {len(syms)} companies have one")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--av-per-run", type=int, default=25)
    a = ap.parse_args()
    fk, ak = os.environ.get("FINNHUB_API_KEY", "").strip(), os.environ.get("ALPHAVANTAGE_API_KEY", "").strip()
    if not fk and not ak:
        print("No FINNHUB_API_KEY or ALPHAVANTAGE_API_KEY: skipping analyst ratings.")
        return 0
    today = dt.datetime.now(dt.timezone.utc).date()
    syms = tickers()
    recs = finnhub_part(syms, fk) if fk else {}
    if not fk:
        print("No FINNHUB_API_KEY: no rating counts this run.")
    targets = alpha_part(syms, ak, a.av_per_run, today) if ak else {}
    if not ak:
        print("No ALPHAVANTAGE_API_KEY: no average targets this run.")
    companies = {}
    for s in syms:
        entry = {}
        if s in recs:
            entry["recs"] = recs[s]
        if s in targets:
            entry["target"] = targets[s]
        if entry:
            companies[s] = entry
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"analysts_{today.isoformat()}.json"
    path.write_text(json.dumps({"asof": today.isoformat(), "companies": companies}, indent=1), encoding="utf-8")
    print(f"Wrote {path.relative_to(ROOT)}: {len(companies)} companies")
    return 0


if __name__ == "__main__":
    sys.exit(main())
