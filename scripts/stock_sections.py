"""The stock page's Business outlook, Product strategy and Financials, from
free SEC EDGAR data only (strategy doc, Page content tab, approved Dec 16).

For each company on the MVP list (config/mvp_list.csv):

- Financials: revenue, operating income, free cash flow (operating cash flow
  minus capital spending), net cash or debt and diluted shares, from SEC's
  company facts (XBRL). Annual bars for every fiscal year SEC holds (Max,
  back to about 2009), the last 5 of them plus the last 12 months (5 years,
  the default), and the last 8 quarters. Filings carry no fourth quarter:
  it is the year minus the first nine months, and a 10-Q's cash flow is year
  to date, so each quarter is the difference from the one before. Restated
  figures use the newest filing.
- Business outlook: sales momentum (growth in the latest quarter over the
  same quarter a year before, minus the average of that growth over the four
  quarters before), plus booked sales ahead (remaining performance
  obligations) or, for companies that don't report them, days of inventory.
  Business lines and where it sells come from the segment tables in the
  latest 10-Q or 10-K (its XBRL instance).
- Product strategy: for each business line, a sentence quoted word for word
  from the latest earnings release (8-K exhibit 99.1), 10-Q or 10-K, with a
  direction tag from a fixed list that the quote's own words back, who the
  line serves, and how it compares with last year's 10-K. Picked by rules,
  not a language model: nothing here writes a claim of its own.

Writes raw/sections/sections_<date>.json (stays on the runner, like the
other per-company results) and raw/sections/text/, the filing text each
quote came from, for the checks in tests/sections_check.py.

    python scripts/stock_sections.py [--tickers AAPL,MSFT] [--asof YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import html
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MVP_LIST = ROOT / "config" / "mvp_list.csv"
OUT = ROOT / "raw" / "sections"
CACHE = ROOT / "raw" / "sections_cache"
FACTS_ZIP = ROOT / "raw" / "edgar" / "companyfacts.zip"
FACTS_DIR = ROOT / "raw" / "edgar" / "facts"

FACTS_API = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{name}"
INDEX = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/index.json"

FRESH_DAYS = 200          # no number or quote older than this shows
MAX_FROM_YEAR = 2009      # Max: every fiscal year SEC's XBRL data holds
PERIODIC = {"10-K", "10-K/A", "10-KT", "10-Q", "10-Q/A", "20-F", "40-F"}

# Bands (strategy doc, Business outlook).
MOMENTUM_PTS = 3.0
BOOKED_PTS = 5.0
INVENTORY_PCT = 15.0
BOOKED_REVIEW_PTS = 30.0  # bigger jumps go to a person before they show
QUARTER_JUMP = 0.50       # a quarter more than 50% off the one before: to a person

TAGS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
                "SalesRevenueGoodsNet", "SalesRevenueServicesNet"],
    "opinc": ["OperatingIncomeLoss"],
    "ncfo": ["NetCashProvidedByUsedInOperatingActivities",
             "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsForCapitalImprovements"],
    "cor": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"],
    "shares": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "sti": ["ShortTermInvestments", "MarketableSecuritiesCurrent",
            "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
    "ltdebt": ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"],
    "ltdebt_nc": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"],
    "ltdebt_c": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"],
    "cp": ["CommercialPaper"],
    "stb": ["ShortTermBorrowings"],
    "inventory": ["InventoryNet"],
    "rpo": ["RevenueRemainingPerformanceObligation"],
}
REVENUE_TAGS = set(TAGS["revenue"])

# Product strategy: the fixed list of direction tags, each with the words in
# the quote that back it (checked again by tests/sections_check.py).
DIRECTIONS = [
    ("Pulling back", r"\b(discontinu\w*|wind(?:ing)? down|exit(?:ed|ing)?|divest\w*|deprioritiz\w*)\b"),
    ("More capacity", r"\b(capacity|data ?cent(?:er|re)s?|datacenters?|supply|manufacturing footprint|"
                      r"fabs?|build(?:ing)? out|infrastructure investments?)\b"),
    ("New pricing", r"\b(pricing|prices?|subscriptions?|consumption|per[- ](?:seat|user)|monetiz\w*)\b"),
    ("New customers or markets", r"\b(new (?:customers|markets|geographies|regions|verticals|segments)|"
                                 r"expand\w* (?:into|our reach|to new)|international expansion|"
                                 r"reach(?:ing)? (?:new|more) (?:customers|players|users))\b"),
    ("New products", r"\b(introduc\w*|launch\w*|new (?:products?|features?|models?|devices?|services?|"
                     r"capabilities|platforms?|offerings?)|next[- ]generation|unveil\w*|"
                     r"released?|rolled out|roll(?:ing)? out)\b"),
]
SAME_COURSE = "Same course"
DIRECTION_RE = {name: re.compile(rx, re.I) for name, rx in DIRECTIONS}

CUSTOMERS = [   # words in the filing -> who the line serves
    ("consumers", r"\b(consumers?|individuals|households|people around the world)\b"),
    ("businesses", r"\b(enterprises?|businesses|organizations|corporations|commercial customers)\b"),
    ("small businesses", r"\b(small and (?:medium|mid)[- ]sized businesses|SMBs?|small businesses)\b"),
    ("developers", r"\b(developers?)\b"),
    ("governments", r"\b(governments?|public sector|federal agencies)\b"),
    ("schools", r"\b(education(?:al)? (?:institutions|customers)|students|schools)\b"),
    ("players", r"\b(gamers?|players)\b"),
    ("advertisers", r"\b(advertisers?)\b"),
    ("cloud and data center operators", r"\b(hyperscal\w*|cloud service providers?|data center operators?)\b"),
    ("carmakers", r"\b(automakers?|automotive (?:customers|manufacturers|OEMs))\b"),
    ("device makers", r"\b(OEMs?|original equipment manufacturers?|device makers?|PC makers?)\b"),
    ("telecom carriers", r"\b(carriers|telecommunications (?:providers|operators)|service providers)\b"),
    ("healthcare providers", r"\b(hospitals|healthcare providers?|health systems)\b"),
    ("banks and insurers", r"\b(financial institutions|banks|insurers)\b"),
    ("retailers", r"\b(retailers|merchants)\b"),
]
CUSTOMER_RE = [(w, re.compile(rx, re.I)) for w, rx in CUSTOMERS]

GENERIC_LINES = {"product", "products", "service", "services", "other", "all other", "corporate",
                 "products and services", "product and service", "license", "licenses",
                 "maintenance", "support", "subscription", "subscriptions", "subscription and support",
                 "professional services", "hardware", "software", "systems", "technology",
                 "goods", "subscription and circulation", "advertising", "royalty", "royalties",
                 "license and subscription", "services and other", "other revenue", "total"}
NEVER_LINES = {"other", "all other", "corporate", "total", "other revenue", "services and other",
               "products and services", "product and service", "product", "service"}
DROP_MEMBERS = re.compile(r"eliminat|intersegment|inter-segment|reconcil|corporate|unallocated|"
                          r"operating segments|total|consolidat", re.I)
COUNTRIES = {"US": "United States", "CN": "China", "JP": "Japan", "GB": "United Kingdom",
             "IE": "Ireland", "TW": "Taiwan", "KR": "South Korea", "DE": "Germany", "IN": "India",
             "SG": "Singapore", "CA": "Canada", "NL": "Netherlands", "FR": "France", "IL": "Israel",
             "HK": "Hong Kong", "MX": "Mexico", "BR": "Brazil", "MY": "Malaysia"}
GEO = re.compile(r"\b(americas?|europe\w*|emea|asia|pacific|apac|japan|china|united states|u\.s\.|"
                 r"north america|latin america|international|rest of|other countries|domestic|foreign|"
                 r"middle east|africa|india|taiwan|korea|germany|ireland|singapore|canada|mexico|brazil)\b", re.I)
# Sentences about how revenue is booked or reported, not where a line is
# headed ("revenue is recognized ratably...", "we present revenue on a
# disaggregated basis..."): never a line's quote.
ACCOUNTING = re.compile(r"\b(recogni[sz]\w*|performance obligations?|disaggregat\w*|classified (as|within)|"
                        r"consists? (primarily )?of|comprised (primarily )?of|comprises|divided into|for reporting purposes|"
                        r"consolidated financial statements|as a percentage of|purchase orders?|arrangements|includes? revenue|net revenue includes|"
                        r"(derived|generated) (primarily )?from|reportable segments?|we report|allocat\w*|standalone selling|"
                        r"gross (loss|margin) percentage|receivables?|ha(s|ve) been included|units sold|"
                        r"formerly|invoic\w*|deferred revenue|billings|amortization|true sales|"
                        r"(is|are|will be|has been|have been) (now )?reported|counted as|served as|gains and losses|"
                        r"interest and other income|financing solutions|reportable|hedg\w*|organized into|leases?|"
                        r"cost of [\w ]{0,30}revenue|do(es)? not qualify|sold separately|we provide financing|"
                        r"(costs?|expenses?) (primarily )?(include|consist|are)|payroll|commissions?|"
                        r"general and administrative|compensation|depreciation|fulfillment costs|"
                        r"sales and marketing|research and development|in the (period|quarter|year) (incurred|earned)|"
                        r"revenues? includes?|segment (also )?(operates|includes)|operates? primarily in|"
                        r"primarily (to )?customers in)\b", re.I)
PUSH_MIN_SHARE = 10   # percent of revenue a line needs to be called the main push
HEDGE = re.compile(r"\b(could|might|may|risks?|uncertain\w*|adversely|forward-looking|cannot|"
                   r"compet\w*|lawsuit|litigation|we believe that our|no assurance|seasonal\w*)\b", re.I)


# ------------------------------------------------------------- SEC access --

_lock = threading.Lock()
_last = [0.0]


def user_agent() -> str:
    return os.environ.get("SEC_USER_AGENT", "").strip() or "invest-with-ai-data-pull"


def fetch(url: str, tries: int = 4) -> bytes | None:
    """GET with SEC's rate limit (8 a second), retries and a disk cache.
    None when the address doesn't exist."""
    key = hashlib.sha1(url.encode()).hexdigest()
    path = CACHE / key[:2] / f"{key}.gz"
    if path.exists():
        return gzip.decompress(path.read_bytes())
    last = ""
    for attempt in range(tries):
        with _lock:
            wait = _last[0] + 0.125 - time.time()
            if wait > 0:
                time.sleep(wait)
            _last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": user_agent(),
                                                   "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(gzip.compress(body))
            return body
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code == 404:
                return None
        except Exception as e:       # noqa: BLE001 - retried, then reported
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 ** attempt)
    raise RuntimeError(f"{url}: {last}")


def fetch_json(url: str):
    body = fetch(url)
    return json.loads(body) if body else None


def company_facts(cik: str) -> dict:
    """{taxonomy: {tag: ...}} for one company: the bulk file or folder the
    company scores step left on the runner, else SEC's API."""
    if FACTS_DIR.is_dir():
        p = FACTS_DIR / f"CIK{cik}.json.gz"
        if p.exists():
            return json.loads(gzip.decompress(p.read_bytes())).get("facts", {})
    if FACTS_ZIP.exists():
        import zipfile
        with zipfile.ZipFile(FACTS_ZIP) as zf:
            try:
                with zf.open(f"CIK{cik}.json") as f:
                    return json.load(f).get("facts", {})
            except KeyError:
                pass
    raw = fetch_json(FACTS_API.format(cik=cik))
    return (raw or {}).get("facts", {})


# ------------------------------------------------------------- financials --

def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def entries(facts: dict, tag: str, unit: str):
    for tax in ("us-gaap", "ifrs-full"):
        node = facts.get(tax, {}).get(tag)
        if node:
            return node.get("units", {}).get(unit, [])
    return []


def durations(facts: dict, field: str, unit: str = "USD", how: str = "first") -> dict:
    """{(start, end): value} over a field's tags, newest filing first for
    each period; across tags the first tag with a value (or the largest,
    for revenue, since companies report total revenue under different tags)."""
    per_tag = []
    for tag in TAGS[field]:
        best: dict[tuple, tuple] = {}
        for e in entries(facts, tag, unit):
            if "start" not in e or e.get("form") not in PERIODIC:
                continue
            k = (d(e["start"]), d(e["end"]))
            if k not in best or e["filed"] >= best[k][1]:
                best[k] = (float(e["val"]), e["filed"])
        per_tag.append({k: v for k, (v, _) in best.items()})
    out: dict[tuple, float] = {}
    for m in per_tag:
        for k, v in m.items():
            if k not in out:
                out[k] = v
            elif how == "max":
                out[k] = max(out[k], v)
    return out


def instants(facts: dict, field: str, unit: str = "USD") -> dict:
    out: dict[dt.date, float] = {}
    for tag in TAGS[field]:
        best: dict[dt.date, tuple] = {}
        for e in entries(facts, tag, unit):
            if "start" in e or e.get("form") not in PERIODIC:
                continue
            k = d(e["end"])
            if k not in best or e["filed"] >= best[k][1]:
                best[k] = (float(e["val"]), e["filed"])
        for k, (v, _) in best.items():
            out.setdefault(k, v)
    return out


def days(a: dt.date, b: dt.date) -> int:
    return (b - a).days


def annual(durs: dict) -> dict:
    """{end: value} for fiscal years (50 to 54 weeks)."""
    return {e: v for (s, e), v in durs.items() if 350 <= days(s, e) <= 380}


def quarterly(durs: dict) -> dict:
    """{end: value} for single quarters: reported ones, plus the differences
    between year-to-date stretches that share a start (a fourth quarter is
    the year minus nine months)."""
    out: dict[dt.date, float] = {}
    for (s, e), v in durs.items():
        if 80 <= days(s, e) <= 100:
            out[e] = v
    by_start: dict[dt.date, list] = defaultdict(list)
    for (s, e), v in durs.items():
        if days(s, e) <= 380:
            by_start[s].append((e, v))
    for s, rows in by_start.items():
        rows.sort()
        for (e0, v0), (e1, v1) in zip(rows, rows[1:]):
            if 80 <= days(e0, e1) <= 100 and not any(abs(days(e1, k)) <= 5 for k in out):
                out[e1] = v1 - v0
    return out


def fy_label(end: dt.date) -> int:
    """Fiscal year by its end date; a year that ends in the first days of
    January (52-53 week years) belongs to the year before."""
    return end.year - 1 if end.month == 1 and end.day <= 10 else end.year


def last_run(q: dict, n: int) -> list[tuple[dt.date, float]]:
    """The latest n quarters, stopping at a gap."""
    ends = sorted(q, reverse=True)
    run = []
    for e in ends:
        if run and not 75 <= days(e, run[-1][0]) <= 105:
            break
        run.append((e, q[e]))
        if len(run) == n:
            break
    return run[::-1]


def year_before(q: dict, end: dt.date) -> float | None:
    for e, v in q.items():
        if 350 <= days(e, end) <= 380:
            return v
    return None


def growth(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b <= 0:
        return None
    return (a / b - 1) * 100


def split_adjust(rows: list[list]) -> list[list]:
    """Diluted shares over the years, adjusted for stock splits: older
    filings keep pre-split counts, so a jump of a common split ratio between
    two years scales the earlier years."""
    rows = [r[:] for r in rows]
    for i in range(len(rows) - 1, 0, -1):
        a, b = rows[i - 1][1], rows[i][1]
        if not a or not b:
            continue
        r = b / a
        for k in (2, 3, 4, 5, 7, 8, 10, 15, 20, 25, 40):
            if abs(r / k - 1) < 0.08:
                for j in range(i):
                    rows[j][1] *= k
                break
            if abs(r * k - 1) < 0.08:
                for j in range(i):
                    rows[j][1] /= k
                break
    return rows


def financials(facts: dict, today: dt.date) -> dict:
    rev = durations(facts, "revenue", how="max")
    opi = durations(facts, "opinc")
    cfo = durations(facts, "ncfo")
    cap = durations(facts, "capex")
    ry, oy, cy, ky = annual(rev), annual(opi), annual(cfo), annual(cap)
    rq, oq, cq, kq = quarterly(rev), quarterly(opi), quarterly(cfo), quarterly(cap)
    has_capex = bool(cap)

    def fcf(cfo_v, cap_v):
        if cfo_v is None:
            return None
        if cap_v is None:
            return None if has_capex else cfo_v
        return cfo_v - cap_v

    years = []
    for e in sorted(ry):
        if e.year < MAX_FROM_YEAR:
            continue
        years.append({"end": e.isoformat(), "fy": fy_label(e), "revenue": ry[e],
                      "opinc": oy.get(e), "fcf": fcf(cy.get(e), ky.get(e))})
    run = last_run(rq, 8)
    quarters = []
    for e, v in run:
        quarters.append({"end": e.isoformat(), "revenue": v, "opinc": oq.get(e),
                         "fcf": fcf(cq.get(e), kq.get(e)),
                         "revenue_yoy": growth(v, year_before(rq, e))})
    ttm = None
    four = last_run(rq, 4)
    if len(four) == 4 and years and d(years[-1]["end"]) < four[-1][0]:
        ends = [e for e, _ in four]

        def tsum(q):
            vals = [q.get(e) for e in ends]
            return None if any(x is None for x in vals) else sum(vals)
        cfo_t, cap_t = tsum(cq), tsum(kq)
        ttm = {"end": ends[-1].isoformat(), "revenue": tsum(rq), "opinc": tsum(oq),
               "fcf": fcf(cfo_t, cap_t)}

    # Net cash or debt at each of the last 8 quarter ends.
    cash, sti = instants(facts, "cash"), instants(facts, "sti")
    debt_parts = {k: instants(facts, k) for k in ("ltdebt", "ltdebt_nc", "ltdebt_c", "cp", "stb")}
    net = []
    for e, _ in run:
        c = cash.get(e)
        if c is None:
            continue
        lt = debt_parts["ltdebt"].get(e)
        if lt is None:
            lt = (debt_parts["ltdebt_nc"].get(e) or 0) + (debt_parts["ltdebt_c"].get(e) or 0)
        debt = lt + (debt_parts["cp"].get(e) or 0) + (debt_parts["stb"].get(e) or 0)
        net.append({"end": e.isoformat(), "net_cash": c + (sti.get(e) or 0) - debt})

    sh = annual(durations(facts, "shares", unit="shares"))
    shares = split_adjust([[e.isoformat(), v] for e, v in sorted(sh.items())
                           if e.year >= MAX_FROM_YEAR])

    latest_end = max([d(y["end"]) for y in years] + [e for e, _ in run], default=None)
    review = []
    for a, b in zip(quarters, quarters[1:]):
        if a["revenue"] and b["revenue"] and abs(b["revenue"] / a["revenue"] - 1) > QUARTER_JUMP:
            review.append(f"revenue {a['end']} to {b['end']}")
    return {"years": years, "ttm": ttm, "quarters": quarters, "net_cash": net,
            "shares": [{"end": e, "shares": v} for e, v in shares],
            "latest_end": latest_end.isoformat() if latest_end else "",
            "fresh": bool(latest_end and days(latest_end, today) <= FRESH_DAYS + 90),
            "review": review}


# ----------------------------------------------------------- outlook --

def outlook(facts: dict, fin: dict, today: dt.date) -> dict:
    rq = quarterly(durations(facts, "revenue", how="max"))
    run = last_run(rq, 9)
    out = {"momentum": None, "booked": None, "inventory": None, "reading": None,
           "word": "", "confidence": "", "held": []}
    if len(run) == 9:
        g = [growth(v, year_before(rq, e)) for e, v in run[4:]]
        if None not in g:
            pace = sum(g[:4]) / 4
            diff = g[4] - pace
            band = 1 if diff >= MOMENTUM_PTS else -1 if diff <= -MOMENTUM_PTS else 0
            out["momentum"] = {"latest": round(g[4], 1), "pace": round(pace, 1),
                               "diff": round(diff, 1), "band": band, "end": run[-1][0].isoformat()}
    latest_q = run[-1][0] if run else None

    rpo = instants(facts, "rpo")
    if rpo and latest_q:
        now = max(rpo)
        if days(now, today) <= FRESH_DAYS:
            then = next((e for e in rpo if 350 <= days(e, now) <= 380), None)
            ttm_now = sum(v for e, v in last_run({e: v for e, v in rq.items() if e <= now}, 4)) \
                if len(last_run({e: v for e, v in rq.items() if e <= now}, 4)) == 4 else None
            back = {e: v for e, v in rq.items() if then and e <= then}
            ttm_then = sum(v for e, v in last_run(back, 4)) if then and len(last_run(back, 4)) == 4 else None
            rg, bg = growth(ttm_now, ttm_then), growth(rpo[now], rpo.get(then) if then else None)
            if rg is not None and bg is not None:
                diff = bg - rg
                band = 1 if diff >= BOOKED_PTS else -1 if diff <= -BOOKED_PTS else 0
                b = {"value": rpo[now], "growth": round(bg, 1), "revenue_growth": round(rg, 1),
                     "diff": round(diff, 1), "band": band, "end": now.isoformat()}
                if diff > BOOKED_REVIEW_PTS:
                    b["review"] = True
                    out["held"].append(f"booked sales {bg:+.0f}% vs revenue {rg:+.0f}%")
                out["booked"] = b
    if out["booked"] is None:
        inv = instants(facts, "inventory")
        cor = quarterly(durations(facts, "cor"))
        if inv and cor:
            now = max(inv)
            then = next((e for e in inv if 350 <= days(e, now) <= 380), None)
            if then and now in cor and then in cor and cor[now] > 0 and cor[then] > 0 \
                    and days(now, today) <= FRESH_DAYS:
                dn, dthen = inv[now] / cor[now] * 91, inv[then] / cor[then] * 91
                ch = (dn / dthen - 1) * 100 if dthen > 0 else None
                if ch is not None:
                    band = 1 if ch <= -INVENTORY_PCT else -1 if ch >= INVENTORY_PCT else 0
                    out["inventory"] = {"days": round(dn), "days_before": round(dthen),
                                        "change": round(ch, 1), "band": band, "end": now.isoformat()}
    m = out["momentum"]
    second = out["booked"] if out["booked"] and not out["booked"].get("review") else out["inventory"]
    if m and (not latest_q or days(latest_q, today) > FRESH_DAYS):
        m = None
        out["momentum"] = None
    if m:
        if second:
            total = m["band"] + second["band"]
            out["confidence"] = "Medium"
            out["agree"] = m["band"] == second["band"]
        else:
            total = m["band"]
            out["confidence"] = "Low"
        out["reading"] = 1 if total > 0 else -1 if total < 0 else 0
        out["word"] = {1: "Improving", 0: "Steady", -1: "Weakening"}[out["reading"]]
    return out


# ------------------------------------------------------------- filings --

def filings(cik: str) -> list[dict]:
    sub = fetch_json(SUBMISSIONS.format(cik=cik)) or {}
    r = sub.get("filings", {}).get("recent", {})
    keys = ["form", "filingDate", "accessionNumber", "primaryDocument", "reportDate", "items"]
    rows = [dict(zip(keys, vals)) for vals in zip(*(r.get(k, []) for k in keys))]
    return rows


def doc_url(cik: str, acc: str, name: str) -> str:
    return ARCHIVE.format(cik=int(cik), acc=acc.replace("-", ""), name=name)


def filing_files(cik: str, acc: str) -> list[str]:
    idx = fetch_json(INDEX.format(cik=int(cik), acc=acc.replace("-", ""))) or {}
    return [i["name"] for i in idx.get("directory", {}).get("item", [])]


# --------------------------------------------------------- segment tables --

def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def camel_words(name: str) -> str:
    name = re.sub(r"Member$", "", name)
    return re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name).strip()


def member_labels(lab_xml: bytes | None) -> dict[str, str]:
    """{element id: label} from a filing's label linkbase."""
    if not lab_xml:
        return {}
    try:
        root = ET.fromstring(lab_xml)
    except ET.ParseError:
        return {}
    XL = "{http://www.w3.org/1999/xlink}"
    locs, labels, arcs = {}, {}, []
    for el in root.iter():
        t = local(el.tag)
        if t == "loc":
            locs[el.get(XL + "label")] = (el.get(XL + "href") or "").split("#")[-1]
        elif t == "label":
            role = el.get(XL + "role") or ""
            if role.endswith("/label") or role.endswith("/terseLabel"):
                labels.setdefault(el.get(XL + "label"), {})[role.rsplit("/", 1)[-1]] = (el.text or "").strip()
        elif t == "labelArc":
            arcs.append((el.get(XL + "from"), el.get(XL + "to")))
    out = {}
    for f, t in arcs:
        if f in locs and t in labels:
            lb = labels[t]
            text = lb.get("terseLabel") or lb.get("label") or ""
            out[locs[f]] = re.sub(r"\s*\[Member\]$", "", text).strip()
    return out


KEEP_CAPS = {"XBOX", "DRAM", "NAND", "NOR", "EMEA", "APAC", "APJ", "PSG", "AMG", "ISG", "AWS", "AI",
             "PCB", "US", "U.S.", "UK", "SAAS", "IT"}


def clean_name(name: str) -> str:
    """A member's name as a person would write it: no footnote marks
    ("United States (2)"), no spelled-out abbreviations ("(“EMEA”)", "(MCN)"),
    no shouting ("UNITED STATES"), and Microsoft's "Three Six Five" as 365."""
    n = re.sub(r"\s*\(\d+\)", "", name)
    n = re.sub(r"\s*\((?:[“\"][^)”\"]+[”\"]|[A-Z&]{2,6})\)", "", n)
    n = re.sub(r"\bThree Six Five\b", "365", n)
    n = re.sub(r"^Non[ -]?U\.?S\.?$", "Outside the US", n, flags=re.I)
    if n.upper() == "KOREA, REPUBLIC OF":
        return "South Korea"
    if n.isupper() and n not in KEEP_CAPS and (" " in n or "," in n or len(n) >= 5):
        n = " ".join(w if w in KEEP_CAPS else w.capitalize() for w in n.split(" "))
    return re.sub(r"\s+", " ", n).strip(" ,")


def member_name(qname: str, labels: dict[str, str]) -> str:
    prefix, _, name = qname.partition(":")
    lab = labels.get(f"{prefix}_{name}")
    if lab:
        return clean_name(lab)
    if prefix == "country":
        return COUNTRIES.get(name, name)
    return clean_name(camel_words(name))


def segment_tables(instance: bytes, labels: dict[str, str]) -> dict:
    """Business lines (product or segment axis) and regions (geographic
    axis): each member's revenue over the latest stretch the filing covers,
    the same stretch a year before, and the total."""
    try:
        root = ET.fromstring(instance)
    except ET.ParseError:
        return {}
    ctx = {}
    for el in root.iter():
        if local(el.tag) != "context":
            continue
        dims, start, end = [], None, None
        for c in el.iter():
            t = local(c.tag)
            if t == "explicitMember":
                dims.append((c.get("dimension") or "", (c.text or "").strip()))
            elif t == "typedMember":
                dims.append((c.get("dimension") or "", "typed"))
            elif t == "startDate":
                start = (c.text or "").strip()
            elif t == "endDate":
                end = (c.text or "").strip()
        if start and end:
            # Newer filings tag segment revenue with a second axis saying it's
            # an operating segment (Alphabet, Intel): that's the same number.
            # Only beside another axis: alone it's the segments' sum, which
            # can differ from the company total.
            kept = [x for x in dims if not (x[0].endswith("ConsolidationItemsAxis")
                                            and x[1].endswith("OperatingSegmentsMember"))]
            if kept:
                dims = kept
            ctx[el.get("id")] = (d(start), d(end), tuple(dims))
    facts = defaultdict(dict)    # tag -> {(start, end, dims): value}
    for el in root.iter():
        t = local(el.tag)
        if (t not in REVENUE_TAGS and t not in PROFIT_TAGS) or "us-gaap" not in el.tag:
            continue
        c = ctx.get(el.get("contextRef"))
        if not c or not (el.text or "").strip():
            continue
        try:
            facts[t][c] = float(el.text.strip())
        except ValueError:
            continue
    out = {}
    tried: list = []      # what each axis held when it didn't add up, for review
    single = sorted({dims[0][0] for f in facts.values() for (_, _, dims) in f if len(dims) == 1})
    # After the standard axes, a company's own axis for products or end
    # markets (Analog Devices' end markets), never one for channels or places.
    own = [a for a in single if a not in ("srt:ProductOrServiceAxis", "us-gaap:StatementBusinessSegmentsAxis")
           and PRODUCT_AXIS.search(a.split(":")[-1])
           and not OTHER_AXIS.search(re.sub("ContractWithCustomer", "", a.split(":")[-1]))]
    for axis in ["srt:ProductOrServiceAxis", "us-gaap:StatementBusinessSegmentsAxis"] + own:
        got = _axis_table(facts, axis, labels, tried)
        if not got:
            continue
        if geographic(got["rows"]):
            out.setdefault("regions_from_segments", got)
            continue
        out["lines"] = got
        break
    # A plain product-or-service split ("Service" and "Product and other" at
    # Intuit) says little about the businesses: the reporting segments,
    # when they add up, show them instead (Global Business Solutions,
    # Consumer, Credit Karma...).
    if out.get("lines") and all(GENERIC_SPLIT.match(r["name"].strip()) for r in out["lines"]["rows"]
                                if r.get("member") != "_other"):
        segs = _axis_table(facts, SEGMENT_AXIS, labels, [])
        if segs and not geographic(segs["rows"]) and len(segs["rows"]) >= 2 \
                and not all(GENERIC_SPLIT.match(r["name"].strip()) for r in segs["rows"]):
            out["lines_split"] = {k: v for k, v in out["lines"].items()}
            out["lines"] = segs
    if out.get("lines"):
        add_margins(out["lines"], facts)
    seg = segment_margins(facts, labels)
    if seg:
        out["segment_margins"] = seg
    got = _axis_table(facts, "srt:StatementGeographicalAxis", labels)
    if got or out.get("regions_from_segments"):
        out["regions"] = got or out["regions_from_segments"]
    out.pop("regions_from_segments", None)
    if tried and not out.get("lines"):
        out["tried"] = tried[:6]
    if not out.get("lines"):
        out["axes"] = single[:12]
    return out


PROFIT_TAGS = {"OperatingIncomeLoss"}
SEGMENT_AXIS = "us-gaap:StatementBusinessSegmentsAxis"
GENERIC_SPLIT = re.compile(r"^(products?|services?|products? and other|services? and other|products? and services?|"
                           r"subscriptions?( and support)?|licen[cs]es?|maintenance|other|hardware|software)$", re.I)


def _profit(facts: dict, span: tuple, axis: str, member: str) -> float | None:
    for tag in PROFIT_TAGS:
        v = facts.get(tag, {}).get((span[0], span[1], ((axis, member),)))
        if v is not None:
            return v
    return None


def add_margins(lines: dict, facts: dict) -> None:
    """Each business line's operating margin over the same stretch, where the
    filing reports operating income for that same member (segments usually
    do; product lines usually don't)."""
    span = (d(lines["start"]), d(lines["end"]))
    for r in lines["rows"]:
        if r.get("member") in (None, OTHER_MEMBER) or not r.get("value"):
            continue
        op = _profit(facts, span, lines["axis"], r["member"])
        if op is not None:
            r["margin"] = round(op / r["value"] * 100, 1)


def segment_margins(facts: dict, labels: dict) -> dict | None:
    """Operating margin of each reported segment (the segment axis), for when
    the business lines shown are product lines that carry no profit of their
    own (Nvidia's four markets against its two segments)."""
    best = None
    for tag in TAGS["revenue"]:
        rev = facts.get(tag) or {}
        by_span = defaultdict(dict)
        for (s0, e0, dims), v in rev.items():
            if len(dims) == 1 and dims[0][0] == SEGMENT_AXIS and dims[0][1] != "typed" \
                    and not DROP_MEMBERS.search(dims[0][1]):
                op = _profit(facts, (s0, e0), SEGMENT_AXIS, dims[0][1])
                if op is not None and v > 0:
                    by_span[(s0, e0)][dims[0][1]] = (v, op)
        for span, mem in by_span.items():
            if len(mem) < 2:
                continue
            key = (span[1], days(*span))
            if best is None or key > best[0]:
                best = (key, span, mem)
    if not best:
        return None
    _, span, mem = best
    total = sum(v for v, _ in mem.values())

    def year_before(m):
        # The same segment's revenue for the same span a year earlier.
        for tag in TAGS["revenue"]:
            for (s0, e0, dims), v in (facts.get(tag) or {}).items():
                if len(dims) == 1 and dims[0] == (SEGMENT_AXIS, m) and v > 0 \
                        and abs((span[0] - s0).days - 365) <= 10 and abs((span[1] - e0).days - 365) <= 10:
                    return v
        return None

    rows = []
    for m, (v, op) in sorted(mem.items(), key=lambda kv: -kv[1][0]):
        prev = year_before(m)
        rows.append({"name": member_name(m, labels), "member": m, "margin": round(op / v * 100, 1),
                     "value": v, "share": round(v / total * 100, 1),
                     "growth": (v / prev - 1) * 100 if prev else None})
    return {"start": span[0].isoformat(), "end": span[1].isoformat(), "rows": rows}


PRODUCT_AXIS = re.compile(r"product|endmarket|market|platform|business|service|category|segment|"
                          r"solution|offering|application", re.I)
OTHER_AXIS = re.compile(r"geograph|channel|timing|concentration|relatedparty|reclassification|"
                        r"consolidation|range|legal|restatement|customer|country|region", re.I)


def adds_up(vals: dict, total: float) -> dict | None:
    """The members if they add up to the total within 2%. Filings often put
    a subtotal on the same axis (Apple's "Products" beside iPhone, Mac and
    iPad); dropping one or two such members that make the rest add up is
    allowed, keeping at least two."""
    def fits(d):
        return len(d) >= 2 and abs(sum(d.values()) / total - 1) <= 0.02
    if fits(vals):
        return vals
    if sum(vals.values()) < total:
        return None
    ms = sorted(vals, key=lambda m: -vals[m])
    for i, a in enumerate(ms):
        rest = {m: v for m, v in vals.items() if m != a}
        if fits(rest):
            return rest
    for i, a in enumerate(ms):
        for b in ms[i + 1:]:
            rest = {m: v for m, v in vals.items() if m not in (a, b)}
            if fits(rest):
                return rest
    # Several levels on one axis (Cisco: product groups, then Products and
    # Services, then...): the most detailed set of members that adds up
    # exactly, since filed numbers do.
    if len(ms) <= 14:
        best = None
        for mask in range(1, 1 << len(ms)):
            pick = [ms[i] for i in range(len(ms)) if mask >> i & 1]
            if len(pick) < 2 or (best and len(pick) < len(best)):
                continue
            if abs(sum(vals[m] for m in pick) / total - 1) <= 0.005:
                best = pick
        if best:
            return {m: vals[m] for m in best}
    return None


def geographic(rows: list[dict]) -> bool:
    """Most of the rows are places (Apple reports its segments as Americas,
    Europe, Greater China...): those are regions, not business lines."""
    return sum(1 for r in rows if GEO.search(r["name"])) * 2 > len(rows)


OTHER_MEMBER = "_other"


def _axis_table(facts: dict, axis: str, labels: dict, tried: list | None = None) -> dict | None:
    for tag in TAGS["revenue"]:
        f = facts.get(tag)
        if not f:
            continue
        totals = {(s, e): v for (s, e, dims), v in f.items() if not dims}
        # The total can be filed under another revenue tag than the members
        # (Alphabet and Netflix: "Revenues" total, members as contract revenue).
        for other in TAGS["revenue"]:
            for (s, e, dims), v in facts.get(other, {}).items():
                if not dims:
                    totals.setdefault((s, e), v)
        members = defaultdict(dict)      # (s, e) -> {member: value}
        for (s, e, dims), v in f.items():
            if len(dims) == 1 and dims[0][0] == axis and dims[0][1] != "typed":
                members[(s, e)][dims[0][1]] = v
        if not members:
            continue
        with_total = [(s, e) for s, e in members if (s, e) in totals]
        if not with_total:
            continue
        latest_end = max(e for _, e in with_total)
        spans = sorted(((s, e) for s, e in with_total if e == latest_end),
                       key=lambda k: days(*k), reverse=True)
        for span in spans:
            vals = {m: v for m, v in members[span].items()
                    if not DROP_MEMBERS.search(m) and not DROP_MEMBERS.search(member_name(m, labels))}
            total = totals[span]
            if total <= 0 or not vals:
                continue
            got = adds_up(vals, total)
            share = sum(vals.values()) / total
            if not got and len(vals) >= 2 and 0.9 <= share < 1:
                # Applied Materials: two segments and a small corporate
                # remainder. Show the rest as Other rather than nothing.
                got = dict(vals)
                got[OTHER_MEMBER] = total - sum(vals.values())
            if not got:
                if tried is not None:
                    tried.append(f"{axis.split(':')[-1]} {tag} {span[0]}..{span[1]}: {len(vals)} members "
                                 f"sum {sum(vals.values()) / total:.2f} of total")
                continue
            vals = got
            prior = next(((s, e) for s, e in members
                          if 350 <= days(e, span[1]) <= 380 and abs(days(s, e) - days(*span)) <= 10), None)
            rows = []
            for m, v in sorted(vals.items(), key=lambda kv: (kv[0] == OTHER_MEMBER, -kv[1])):
                if m == OTHER_MEMBER:
                    pt = totals.get(prior) if prior else None
                    pm = [members[prior].get(x) for x in vals if x != OTHER_MEMBER] if prior else [None]
                    pv = pt - sum(pm) if pt and None not in pm else None
                    rows.append({"name": "Other", "member": m, "value": v,
                                 "share": round(v / total * 100, 1), "growth": growth(v, pv)})
                    continue
                pv = members[prior].get(m) if prior else None
                rows.append({"name": member_name(m, labels), "member": m, "value": v,
                             "share": round(v / total * 100, 1), "growth": growth(v, pv)})
            return {"start": span[0].isoformat(), "end": span[1].isoformat(), "total": total,
                    "axis": axis, "tag": tag, "rows": rows}
    return None


def latest_segments(cik: str, fl: list[dict]) -> dict:
    for f in fl:
        if f["form"] not in ("10-Q", "10-K"):
            continue
        names = filing_files(cik, f["accessionNumber"])
        inst = [n for n in names if n.endswith("_htm.xml")] or \
               [n for n in names if n.endswith(".xml") and not re.search(
                   r"(_cal|_def|_lab|_pre|FilingSummary|MetaLinks)", n, re.I)]
        if not inst:
            return {}
        lab = next((n for n in names if n.endswith("_lab.xml")), None)
        body = fetch(doc_url(cik, f["accessionNumber"], inst[0]))
        labs = member_labels(fetch(doc_url(cik, f["accessionNumber"], lab)) if lab else None)
        tables = segment_tables(body or b"", labs)
        tables["form"], tables["filed"] = f["form"], f["filingDate"]
        tables["url"] = doc_url(cik, f["accessionNumber"], f["primaryDocument"])
        return tables
    return {}


# ------------------------------------------------------------ filing text --

class Text(HTMLParser):
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "td", "th"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style") or tag.endswith("header") and tag.startswith("ix"):
            self.skip += 1
        style = (dict(attrs).get("style") or "").replace(" ", "").lower()
        if "display:none" in style and tag == "div":
            self.skip += 1
            self.parts.append("\x00")
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") or tag.endswith("header") and tag.startswith("ix"):
            self.skip = max(0, self.skip - 1)
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def page_text(body: bytes) -> str:
    raw = body.decode("utf-8", "replace")
    raw = re.sub(r"(?is)<ix:header>.*?</ix:header>", " ", raw)
    raw = re.sub(r"(?is)<div[^>]*display:\s*none[^>]*>.*?</div>", " ", raw)
    p = Text()
    p.feed(raw)
    text = "".join(p.parts).replace("\x00", "").replace("\xa0", " ").replace("​", "")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("“", '"').replace("”", '"')).strip()


ITEM1_START = r"\bItem\s*1\.?\s*[-–—:.]?\s*Business\b"
ITEM1_END = r"\bItem\s*1A\.?\s*[-–—:.]?\s*Risk\s+Factors"


def section(text: str, start_rx: str, end_rx: str) -> str:
    """The longest stretch from a heading to the next one (the table of
    contents gives a short one)."""
    best = ""
    for m in re.finditer(start_rx, text, re.I):
        e = re.search(end_rx, text[m.end():], re.I)
        chunk = text[m.start(): m.end() + (e.start() if e else 60000)]
        if len(chunk) > len(best):
            best = chunk
    return best


def sentences(text: str) -> list[str]:
    out = []
    for para in text.split("\n"):
        if len(para) < 40:
            continue
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", para):
            out.append(s.strip())
    return out


def documents(cik: str, fl: list[dict], today: dt.date) -> list[dict]:
    """The filing text a quote can come from, newest first: the latest
    earnings release (8-K exhibit 99.1), 10-Q (management's discussion) and
    10-K (Item 1, Business), plus last year's 10-K for the comparison."""
    docs = []
    rel = next((f for f in fl if f["form"] == "8-K" and "2.02" in (f.get("items") or "")), None)
    if rel:
        names = filing_files(cik, rel["accessionNumber"])
        ex = sorted((n for n in names if re.search(r"ex[-_]?99", n, re.I) and n.lower().endswith((".htm", ".html"))),
                    key=lambda n: (not re.search(r"99[-_.]?0?1", n), n))
        if ex:
            body = fetch(doc_url(cik, rel["accessionNumber"], ex[0]))
            if body:
                docs.append({"kind": "release", "filed": rel["filingDate"],
                             "url": doc_url(cik, rel["accessionNumber"], ex[0]),
                             "text": page_text(body)})
    q = next((f for f in fl if f["form"] == "10-Q"), None)
    if q:
        body = fetch(doc_url(cik, q["accessionNumber"], q["primaryDocument"]))
        if body:
            t = section(page_text(body), r"\bItem\s*2\.?\s*[-–—:.]?\s*Management", r"\bItem\s*3\.?\s*[-–—:.]?\s*Quantitative")
            if t:
                docs.append({"kind": "10-Q", "filed": q["filingDate"],
                             "url": doc_url(cik, q["accessionNumber"], q["primaryDocument"]), "text": t})
    ks = [f for f in fl if f["form"] == "10-K"][:2]
    for i, k in enumerate(ks):
        body = fetch(doc_url(cik, k["accessionNumber"], k["primaryDocument"]))
        if not body:
            continue
        # The end is the Risk Factors heading itself: Item 1 often opens with
        # "See Item 1A of Part I", which used to end the section at once.
        t = section(page_text(body), ITEM1_START, ITEM1_END)
        if t:
            docs.append({"kind": "10-K" if i == 0 else "10-K last year", "filed": k["filingDate"],
                         "url": doc_url(cik, k["accessionNumber"], k["primaryDocument"]), "text": t})
    return docs


def name_patterns(name: str) -> list[re.Pattern]:
    """How a business line's name can show in the text: the whole name, or
    its first part ("Wearables, Home and Accessories" -> "Wearables")."""
    base = re.sub(r"\b(segment|revenue|revenues|net sales|products?)\b", "", name, flags=re.I).strip(" ,&-")
    base = re.sub(r"^(and|or)\s+", "", base, flags=re.I).strip(" ,&-")   # "Product and other" -> "other"
    forms = [name, base]
    first = re.split(r",| and | & ", base)[0].strip()
    if len(first) >= 4:
        forms.append(first)
    seen, out = set(), []
    if name.lower() in GENERIC_LINES:
        # A plain word as a line's name ("Services" at Apple): only the
        # capitalised name counts, so ordinary uses of the word don't.
        if name.lower() in NEVER_LINES:
            return []
        return [re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])")]
    for f in forms:
        if f and f.lower() not in seen and f.lower() not in GENERIC_LINES:
            seen.add(f.lower())
            # A one-word name ("Consumer") counts only capitalised, so
            # "consumer behavior" isn't about Intuit's Consumer segment.
            one_word = " " not in f.strip()
            flags = 0 if any(ch.isupper() for ch in f[1:]) or f.isupper() or one_word else re.I
            out.append(re.compile(r"(?<![\w-])" + re.escape(f) + r"(?![\w-])", flags))
    return out


def quotable(s: str, allowed_digits: str = "", max_len: int = 300) -> bool:
    if not 50 <= len(s) <= max_len or not s.endswith("."):
        return False
    if "$" in s or "%" in s or "?" in s or HEDGE.search(s):
        return False
    rest = s
    for chunk in re.findall(r"\w*\d[\w.]*", allowed_digits):
        rest = rest.replace(chunk, "")
    if re.search(r"\d", rest):
        return False
    if len(s.split()) < 8 or s[0].islower():
        return False
    if re.search(r"\b(see|refer to|Note \d|Part I)\b", s):
        return False
    return True


def direction(s: str, line: str = "") -> str:
    """The direction tag a sentence backs. The line's own name doesn't count
    ("Data Center" is a name, not a plan to add data centers)."""
    if line:
        s = re.sub(re.escape(line), " ", s, flags=re.I)
    for name, _ in DIRECTIONS:
        if DIRECTION_RE[name].search(s):
            return name
    return SAME_COURSE


def serves(text: str, pats: list[re.Pattern]) -> list[str]:
    counts = defaultdict(int)
    for para in text.split("\n"):
        if not any(p.search(para) for p in pats):
            continue
        for w, rx in CUSTOMER_RE:
            counts[w] += len(rx.findall(para))
    return [w for w, n in sorted(counts.items(), key=lambda kv: -kv[1]) if n][:3]


# A product-by-product description ("•Fibre Channel Products: We provide...",
# "Automotive – manufactures ...") says what a line is, not where it's headed.
# A sentence that defines a term ("Customers are considered active when...")
# says nothing about where the line is headed.
DEFINES = re.compile(r"\b(are|is) (considered|defined|deemed)\b|\bwe (define|consider|refer to)\b|\brefers? to\b", re.I)
DEFINITION = re.compile(r"^\s*(•|[-*]\s|[A-Z][\w&,/ ]{0,60}\s[–—-]\s|[A-Z][\w&/ ]{0,40}:\s)")


def in_list(s: str, pats: list[re.Pattern]) -> bool:
    """The line's name is one item in a comma list ("..., AWS sales,
    advertising services, ..."), so the sentence is about everything."""
    for p in pats:
        for m in p.finditer(s):
            before, after = s[max(0, m.start() - 5):m.start()], s[m.end():m.end() + 12]
            if "," in before[-3:] or re.match(r"[\w ]{0,10},", after) or re.search(r"\band\s*$", before + " "):
                return True
    return False


DESCRIBES = r",? (which |that )?(now )?(offers?|provides?|delivers?|helps?|enables?|serves?|lets?|gives?)\b"


OFFER_VERB = r"\b(we|our company) (also )?(now )?(offer|provide|deliver|sell|operate|build)s? (our )?"


def describes(s: str, pats: list[re.Pattern]) -> bool:
    """The line's name is the subject of what it offers ("AWS, which offers
    a broad set of...") or what the company offers ("we provide advertising
    services to..."): about this line even when a list follows."""
    return any(re.search(p.pattern + DESCRIBES, s, p.flags | re.I) or
               re.search(OFFER_VERB + p.pattern, s, p.flags | re.I) for p in pats)


def pick_quote(doc: dict, pats: list[re.Pattern], name: str,
               others: list[re.Pattern] = (), used: set = frozenset()) -> str | None:
    """The sentence that best says where this line is headed. A sentence that
    lists several lines ("iPhone, iPad, Mac...") or reads as a list of what
    the company sells isn't about this line, and no two lines share a quote."""
    best, best_score = None, -1
    for s in sentences(doc["text"]):
        if s in used or not any(p.search(s) for p in pats):
            continue
        desc = describes(s, pats)
        # A sentence saying what the line offers may run a little longer
        # (Amazon's AWS sentence is 305 characters).
        if not quotable(s, name, 340 if desc else 300):
            continue
        # A sentence that names another line too ("Our Global Business
        # Solutions and Consumer segments operate...") is about both.
        if any(p.search(s) for p in others):
            continue
        if not desc and s.count(",") >= 3 and direction(s, name) == SAME_COURSE:
            continue
        if not desc and s.count(",") >= 2 and in_list(s, pats):
            continue
        if DEFINITION.match(s) or DEFINES.search(s):
            continue
        if ACCOUNTING.search(s):
            continue
        score = (3 if direction(s, name) != SAME_COURSE else 0) + (2 if desc else 0) + \
                (2 if any(rx.search(s) for _, rx in CUSTOMER_RE) else 0) + \
                (1 if re.search(r"\b(we|our|the company)\b", s, re.I) else 0)
        if score > best_score:
            best, best_score = s, score
    return best


def company_line(doc: dict) -> str | None:
    head = doc["text"][:12000]
    for rx in (r"\b(strategy|mission|our purpose|our goal|we aim|we seek to|we strive to)\b",
               r"\b(designs?|develops?|provides?|offers?|delivers?|builds?)\b"):
        for s in sentences(head):
            # Never a line about staff or hiring (Amazon: "Our employees are
            # critical to our mission...").
            if re.search(rx, s, re.I) and quotable(s) and len(s) <= 260 and not re.search(r"\b(employ\w*|talent|workforce|hiring)\b", s, re.I):
                return s
    return None


def strategy(cik: str, fl: list[dict], lines: list[dict], today: dt.date) -> dict:
    docs = documents(cik, fl, today)
    current = [x for x in docs if x["kind"] != "10-K last year"]
    last_year = next((x for x in docs if x["kind"] == "10-K last year"), None)
    k10 = next((x for x in docs if x["kind"] == "10-K"), None)
    out = {"company": None, "lines": [], "docs": [{k: v for k, v in x.items() if k != "text"} for x in docs],
           "updated": max((x["filed"] for x in current), default="")}
    if k10:
        s = company_line(k10)
        if s:
            out["company"] = {"quote": s, "kind": "10-K", "filed": k10["filed"], "url": k10["url"]}
    used: set[str] = set()
    all_pats = {ln["name"]: name_patterns(ln["name"]) for ln in lines}
    for ln in lines:
        name = ln["name"]
        pats = all_pats[name]
        if not pats:
            continue
        others = [p for n, ps in all_pats.items() if n != name for p in ps[:1]]
        chosen = None
        for doc in current:                       # newest first
            q = pick_quote(doc, pats, name, others, used)
            if q and (direction(q, name) != SAME_COURSE or chosen is None):
                if chosen is None or direction(q, name) != SAME_COURSE:
                    chosen = (doc, q)
                if direction(q, name) != SAME_COURSE:
                    break
        if not chosen:
            continue
        doc, q = chosen
        used.add(q)
        tag = direction(q, name)
        who = serves(k10["text"] if k10 else doc["text"], pats) or serves(doc["text"], pats)
        change, before = "New line this year", None
        if last_year and any(p.search(last_year["text"]) for p in pats):
            lq = pick_quote(last_year, pats, name, others)
            if lq and direction(lq, name) == tag:
                change = "Same direction as last year"
            elif lq:
                change, before = "Shifted since last year", lq
            else:
                change = "Same direction as last year" if tag == SAME_COURSE else "Shifted since last year"
        elif not last_year:
            change = ""
        out["lines"].append({"name": name, "share": ln.get("share"), "tag": tag, "serves": who,
                             "quote": q, "kind": doc["kind"], "filed": doc["filed"], "url": doc["url"],
                             "change": change, "before": before,
                             "before_filed": last_year["filed"] if before and last_year else "",
                             "before_url": last_year["url"] if before and last_year else "",
                             "fresh": days(d(doc["filed"]), today) <= FRESH_DAYS})
    # A line that brings in a sliver of sales (Alphabet's Other Bets) is never
    # the company's main push, whatever its quote says.
    big = [x for x in out["lines"] if x["fresh"] and (x.get("share") or 0) >= PUSH_MIN_SHARE]
    push = next((x for x in big if x["tag"] != SAME_COURSE), None) or (big[0] if big else None)
    out["push"] = {"name": push["name"], "tag": push["tag"]} if push else None
    rel = next((x for x in docs if x["kind"] == "release"), None)
    if rel:
        import guidance as gd
        g = gd.release_guidance(rel["text"], sentences)
        if g:
            out["guidance"] = dict(g, filed=rel["filed"], url=rel["url"])
    out["_texts"] = {x["url"]: x["text"] for x in docs}
    return out


def ceo_check(cik: str, fl: list[dict]) -> dict:
    """Who signs the latest 10-Q or 10-K as principal executive officer
    (exhibit 31.1), and whether an 8-K about officers (item 5.02) came after
    it: a second source for the chief executive's name."""
    per = next((f for f in fl if f["form"] in ("10-Q", "10-K")), None)
    if not per:
        return {}
    names = filing_files(cik, per["accessionNumber"])
    ex = sorted(n for n in names if re.search(r"ex[-_]?31[-_.]?0?1", n, re.I) and n.lower().endswith((".htm", ".html", ".txt")))
    out = {"form": per["form"], "filed": per["filingDate"], "name": ""}
    if ex:
        body = fetch(doc_url(cik, per["accessionNumber"], ex[0]))
        if body:
            import guidance as gd
            out["name"] = gd.certifier(page_text(body))
            out["url"] = doc_url(cik, per["accessionNumber"], ex[0])
    later = [f for f in fl if f["form"] == "8-K" and "5.02" in (f.get("items") or "")
             and f["filingDate"] > per["filingDate"]]
    if later:
        out["officer_change_after"] = later[0]["filingDate"]
    return out


# ------------------------------------------------------------------ main --

def one(row: dict, today: dt.date) -> dict:
    cik = row["cik"].zfill(10)
    res = {"ticker": row["ticker"], "cik": cik, "errors": []}
    try:
        facts = company_facts(cik)
        res["financials"] = financials(facts, today)
        res["outlook"] = outlook(facts, res["financials"], today)
    except Exception as e:       # noqa: BLE001 - a missing company falls back on the page
        res["errors"].append(f"financials: {type(e).__name__}: {e}")
    try:
        fl = filings(cik)
        seg = latest_segments(cik, fl)
        res["segments"] = seg
        lines = (seg.get("lines") or {}).get("rows", [])
        res["strategy"] = strategy(cik, fl, lines, today)
        res["ceo_check"] = ceo_check(cik, fl)
    except Exception as e:       # noqa: BLE001
        res["errors"].append(f"filings: {type(e).__name__}: {e}")
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", help="comma-separated tickers (default: the whole MVP list)")
    ap.add_argument("--asof", help="run date (default: today, UTC)")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.asof) if a.asof else dt.datetime.now(dt.timezone.utc).date()
    with MVP_LIST.open(newline="") as f:
        rows = list(csv.DictReader(f))
    if any(not r.get("cik") for r in rows):
        # Newer listings (CoreWeave, Astera Labs) have no CIK in the list yet:
        # take it from SEC's own ticker file.
        known = {v["ticker"].upper(): str(v["cik_str"]) for v in (fetch_json(SEC_TICKERS) or {}).values()}
        for r in rows:
            if not r.get("cik"):
                r["cik"] = known.get(r["ticker"].replace(".", "-").upper(), "")
    rows = [r for r in rows if r.get("cik")]
    if a.tickers:
        want = {t.strip().upper() for t in a.tickers.split(",")}
        rows = [r for r in rows if r["ticker"] in want]
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        results = list(ex.map(lambda r: one(r, today), rows))
    a.out.mkdir(parents=True, exist_ok=True)
    texts = a.out / "text"
    texts.mkdir(exist_ok=True)
    by_ticker = {}
    for r in results:
        st = r.get("strategy") or {}
        for url, text in st.pop("_texts", {}).items():
            (texts / (hashlib.sha1(url.encode()).hexdigest() + ".txt")).write_text(text, encoding="utf-8")
        by_ticker[r["ticker"]] = r
    path = a.out / f"sections_{today.isoformat()}.json"
    path.write_text(json.dumps({"asof": today.isoformat(), "companies": by_ticker}, indent=1,
                               default=str), encoding="utf-8")

    n = len(results)
    def count(fn):
        return sum(1 for r in results if fn(r))
    summary = [
        f"{n} companies in {time.time() - t0:,.0f}s -> {path}",
        f"financials, 5 years: {count(lambda r: len((r.get('financials') or {}).get('years', [])) >= 5)}",
        f"financials, 8 quarters: {count(lambda r: len((r.get('financials') or {}).get('quarters', [])) == 8)}",
        f"outlook reading: {count(lambda r: (r.get('outlook') or {}).get('reading') is not None)}",
        f"business lines: {count(lambda r: bool((r.get('segments') or {}).get('lines')))}",
        f"regions: {count(lambda r: bool((r.get('segments') or {}).get('regions')))}",
        f"product strategy, at least one fresh line: "
        f"{count(lambda r: any(x['fresh'] for x in (r.get('strategy') or {}).get('lines', [])))}",
        f"company-wide quote: {count(lambda r: bool((r.get('strategy') or {}).get('company')))}",
        f"segment margins on lines: {count(lambda r: any('margin' in x for x in ((r.get('segments') or {}).get('lines') or {}).get('rows', [])))}",
        f"segment margins, reported segments: {count(lambda r: bool((r.get('segments') or {}).get('segment_margins')))}",
        f"revenue guidance in the latest release: {count(lambda r: bool((r.get('strategy') or {}).get('guidance')))}",
        f"chief executive certification read: {count(lambda r: bool((r.get('ceo_check') or {}).get('name')))}",
    ]
    for word in ("Improving", "Steady", "Weakening"):
        summary.append(f"outlook {word}: {count(lambda r, w=word: (r.get('outlook') or {}).get('word') == w)}")
    held = [f"{r['ticker']}: {h}" for r in results for h in (r.get("outlook") or {}).get("held", [])]
    held += [f"{r['ticker']}: {h}" for r in results for h in (r.get("financials") or {}).get("review", [])]
    errs = [f"{r['ticker']}: {e}" for r in results for e in r["errors"]]
    print("\n".join(summary))
    if os.environ.get("GITHUB_ACTIONS"):
        # One notice with the coverage, readable from the run's annotations.
        print("::notice title=Stock page sections::" + "%0A".join(summary + held[:12] + errs[:12]))
    if held:
        print("Held for a person to check:\n  " + "\n  ".join(held))
    if errs:
        print("Errors:\n  " + "\n  ".join(errs))
    step = os.environ.get("GITHUB_STEP_SUMMARY")
    if step:
        with open(step, "a", encoding="utf-8") as f:
            f.write("### Stock page sections\n" + "\n".join(f"- {s}" for s in summary) + "\n")
            if held:
                f.write("\nHeld for a person to check:\n" + "\n".join(f"- {h}" for h in held) + "\n")
            if errs:
                f.write("\nErrors:\n" + "\n".join(f"- {e}" for e in errs) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
