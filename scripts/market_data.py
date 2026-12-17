"""Analysts and investors data for the stock pages (design approved Dec 17).

Pulls, for the companies on the MVP list (config/mvp_list.csv), from free
public sources that allow non-commercial display with the source named:

- short interest from FINRA's public Query API (consolidated short interest,
  twice a month): shares sold short, the count two weeks before, days to cover;
- insider trades from SEC Form 4 filings in the past 90 days (open-market
  buys, code P, and sales, code S): how many insiders sold and bought, the
  dollar amounts, and how many sellers used a plan set up ahead (10b5-1);
- fund holdings from SEC's quarterly Form 13F data sets: shares held by
  managers of over $100 million, latest quarter and the one before, matched
  to each company by CUSIP (from SEC's fails-to-deliver files, which list
  ticker and CUSIP side by side).

Shares outstanding (for the percentages) come from the cover page of each
company's latest filing (dei EntityCommonStockSharesOutstanding). Where a
company has more than one share class in that figure, or two tickers share a
filer (Alphabet), the page shows share counts instead of a percentage.

Writes raw/market/market_<date>.json. A source that fails leaves its part
out; the page then says "Not available this week". This step never fails the
build. Immutable downloads (Form 4 XML, 13F and fails-to-deliver files) are
kept in raw/market_cache between runs.

    SEC_USER_AGENT="name email" python scripts/market_data.py [--days 90]
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MVP_LIST = ROOT / "config" / "mvp_list.csv"
OUT = ROOT / "raw" / "market"
CACHE = ROOT / "raw" / "market_cache"

FINRA = "https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{name}"
F13_LIST = "https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets"
FTD_LIST = "https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data"

_last = [0.0]


def user_agent() -> str:
    return os.environ.get("SEC_USER_AGENT", "").strip() or "invest-with-ai-data-pull"


def note(msg: str) -> None:
    print(msg, flush=True)


def get(url: str, cache: bool = False, data: bytes | None = None, headers: dict | None = None,
        tries: int = 3, timeout: int = 120) -> bytes | None:
    """GET (or POST with data) at SEC's pace (8 a second), with retries. With
    cache, keeps the body in raw/market_cache (for files that never change)."""
    path = None
    if cache:
        key = hashlib.sha1(url.encode()).hexdigest()
        path = CACHE / key[:2] / f"{key}.gz"
        if path.exists():
            return gzip.decompress(path.read_bytes())
    h = {"User-Agent": user_agent(), "Accept-Encoding": "gzip"}
    h.update(headers or {})
    last = ""
    for attempt in range(tries):
        wait = _last[0] + 0.125 - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(gzip.compress(body))
            return body
        except urllib.error.HTTPError as e:
            snippet = e.read()[:200].decode("utf-8", "replace") if e.fp else ""
            last = f"HTTP {e.code} {snippet}".strip()
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:       # noqa: BLE001 - retried, then reported
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 ** attempt)
    note(f"  could not get {url.split('?')[0]}: {last}")
    return None


def get_json(url: str, **kw):
    body = get(url, **kw)
    if not body:
        return None
    try:
        return json.loads(body)
    except ValueError:
        return None


# ------------------------------------------------------------ shares out --

def shares_outstanding(cik: str) -> float | None:
    """Latest cover-page shares outstanding, or None when it covers more than
    one share class (the percentage would mix classes)."""
    facts = get_json(FACTS.format(cik=cik)) or {}
    rows = (((facts.get("facts") or {}).get("dei") or {}).get("EntityCommonStockSharesOutstanding")
            or {}).get("units", {}).get("shares", [])
    if not rows:
        return None
    end = max(r["end"] for r in rows)
    latest = {r["val"] for r in rows if r["end"] == end}
    by_filing = collections.Counter(r.get("accn") for r in rows if r["end"] == end)
    if max(by_filing.values()) > 1:          # several classes in one filing
        return None
    return float(next(iter(latest))) if len(latest) == 1 else None


# ---------------------------------------------------------------- FINRA --

def short_interest(tickers: list[str], today: dt.date) -> dict[str, dict]:
    start = (today - dt.timedelta(days=75)).isoformat()
    body = {"limit": 5000, "offset": 0,
            "fields": ["symbolCode", "settlementDate", "currentShortPositionQuantity",
                       "previousShortPositionQuantity", "daysToCoverQuantity"],
            "domainFilters": [{"fieldName": "symbolCode", "values": tickers}],
            "dateRangeFilters": [{"fieldName": "settlementDate", "startDate": start,
                                  "endDate": today.isoformat()}]}
    rows = get_json(FINRA, data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json", "Accept": "application/json"})
    if not isinstance(rows, list):
        note("FINRA short interest: no data (see the message above).")
        return {}
    latest: dict[str, dict] = {}
    for r in rows:
        t = r.get("symbolCode")
        if t in tickers and (t not in latest or r["settlementDate"] > latest[t]["settlementDate"]):
            latest[t] = r
    out = {}
    for t, r in latest.items():
        cur = r.get("currentShortPositionQuantity")
        if not cur:
            continue
        out[t] = {"date": r["settlementDate"], "shares": float(cur),
                  "prev": float(r["previousShortPositionQuantity"]) if r.get("previousShortPositionQuantity") else None,
                  "days": float(r["daysToCoverQuantity"]) if r.get("daysToCoverQuantity") is not None else None}
    note(f"FINRA short interest: {len(out)} of {len(tickers)} companies")
    return out


# --------------------------------------------------------------- Form 4 --

def _v(el, path: str) -> str:
    x = el.find(path)
    return (x.text or "").strip() if x is not None and x.text else ""


def form4s(cik: str, since: dt.date) -> list[str]:
    sub = get_json(SUBMISSIONS.format(cik=cik)) or {}
    rec = (sub.get("filings") or {}).get("recent") or {}
    urls = []
    for form, filed, acc, doc in zip(rec.get("form", []), rec.get("filingDate", []),
                                     rec.get("accessionNumber", []), rec.get("primaryDocument", [])):
        if form != "4" or filed < since.isoformat() or not doc.endswith(".xml"):
            continue
        name = doc.split("/")[-1]       # the raw XML, not the xslF345X0x rendering
        urls.append(ARCHIVE.format(cik=int(cik), acc=acc.replace("-", ""), name=name))
    return urls


def insiders(cik: str, today: dt.date, days: int) -> dict | None:
    since = today - dt.timedelta(days=days)
    urls = form4s(cik, since)
    sellers, buyers, planned = set(), set(), set()
    sold = bought = 0.0
    last = ""
    for url in urls:
        body = get(url, cache=True)
        if not body:
            continue
        try:
            doc = ET.fromstring(body)
        except ET.ParseError:
            continue
        if _v(doc, "issuer/issuerCik").lstrip("0") != cik.lstrip("0"):
            continue
        owner = _v(doc, "reportingOwner/reportingOwnerId/rptOwnerCik") or url
        plan = _v(doc, "aff10b5One").lower() in ("1", "true")
        for tx in doc.findall("nonDerivativeTable/nonDerivativeTransaction"):
            code = _v(tx, "transactionCoding/transactionCode")
            if code not in ("P", "S"):
                continue
            day = _v(tx, "transactionDate/value")[:10]
            if day and day < since.isoformat():
                continue
            try:
                amount = float(_v(tx, "transactionAmounts/transactionShares/value") or 0) * \
                    float(_v(tx, "transactionAmounts/transactionPricePerShare/value") or 0)
            except ValueError:
                amount = 0.0
            if code == "S":
                sellers.add(owner)
                sold += amount
                if plan:
                    planned.add(owner)
            else:
                buyers.add(owner)
                bought += amount
            last = max(last, day)
    return {"to": today.isoformat(), "sellers": len(sellers), "buyers": len(buyers),
            "sold": round(sold), "bought": round(bought), "planned": len(planned), "filings": len(urls)}


# ------------------------------------------------------------------ 13F --

def links(page: str, pattern: str) -> list[str]:
    body = get(page)
    if not body:
        return []
    found = re.findall(r'href="([^"]*' + pattern + r')"', body.decode("utf-8", "replace"))
    return sorted({("https://www.sec.gov" + h) if h.startswith("/") else h for h in found})


def cusips(tickers: set[str]) -> dict[str, str]:
    """ticker -> 9-character CUSIP, from the latest fails-to-deliver files."""
    files = links(FTD_LIST, r"cnsfails\d{6}[ab]\.zip")
    files.sort(key=lambda u: re.search(r"cnsfails(\d{6}[ab])", u).group(1), reverse=True)
    out: dict[str, str] = {}
    for url in files[:6]:
        body = get(url, cache=True)
        if not body:
            continue
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            for name in z.namelist():
                with z.open(name) as f:
                    for line in io.TextIOWrapper(f, encoding="latin-1"):
                        bits = line.rstrip("\n").split("|")
                        if len(bits) >= 3 and bits[2] in tickers and bits[2] not in out and len(bits[1]) == 9:
                            out[bits[2]] = bits[1]
        if len(out) == len(tickers):
            break
    note(f"CUSIPs from fails-to-deliver files: {len(out)} of {len(tickers)}")
    return out


def holdings(url: str, want: set[str]) -> tuple[str, dict[str, float]] | None:
    """(period, CUSIP -> shares held) from one 13F data set: original 13F-HR
    filings for the quarter most of them report, shares only (no options)."""
    body = get(url, cache=True, timeout=600)
    if not body:
        return None
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names = {n.split("/")[-1].upper(): n for n in z.namelist()}
        with z.open(names["SUBMISSION.TSV"]) as f:
            subs = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t"))
        hr = [s for s in subs if s.get("SUBMISSIONTYPE") == "13F-HR"]
        if not hr:
            return None
        period = collections.Counter(s["PERIODOFREPORT"] for s in hr).most_common(1)[0][0]
        keep = {s["ACCESSION_NUMBER"] for s in hr if s["PERIODOFREPORT"] == period}
        held: dict[str, float] = collections.defaultdict(float)
        with z.open(names["INFOTABLE.TSV"]) as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t"):
                c = (r.get("CUSIP") or "").upper()
                if c in want and r["ACCESSION_NUMBER"] in keep and r.get("SSHPRNAMTTYPE") == "SH" \
                        and not (r.get("PUTCALL") or "").strip():
                    try:
                        held[c] += float(r["SSHPRNAMT"])
                    except (TypeError, ValueError):
                        pass
    try:
        iso = dt.datetime.strptime(period, "%d-%b-%Y").date().isoformat()
    except ValueError:
        iso = period
    return iso, dict(held)


def funds(cusip: dict[str, str]) -> dict[str, dict]:
    files = links(F13_LIST, r"_form13f\.zip")

    def start(u: str) -> dt.date:
        m = re.search(r"(\d{2}[a-z]{3}\d{4})-\d{2}[a-z]{3}\d{4}_form13f\.zip", u, re.I)
        return dt.datetime.strptime(m.group(1), "%d%b%Y").date() if m else dt.date.min

    files.sort(key=start, reverse=True)
    if len(files) < 1:
        note("13F data sets: none listed.")
        return {}
    want = set(cusip.values())
    now = holdings(files[0], want)
    before = holdings(files[1], want) if len(files) > 1 else None
    if not now:
        note("13F data sets: could not read the latest one.")
        return {}
    out = {}
    for t, c in cusip.items():
        if c in now[1]:
            out[t] = {"period": now[0], "shares": now[1][c],
                      "shares_before": (before[1].get(c) if before else None),
                      "period_before": before[0] if before else None}
    note(f"13F holdings ({now[0]}): {len(out)} companies")
    return out


# ----------------------------------------------------------------- main --

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    today = dt.datetime.now(dt.timezone.utc).date()
    with MVP_LIST.open(newline="", encoding="utf-8") as f:
        mvp = [r for r in csv.DictReader(f) if r.get("ticker")]
    tickers = [r["ticker"] for r in mvp]
    shared = {c for c, n in collections.Counter(r["cik"] for r in mvp).items() if n > 1}

    companies: dict[str, dict] = {t: {} for t in tickers}
    out_shares: dict[str, float | None] = {}
    for r in mvp:
        try:
            out_shares[r["ticker"]] = None if r["cik"] in shared else shares_outstanding(r["cik"])
        except Exception as e:       # noqa: BLE001
            note(f"  shares outstanding {r['ticker']}: {e}")
            out_shares[r["ticker"]] = None

    def pct(n, t):
        s = out_shares.get(t)
        if not n or not s:
            return None
        p = n / s * 100
        return round(p, 2) if p <= 100 else None

    try:
        for t, s in short_interest(tickers, today).items():
            s["pct"] = pct(s["shares"], t)
            companies[t]["short"] = s
    except Exception as e:           # noqa: BLE001
        note(f"FINRA short interest failed: {e}")

    done_ciks: dict[str, dict] = {}
    n_ins = 0
    for r in mvp:
        try:
            if r["cik"] not in done_ciks:
                done_ciks[r["cik"]] = insiders(r["cik"], today, a.days)
            if done_ciks[r["cik"]] is not None:
                companies[r["ticker"]]["insiders"] = done_ciks[r["cik"]]
                n_ins += 1
        except Exception as e:       # noqa: BLE001
            note(f"  Form 4 {r['ticker']}: {e}")
    note(f"Form 4 insider trades: {n_ins} of {len(tickers)} companies")

    try:
        for t, f in funds(cusips(set(tickers))).items():
            f["pct"] = pct(f["shares"], t)
            f["pct_before"] = pct(f["shares_before"], t)
            companies[t]["funds"] = f
    except Exception as e:           # noqa: BLE001
        note(f"13F fund holdings failed: {e}")

    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"market_{today.isoformat()}.json"
    companies = {t: v for t, v in companies.items() if v}
    path.write_text(json.dumps({"asof": today.isoformat(), "companies": companies}, indent=1),
                    encoding="utf-8")
    counts = {k: sum(k in v for v in companies.values()) for k in ("short", "insiders", "funds")}
    line = (f"Analysts and investors data: short interest {counts['short']}, insiders "
            f"{counts['insiders']}, fund holdings {counts['funds']} of {len(tickers)} companies -> {path.name}")
    note(f"::notice::{line}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:           # noqa: BLE001 - never stop the build
        print(f"::warning::Analysts and investors data step failed: {e}")
        sys.exit(0)
