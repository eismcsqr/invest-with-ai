"""Basic company scores for the public site, from SEC EDGAR only.

Basic launches without Sharadar (its personal licence is non-commercial), so
everything here comes from SEC's free data:

- the company list: SEC's ticker file (NYSE, Nasdaq and Cboe listings), one
  company per SEC number (CIK);
- each company's detailed group: its SIC code (SEC submissions API) mapped to
  French's 48 groups (config/sic48_groups.csv, from his Siccodes48 file);
  the broad group from the same SIC code (company_measures.broad_group);
- fundamentals: SEC's companyfacts bulk file, or its per-company API when the
  bulk file is refused (scripts/edgar_fundamentals.py).

Scores use the Basic method (growth, profitability and capital use; peers
sized by revenue; no price measures), the same as scripts/basic_score_check.py
on the claude/basic-score-check branch. Peer ranks use every listed US filer;
the output keeps only the MVP list (config/mvp_list.csv: tech companies in the
S&P 500 and Nasdaq-100), which are the pages on the site. A company on the
list with no SEC number there is matched by ticker in SEC's ticker file.

Writes raw/company_results/company_scores_<date>.csv, which stays on the
runner: the repository is public and per-company results are not committed.
The site build (scripts/build_site.py) reads it on the same runner.

    python scripts/site_scores.py [--asof YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from array import array
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import company_measures as cm      # noqa: E402
import edgar_fundamentals as ef    # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW_EDGAR = ROOT / "raw" / "edgar"
RESULTS = ROOT / "raw" / "company_results"
MVP_LIST = ROOT / "config" / "mvp_list.csv"
SIC48 = ROOT / "config" / "sic48_groups.csv"

TICKERS_EXCHANGE = "https://www.sec.gov/files/company_tickers_exchange.json"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
EXCHANGES = {"nyse", "nasdaq", "cboe"}
SIC_REFRESH_DAYS = 90          # cached SIC codes older than this are read again
SKIP_SIC = {"6770"}            # blank-check companies (SPACs): no operations to compare
OTHER_GROUP = "Almost Nothing"  # French's name for SIC codes in none of the 48 groups

# ------------------------------------------------------------ Basic method --

PRICE_MEASURES = {"earn_growth", "payout_yield", "fcf_yield", "results_move",
                  "insider_buying", "inst_change"}
BASIC_FACTORS = ["growth", "profitability", "capital"]
BASIC_OUT_OF_SCORE = {"balance", "surprise", "owner"}
PRICE_COLUMNS = ["market_value_musd", "earnings_yield", "price_to_tangible_book"]


def m_fcf_margin(c, lag):
    f, r = c.v(lag, "fcf"), c.v(lag, "revenue")
    return None if f is None or not r or r <= 0 else f / r


FCF_MARGIN = cm.M("fcf_margin", "capital", "Free cash flow ÷ revenue", m_fcf_margin,
                  where=cm.std)


def revenue_size(self, lag):
    return self.v(lag, "revenue")


class basic_mode:
    """Basic measures, revenue sizing and no price data for the length of a
    run. Companies count as listed when they are in SEC's ticker file, so the
    price check in company_measures.run is bypassed."""

    def __enter__(self):
        self.saved = (list(cm.MEASURES), cm.Ctx.mcap, cm.results_moves,
                      cm.close_on, set(cm.OUT_OF_SCORE))
        full = self.saved[0]
        cm.MEASURES[:] = [m for m in full if m.key not in PRICE_MEASURES
                          and m.factor in BASIC_FACTORS] + [FCF_MARGIN]
        cm.Ctx.mcap = revenue_size
        cm.results_moves = lambda *a, **k: {}
        cm.close_on = lambda data, t, day: (day, 1.0) if t in data.info else None
        cm.OUT_OF_SCORE.clear()
        cm.OUT_OF_SCORE.update(BASIC_OUT_OF_SCORE)
        return self

    def __exit__(self, *exc):
        measures, mcap, moves, close_on, out = self.saved
        cm.MEASURES[:] = measures
        cm.Ctx.mcap, cm.results_moves, cm.close_on = mcap, moves, close_on
        cm.OUT_OF_SCORE.clear()
        cm.OUT_OF_SCORE.update(out)
        return False


# --------------------------------------------------------------- SEC reads --

def user_agent() -> str:
    return os.environ.get("SEC_USER_AGENT", "").strip() or ef.USER_AGENT


def get_json(url: str, tries: int = 4):
    last = ""
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": user_agent()})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code == 404:
                break
        except Exception as e:       # noqa: BLE001 - retried, then reported
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 ** attempt)
    raise RuntimeError(f"{url}: {last}")


def listed_companies() -> dict[str, list[tuple[str, str, str]]]:
    """{cik: [(ticker, name, exchange)]} for NYSE, Nasdaq and Cboe listings,
    in SEC's order (largest first)."""
    raw = get_json(TICKERS_EXCHANGE)
    ix = {f: i for i, f in enumerate(raw["fields"])}
    out: dict[str, list] = {}
    for row in raw["data"]:
        ex = (row[ix["exchange"]] or "").strip()
        if ex.lower() not in EXCHANGES:
            continue
        cik = str(row[ix["cik"]]).zfill(10)
        out.setdefault(cik, []).append((row[ix["ticker"]].upper(), row[ix["name"]], ex))
    return out


def sic_codes(ciks: list[str], cache: Path = RAW_EDGAR / "sic.csv",
              per_second: float = 8.0, workers: int = 6) -> dict[str, str]:
    """{cik: SIC code} from SEC's submissions API, cached on the runner."""
    today = dt.date.today()
    have: dict[str, tuple[str, str]] = {}
    if cache.exists():
        with cache.open(newline="") as f:
            for r in csv.DictReader(f):
                have[r["cik"]] = (r["sic"], r["read"])
    want = [c for c in ciks if c not in have or
            (today - dt.date.fromisoformat(have[c][1])).days > SIC_REFRESH_DAYS]
    lock, nxt = threading.Lock(), [time.time()]

    def one(cik):
        with lock:
            wait = nxt[0] - time.time()
            nxt[0] = max(nxt[0], time.time()) + 1 / per_second
        if wait > 0:
            time.sleep(wait)
        try:
            return cik, str(get_json(SUBMISSIONS.format(cik=cik)).get("sic") or "")
        except RuntimeError:
            return cik, None

    failed = 0
    with ThreadPoolExecutor(workers) as ex:
        for cik, sic in ex.map(one, want):
            if sic is None:
                failed += 1
                continue
            have[cik] = (sic, today.isoformat())
    cache.parent.mkdir(parents=True, exist_ok=True)
    with cache.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cik", "sic", "read"])
        for c, (s, d) in sorted(have.items()):
            w.writerow([c, s, d])
    print(f"SIC codes: {len(want):,} read from SEC ({failed:,} failed), "
          f"{len(ciks) - len(want):,} from the cache")
    return {c: have[c][0] for c in ciks if c in have}


def facts_source(ciks: list[str]) -> Path:
    """The bulk companyfacts file, or a folder of per-company files."""
    zp = RAW_EDGAR / "companyfacts.zip"
    if zp.exists():
        return zp
    if os.environ.get("SEC_USER_AGENT", "").strip():
        try:
            ef.download(ef.FACTS_ZIP, zp)
            print(f"companyfacts.zip: {zp.stat().st_size / 1e9:,.2f} GB")
            return zp
        except RuntimeError as e:
            print(f"{e}; fetching each company from SEC's API instead")
            zp.unlink(missing_ok=True)
    folder = RAW_EDGAR / "facts"
    print(f"SEC API: {ef.fetch_each(ciks, folder)}")
    return folder


# ------------------------------------------------------------------ groups --

def load_sic48(path: Path = SIC48) -> list[tuple[int, int, str]]:
    with path.open(newline="") as f:
        return [(int(r["sic_from"]), int(r["sic_to"]), r["detailed_group"])
                for r in csv.DictReader(f)]


def detailed_group(sic: str, ranges) -> str:
    try:
        code = int(float(sic))
    except (TypeError, ValueError):
        return "(none)"
    for a, b, name in ranges:
        if a <= code <= b:
            return name
    return OTHER_GROUP


def info_for(name: str, exchange: str, sic: str, ranges) -> dict:
    group = detailed_group(sic, ranges)
    version = ("bank" if group == "Banking" else
               "insurer" if group == "Insurance" else "standard")
    return {"group": group, "broad": cm.broad_group(sic), "version": version,
            "category": "common stock", "name": name, "exchange": exchange}


def load_mvp_list(path: Path = MVP_LIST) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def fill_ciks(rows: list[dict], listed: dict[str, list[tuple[str, str, str]]]) -> list[str]:
    """Give list rows with a blank SEC number the one SEC's ticker file has for
    their ticker. Returns the tickers it could not match."""
    by_ticker = {t: cik for cik, entries in listed.items() for t, _, _ in entries}
    unmatched = []
    for r in rows:
        if not r.get("cik"):
            r["cik"] = by_ticker.get(r["ticker"].upper(), "")
            if not r["cik"]:
                unmatched.append(r["ticker"])
    return unmatched


# ---------------------------------------------------------------- scoring --

def add_company(data: cm.Data, key: str, info: dict, facts: dict, since: int) -> bool:
    art, arq, _ = ef.company_rows(facts, None)
    art = [(c, f, cm.FRow({k: x for k, x in v.items() if k in cm.FIX}))
           for c, f, v in art if c >= since]
    if not art:
        return False
    data.info[key] = info
    data.art[key] = art
    data.arq[key] = [r for r in arq if r[0] >= since]
    return True


def score(data: cm.Data, asof: int) -> dict:
    with basic_mode():
        return cm.run(data, asof, set())


def output_rows(res: dict, asof: int, wanted: dict[str, str]) -> tuple[list, list]:
    """company_rows for the companies in `wanted` ({row ticker: data key}),
    plus the columns the company card reads."""
    with basic_mode():
        header, rows = cm.company_rows(res)
    by_key = {r[0]: r for r in rows}
    peers = Counter(u["group"] for u in res["universe"].values() if u["peer"])
    header += ["peers_in_group", "latest_filing", "asof", "cik"]
    out = []
    for ticker, (key, cik) in sorted(wanted.items()):
        r = by_key.get(key)
        if r is None:
            continue
        u = res["companies"][key]["info"]
        ctx = u["ctx"]
        latest = dt.date.fromordinal(ctx.cur[1]).isoformat() if ctx.cur else ""
        row = [ticker] + r[1:]
        for col in PRICE_COLUMNS:     # revenue stands in for market value here
            row[header.index(col)] = ""
        out.append(row + [peers.get(u["group"], 0), latest,
                          dt.date.fromordinal(asof).isoformat(), cik])
    return header, out


def peer_inputs(res: dict, wanted: dict[str, str]) -> dict:
    """For What if: what the growth factor and the company score need to be
    worked out again with a changed revenue growth. Per MVP ticker, the
    sorted peer values of revenue growth and of its change (the same pools,
    and the broad-group fallback, that company_measures.run used), the other
    growth measures' percentiles, every factor's reading and weight, and
    which factors count. Public SEC numbers only."""
    vals = res["vals"]
    universe = res["universe"]
    out = {}
    with basic_mode():
        scored_keys = {m.key for m in cm.MEASURES if m.factor == "growth" and m.scored}
        out_of_score = set(cm.OUT_OF_SCORE)
    pools: dict = {}
    for key in ("rev_growth", "rev_accel"):
        grp, brd = defaultdict(list), defaultdict(list)
        for t, (lvl, _chg) in vals.get(key, {}).items():
            u = universe[t]
            if u["peer"]:
                grp[u["group"]].append(lvl)
                brd[u["broad"]].append(lvl)
        for d in (grp, brd):
            for k in d:
                d[k].sort()
        pools[key] = (grp, brd)
    for ticker, (key, _cik) in wanted.items():
        c = res["companies"].get(key)
        if not c:
            continue
        u = universe[key]
        entry = {"group": u["group"], "broad": u["broad"], "weights": c["weights"],
                 "factors": {f: c["factors"][f].get("reading") for f in cm.FACTORS},
                 "counts": [f for f in cm.FACTORS if c["factors"][f].get("reading") is not None
                            and f not in out_of_score],
                 "score": c["score"], "growth": {}}
        for mkey, info in res["pct"].get(key, {}).items():
            if mkey in scored_keys and info.get("pct") is not None:
                entry["growth"][mkey] = {"value": info["value"], "pct": info["pct"]}
        for mkey in ("rev_growth", "rev_accel"):
            grp, brd = pools[mkey]
            peers = grp.get(u["group"], [])
            if len(peers) < cm.MIN_PEERS:
                peers = brd.get(u["broad"], [])
            entry[mkey + "_peers"] = list(peers)
        out[ticker] = entry
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", help="run date (default: today, UTC)")
    ap.add_argument("--out", type=Path, default=RESULTS)
    a = ap.parse_args()
    today = (dt.date.fromisoformat(a.asof) if a.asof
             else dt.datetime.now(dt.timezone.utc).date())
    asof = today.toordinal()
    since = asof - 366 * cm.HISTORY_YEARS
    t0 = time.time()

    listed = listed_companies()
    sp = load_mvp_list()
    unmatched = fill_ciks(sp, listed)
    if unmatched:
        print(f"not in SEC's ticker file: {', '.join(unmatched)}")
    sp = [r for r in sp if r["cik"]]
    for r in sp:                    # members SEC lists under another exchange label
        listed.setdefault(r["cik"], [(r["ticker"], r["name"], "")])
    ciks = sorted(listed)
    print(f"SEC ticker file: {len(ciks):,} listed companies")
    sic = sic_codes(ciks)
    ranges = load_sic48()

    data = cm.Data()
    key_of: dict[str, str] = {}     # cik -> data key (its first ticker)
    skipped = Counter()
    for cik, facts in ef.iter_companies(facts_source(ciks), set(ciks)):
        s = sic.get(cik, "")
        if s in SKIP_SIC:
            skipped["blank check"] += 1
            continue
        ticker, name, exchange = listed[cik][0]
        if add_company(data, ticker, info_for(name, exchange, s, ranges), facts, since):
            key_of[cik] = ticker
        else:
            skipped["no recent filings"] += 1
    print(f"fundamentals: {len(data.info):,} companies ({dict(skipped)}) "
          f"in {time.time() - t0:,.0f}s")

    res = score(data, asof)
    wanted = {r["ticker"]: (key_of[r["cik"]], r["cik"]) for r in sp if r["cik"] in key_of}
    header, rows = output_rows(res, asof, wanted)
    missing = sorted(r["ticker"] for r in sp if r["ticker"] not in wanted)
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"company_scores_{today.isoformat()}.csv"
    cm.write_csv(path, header, rows)
    pin = peer_inputs(res, wanted)
    (a.out / f"peer_inputs_{today.isoformat()}.json").write_text(
        json.dumps({"asof": today.isoformat(), "companies": pin}), encoding="utf-8")
    scored = sum(1 for r in rows if r[header.index("score")])
    print(f"{len(rows)} MVP list rows ({scored} scored) -> {path}")
    if missing:
        print(f"no EDGAR fundamentals for {len(missing)}: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
