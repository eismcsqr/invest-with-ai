"""Coming up: each stock's next three dates.

For the Coming up section of a stock: the company's next results date, plus
the next Fed decision, CPI release and jobs report, merged into the next
three dates per stock. Runs every Saturday in the company data workflow,
right after the company measures, and on its own from
.github/workflows/upcoming-dates.yml.

Sources (all free, all public; licence notes in docs/upcoming-dates.md):

  Results dates  SEC EDGAR filing history (data.sec.gov submissions API).
                 Companies file an 8-K with item 2.02 ("results of
                 operations") the day they release quarterly results. The
                 next date is estimated from that history: the same quarter's
                 release last year, moved forward 52 weeks so it keeps its
                 weekday. With no release a year back, the company's usual
                 gap between releases is added to its last one. These are
                 estimates, labelled as such; a measured check of the rule
                 against the past year's releases is in the report.
  Fed decisions  federalreserve.gov FOMC calendar (decision = the meeting's
                 last day, statement at 2 PM Eastern). Falls back to the
                 calendar the macro pull saved in data/events/.
  CPI and jobs   BLS release calendar (bls.ics) and each release's schedule
                 page (next year's dates). Falls back to FRED's
                 release calendar (release 10, CPI; release 50, Employment
                 Situation), which needs FRED_API_KEY.

Which stocks: the scored stocks in the newest raw/company_results/
company_scores_*.csv (left on the runner by scripts/company_measures.py).
Without that file, every company in SEC's ticker list (capped by --limit).
Ticker to SEC number (CIK) comes from SEC's ticker list, or, if SEC refuses
it, from the Sharadar tickers table on the runner. Nothing here depends on
Sharadar otherwise, so another company data source can replace it.

What is committed (data/upcoming/): the market dates (public), the measured
check, a spot check on six large companies and the report. The full
per-stock file goes to raw/upcoming/, which stays on the runner, because the
list of scored stocks comes from the licensed company data.

Standard library only. SEC asks for no more than 10 requests a second; this
script makes about 8. SEC_USER_AGENT (a name and contact) is used if set.

Run: python scripts/upcoming_dates.py [--asof YYYY-MM-DD] [--limit N]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_event_calendar import parse_calendars  # noqa: E402  (Fed calendar page parser)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "upcoming"
RUNNER_OUT = ROOT / "raw" / "upcoming"
SCORES = ROOT / "raw" / "company_results"
SHARADAR_TICKERS = ROOT / "raw" / "sharadar"
FOMC_SAVED = ROOT / "data" / "events" / "fomc_meetings_raw.csv"

SUBMISSIONS = "https://data.sec.gov/submissions/{name}"
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
FED_CALENDAR = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
BLS_ICS = "https://www.bls.gov/schedule/news_release/bls.ics"
# Each release's own schedule page. The .ics feed stops at the end of the
# current year; these pages also list next year's dates once BLS posts them.
BLS_PAGES = {
    "cpi": "https://www.bls.gov/schedule/news_release/cpi.htm",
    "jobs": "https://www.bls.gov/schedule/news_release/empsit.htm",
}
FRED_DATES = "https://api.stlouisfed.org/fred/release/dates"

UA = os.environ.get("SEC_USER_AGENT", "").strip() or "invest-with-ai-data-pull"
SEC_GAP = 0.125            # seconds between SEC requests (8 a second)

# Market events: name, label, time (Eastern), BLS calendar title, FRED release id.
MARKET = {
    "fed": ("Fed decision", "2:00 PM ET", None, None),
    "cpi": ("CPI release", "8:30 AM ET", "Consumer Price Index", 10),
    "jobs": ("Jobs report", "8:30 AM ET", "Employment Situation", 50),
}
MARKET_DAYS = 400          # how far ahead market dates are kept

# Results date estimate.
WEEK52 = 364               # a year moved by whole weeks keeps the weekday
SAME_QUARTER_WINDOW = (220, 420)  # last year's release: this many days before the run date
MIN_GAP = 50               # an estimate this close to the last release is skipped
MAX_GAP = 135              # nor one further than this from it (that is a later quarter)
STALE = 200                # no release for this long = no estimate
HISTORY_DAYS = 800          # filing history read per company
DEDUPE = 20                # releases closer than this count as one (amendments, previews)
CHECK_LEAD = 21            # the measured check estimates each release 3 weeks ahead
# The usual-gap rule lands within a week only about 40% of the time, so its
# dates are not shown (decided Dec 2). Its measured check is still reported.
SHOW_USUAL_GAP = False
RESULTS_HORIZON = 92       # a results date within this many days always takes a slot

# Companies for the spot check (public SEC data; same six as the EDGAR check).
SPOT = ["AAPL", "WMT", "XOM", "JNJ", "HD", "JPM"]


# ------------------------------------------------------------------ helpers --

def d(s: str) -> dt.date:
    return dt.date.fromisoformat(s[:10])


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


class Fetcher:
    """GET with retries; SEC requests are spaced to stay under SEC's limit."""

    def __init__(self):
        self.last_sec = 0.0
        self.sec_calls = 0

    def get(self, url: str, params: dict | None = None, label: str = "",
            sec: bool = False, tries: int = 4) -> bytes:
        full = url + ("?" + urllib.parse.urlencode(params) if params else "")
        headers = {"User-Agent": UA if sec or "bls.gov" in url else "invest-with-ai-data-pull",
                   "Accept-Encoding": "identity"}
        last = ""
        for attempt in range(tries):
            if sec:
                wait = SEC_GAP - (time.time() - self.last_sec)
                if wait > 0:
                    time.sleep(wait)
                self.last_sec = time.time()
                self.sec_calls += 1
            try:
                with urllib.request.urlopen(urllib.request.Request(full, headers=headers),
                                            timeout=60) as resp:
                    return resp.read()
            except urllib.error.HTTPError as e:
                last = f"HTTP {e.code}"
                if e.code == 404 or (e.code < 500 and e.code != 429):
                    break
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last = type(e).__name__
            time.sleep(2 ** attempt)
        # The query string can hold a key, so it is never shown.
        raise RuntimeError(f"{label or url}: {last}")


# ------------------------------------------------------------ market dates --

def fed_dates(f: Fetcher, today: dt.date, notes: list[str]) -> list[dict]:
    rows, source = [], ""
    try:
        text = f.get(FED_CALENDAR, label="Fed FOMC calendar").decode("utf-8", "replace")
        meetings = parse_calendars(text)
        if not meetings:
            raise RuntimeError("no meetings parsed; the page layout may have changed")
        source = "federalreserve.gov FOMC calendar"
    except Exception as e:  # noqa: BLE001
        notes.append(f"Fed calendar page: {e}. Used the calendar saved by the macro pull.")
        with FOMC_SAVED.open(newline="") as fh:
            meetings = list(csv.DictReader(fh))
        source = "federalreserve.gov FOMC calendar (saved by the macro pull)"
    for m in meetings:
        if m["kind"] != "meeting" or m.get("flag") in ("cancelled", "notation vote"):
            continue
        day = d(m["end"])
        if today <= day <= today + dt.timedelta(days=MARKET_DAYS):
            rows.append({"date": day, "event": "fed", "detail": m["label"],
                         "source": source})
    return rows


def parse_ics(text: str) -> list[tuple[dt.date, str]]:
    text = re.sub(r"\r?\n[ \t]", "", text)  # unfold continued lines
    out, start, summary = [], None, None
    for line in text.splitlines():
        if line.startswith("BEGIN:VEVENT"):
            start = summary = None
        elif line.startswith("DTSTART"):
            m = re.search(r":(\d{8})", line)
            start = dt.datetime.strptime(m[1], "%Y%m%d").date() if m else None
        elif line.startswith("SUMMARY"):
            summary = line.split(":", 1)[1].replace("\\,", ",").strip()
        elif line.startswith("END:VEVENT") and start and summary:
            out.append((start, summary))
    return out


MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_schedule_page(html: str) -> set[dt.date]:
    """Release dates from a BLS schedule page's tables, written like
    "Jan. 08, 2027". Reference-month cells ("December 2026") have no day, so
    only the release-date column matches."""
    out = set()
    for table in re.findall(r"<table.*?</table>", html, flags=re.S | re.I):
        text = re.sub(r"<[^>]+>", " ", table)
        for mon, day, year in re.findall(
                r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2}),\s+(\d{4})", text):
            try:
                out.add(dt.date(int(year), MONTHS[mon.lower()], int(day)))
            except ValueError:
                pass
    return out


def release_dates(f: Fetcher, today: dt.date, notes: list[str]) -> tuple[list[dict], dict]:
    """CPI and jobs dates from BLS, with FRED as a fallback and a cross-check."""
    horizon = today + dt.timedelta(days=MARKET_DAYS)
    bls: dict[str, set] = {}
    try:
        events = parse_ics(f.get(BLS_ICS, label="BLS release calendar").decode("utf-8", "replace"))
        for key, (_, _, title, _) in MARKET.items():
            if title:
                bls[key] = {day for day, s in events
                            if s.lower().startswith(title.lower()) and today <= day <= horizon}
        if not any(bls.values()):
            notes.append("BLS calendar: read, but no CPI or jobs dates found in it.")
    except Exception as e:  # noqa: BLE001
        notes.append(f"BLS calendar: {e}.")
    for key, url in BLS_PAGES.items():
        try:
            page = parse_schedule_page(f.get(url, label=f"BLS {key} schedule page")
                                       .decode("utf-8", "replace"))
            ahead = {x for x in page if today <= x <= horizon}
            if not ahead:
                notes.append(f"BLS {key} schedule page: read, but no dates ahead found in it.")
            bls[key] = bls.get(key, set()) | ahead
        except Exception as e:  # noqa: BLE001
            notes.append(f"BLS {key} schedule page: {e}.")
    bls = {k: v for k, v in bls.items() if v}
    fred: dict[str, set] = {}
    key = os.environ.get("FRED_API_KEY", "").strip()
    if key:
        for k, (_, _, _, rid) in MARKET.items():
            if rid is None:
                continue
            try:
                res = json.loads(f.get(FRED_DATES, {
                    "release_id": rid, "api_key": key, "file_type": "json",
                    "include_release_dates_with_no_data": "true",
                    "realtime_start": "1776-07-04", "realtime_end": "9999-12-31",
                    "sort_order": "asc", "limit": 1000}, label=f"FRED release {rid} dates"))
                fred[k] = {d(r["date"]) for r in res.get("release_dates", [])
                           if today <= d(r["date"]) <= horizon}
            except Exception as e:  # noqa: BLE001
                notes.append(f"FRED release calendar ({k}): {e}.")
    else:
        notes.append("FRED_API_KEY not set: no FRED cross-check of release dates.")
    rows, compare = [], {}
    for k, (label, _, title, _) in MARKET.items():
        if not title:
            continue
        b, fr = bls.get(k, set()), fred.get(k, set())
        if b:
            days, source = b, "BLS release calendar"
        elif fr:
            days, source = fr, "FRED release calendar (BLS dates)"
        else:
            days, source = set(), ""
            notes.append(f"No {label} dates from either source.")
        if b and fr:
            # FRED's calendar runs a shorter way ahead; compare where both have dates.
            end = min(max(b), max(fr))
            bb = {x for x in b if x <= end}
            ff = {x for x in fr if x <= end}
            compare[k] = (len(bb & ff), sorted(bb - ff), sorted(ff - bb))
        for day in sorted(days):
            rows.append({"date": day, "event": k, "detail": label, "source": source})
    return rows, compare


# ---------------------------------------------------------- results dates --

def results_filings(f: Fetcher, cik: str, today: dt.date) -> tuple[dict, str]:
    """Filing dates, oldest first, deduplicated: "release" for 8-Ks with item
    2.02, "report" for 10-Qs and 10-Ks (the fallback for companies that
    release results without an 8-K)."""
    try:
        sub = json.loads(f.get(SUBMISSIONS.format(name=f"CIK{cik}.json"),
                               label=f"SEC CIK{cik}", sec=True))
    except Exception as e:  # noqa: BLE001
        return {"release": [], "report": []}, str(e)
    blocks = [sub.get("filings", {}).get("recent", {})]
    oldest = min((d(x) for x in blocks[0].get("filingDate", [])), default=today)
    # Busy filers fill the recent list fast; read the older pages that cover
    # the last two years (the measured check looks a year further back).
    cutoff = (today - dt.timedelta(days=HISTORY_DAYS)).isoformat()
    older = [x for x in sub.get("filings", {}).get("files", [])
             if x.get("filingTo", "9999") >= cutoff]
    for extra in older[:3]:
        if (today - oldest).days < HISTORY_DAYS:
            try:
                blocks.append(json.loads(f.get(SUBMISSIONS.format(name=extra["name"]),
                                               label=f"SEC {extra['name']}", sec=True)))
            except Exception:  # noqa: BLE001
                pass
    found = {"release": set(), "report": set()}
    for b in blocks:
        for form, fdate, items in zip(b.get("form", []), b.get("filingDate", []),
                                      b.get("items", [])):
            if form == "8-K" and "2.02" in [x.strip() for x in (items or "").split(",")]:
                found["release"].add(d(fdate))
            elif form in ("10-Q", "10-K"):
                found["report"].add(d(fdate))
    out: dict[str, list[dt.date]] = {}
    for k, dates in found.items():
        out[k] = []
        for x in sorted(dates):
            if not out[k] or (x - out[k][-1]).days >= DEDUPE:
                out[k].append(x)
    return out, ""


def uses_reports(series: dict, asof: dt.date) -> bool:
    """No 8-K results release in the past 200 days, but recent 10-Q/10-Ks."""
    rel = [x for x in series["release"] if x < asof]
    rep = [x for x in series["report"] if x < asof]
    return (not rel or (asof - rel[-1]).days > STALE) and bool(rep) and \
        (asof - rep[-1]).days <= STALE


def estimate(dates: list[dt.date], asof: dt.date) -> tuple[dt.date | None, str]:
    """Next results date after asof from releases filed before asof."""
    past = [x for x in dates if x < asof]
    if not past:
        return None, "no results filings"
    last = past[-1]
    if (asof - last).days > STALE:
        return None, f"no results filing in {STALE} days"
    cands = []
    for x in past:
        n = x + dt.timedelta(days=WEEK52)
        if MIN_GAP <= (n - last).days <= MAX_GAP and \
                SAME_QUARTER_WINDOW[0] <= (asof - x).days <= SAME_QUARTER_WINDOW[1]:
            cands.append(n)
    if cands:
        n = min(cands)
        if n >= asof:
            return n, "same quarter last year"
        # Last year's release for this quarter has passed with no new one yet.
        return None, "late (last year's date has passed)"
    gaps = [(b - a).days for a, b in zip(past, past[1:]) if 60 <= (b - a).days <= 120]
    gap = int(statistics.median(gaps[-4:])) if gaps else 91
    n = last + dt.timedelta(days=gap)
    while n < asof:
        n += dt.timedelta(days=gap)
    return n, "usual gap"


def pick(series: dict, asof: dt.date) -> tuple[dt.date | None, str]:
    """Estimate from 8-K results releases, or from 10-Q/10-K filings when the
    company files no 8-K for its results."""
    if uses_reports(series, asof):
        est, basis = estimate(series["report"], asof)
        return est, f"{basis}, from 10-Q/10-K"
    return estimate(series["release"], asof)


def check_rows(series: dict, today: dt.date) -> list[tuple[int, str]]:
    """Error in days for each results date in the past year, estimated 3 weeks ahead."""
    out = []
    asof_now = today + dt.timedelta(days=1)
    dates = series["report"] if uses_reports(series, asof_now) else series["release"]
    for actual in dates:
        if not (today - dt.timedelta(days=365) <= actual <= today):
            continue
        asof = actual - dt.timedelta(days=CHECK_LEAD)
        if any(asof <= x < actual for x in dates):
            continue
        est, basis = pick(series, asof)
        if est is not None:
            out.append(((est - actual).days, basis))
    return out


# --------------------------------------------------------------- stock list --

def scored_stocks() -> tuple[list[str], str]:
    files = sorted(SCORES.glob("company_scores_*.csv"))
    if not files:
        return [], ""
    with files[-1].open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    return [r["ticker"] for r in rows if r.get("score") not in (None, "")], files[-1].name


def sec_ticker_list(f: Fetcher) -> list[tuple[str, str]]:
    """(ticker, CIK) in SEC's order (roughly largest companies first)."""
    data = json.loads(f.get(SEC_TICKERS, label="SEC ticker list", sec=True))
    return [(v["ticker"].upper(), str(v["cik_str"]).zfill(10)) for v in data.values()]


def sharadar_tickers() -> tuple[dict[str, str], list[str]]:
    """Ticker to CIK, and active companies largest first, from the Sharadar
    tickers table: the copy on the runner, or (standalone run) a fresh one."""
    from fetch_company_data import download_table, open_rows  # noqa: E402
    path = next((SHARADAR_TICKERS / f"tickers{e}" for e in (".zip", ".csv")
                 if (SHARADAR_TICKERS / f"tickers{e}").exists()), None)
    key = os.environ.get("SHARADAR_API_KEY", "").strip()
    if path is None and key:
        try:
            path = download_table("tickers", key)
        except Exception as e:  # noqa: BLE001
            print(f"Sharadar tickers table: {e}")
    if path is None:
        return {}, []
    header, rows = open_rows(path)
    ix = {h: i for i, h in enumerate(header)}
    ciks, active = {}, []
    for r in rows:
        if len(r) < len(header):
            continue
        t = r[ix["ticker"]].upper()
        m = re.search(r"(?:cik[=/]?|/data/)0*(\d{1,10})", r[ix["secfilings"]], re.I)
        if m:
            ciks.setdefault(t, m.group(1).zfill(10))
        if r[ix["table"]].strip().upper() in ("SF1", "FUNDAMENTALS") and \
                r[ix["isdelisted"]].strip().upper() in ("N", "NO", "FALSE", "0"):
            size = r[ix["scalemarketcap"]][:1] if "scalemarketcap" in ix else ""
            active.append((-int(size) if size.isdigit() else 0, t))
    return ciks, [t for _, t in sorted(active)]


def norm(t: str) -> str:
    return t.upper().replace(".", "-")


# ------------------------------------------------------------------ main --

def coming_up(results: dt.date | None, market: list[dict], today: dt.date) -> list[tuple]:
    """The next three dates: nearest first, with a results date inside
    RESULTS_HORIZON always kept (it takes the third slot if it has to)."""
    cands = [(m["date"], m["event"]) for m in market if m["date"] >= today]
    if results and results >= today:
        cands.append((results, "results"))
    cands.sort()
    top = cands[:3]
    if results and (results - today).days <= RESULTS_HORIZON and \
            (results, "results") not in top and len(top) == 3:
        top = sorted(top[:2] + [(results, "results")])
    return top


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", help="run date (default: today, UTC)")
    ap.add_argument("--limit", type=int, default=0,
                    help="with no scored-stocks file, only the first N SEC companies")
    args = ap.parse_args()
    today = d(args.asof) if args.asof else dt.datetime.now(dt.timezone.utc).date()
    f, notes = Fetcher(), []
    t0 = time.time()

    market = fed_dates(f, today, notes)
    rel, compare = release_dates(f, today, notes)
    market += rel
    market.sort(key=lambda m: (m["date"], m["event"]))
    labels = {k: v[0] for k, v in MARKET.items()}
    times = {k: v[1] for k, v in MARKET.items()}
    write_csv(OUT / "market_dates.csv", ["date", "event", "label", "time", "detail", "source"],
              [[m["date"].isoformat(), m["event"], labels[m["event"]], times[m["event"]],
                m["detail"], m["source"]] for m in market])

    # Which stocks, and their SEC numbers.
    scored, scored_file = scored_stocks()
    try:
        sec_list = sec_ticker_list(f)
        cik_source = "SEC ticker list"
    except Exception as e:  # noqa: BLE001
        notes.append(f"SEC ticker list: {e}. Set the SEC_USER_AGENT secret (a name and "
                     "contact) if SEC refuses the generic one.")
        sec_list, cik_source = [], ""
    ciks = {norm(t): c for t, c in reversed(sec_list)}  # first listing wins
    sh_active: list[str] = []
    if not ciks or (scored and sum(norm(t) in ciks for t in scored) < 0.5 * len(scored)):
        extra, sh_active = sharadar_tickers()
        if extra:
            for t, c in extra.items():
                ciks.setdefault(norm(t), c)
            cik_source = (cik_source + " and " if cik_source else "") + "Sharadar tickers table"
    if scored:
        stocks, universe = scored, f"scored stocks in {scored_file}"
    else:
        seen, stocks = set(), []
        for t, c in sec_list:
            if c not in seen:
                seen.add(c)
                stocks.append(t)
        where = "SEC's ticker list"
        if not stocks:
            stocks, where = sh_active, "the Sharadar tickers table (active, largest first)"
        stocks = stocks[:args.limit] if args.limit else stocks
        universe = (f"first {len(stocks):,} companies in {where}" if args.limit
                    else f"every company in {where}")
    for t in SPOT:
        if t not in stocks:
            stocks.append(t)

    by_cik: dict[str, tuple[list, str]] = {}
    rows, bases, errors, check = [], Counter(), Counter(), []
    spot_rows = []
    for i, t in enumerate(stocks):
        cik = ciks.get(norm(t))
        if not cik:
            bases["no SEC number"] += 1
            rows.append([t, "", "", "no SEC number", "", ""])
            continue
        if cik not in by_cik:
            by_cik[cik] = results_filings(f, cik, today)
            if not by_cik[cik][1]:
                check += check_rows(by_cik[cik][0], today)
        series, err = by_cik[cik]
        dates = series["report"] if uses_reports(series, today + dt.timedelta(days=1)) \
            else series["release"]
        if err:
            errors[err.split(": ", 1)[-1]] += 1
            est, basis = None, "SEC read failed"
        else:
            est, basis = pick(series, today + dt.timedelta(days=1))
            if est and basis.startswith("usual gap") and not SHOW_USUAL_GAP:
                est, basis = None, f"{basis} (hidden: too rough)"
        bases[basis] += 1
        last = dates[-1].isoformat() if dates else ""
        rows.append([t, cik, est.isoformat() if est else "", basis, last, len(dates)])
        if t in SPOT:
            year_ago = [x for x in dates if est and abs((x + dt.timedelta(days=WEEK52) - est).days) <= 3]
            spot_rows.append([t, last, est.isoformat() if est else "", basis,
                              year_ago[0].isoformat() if year_ago else ""])
        if (i + 1) % 500 == 0:
            print(f"{i + 1:,} of {len(stocks):,} stocks read ({time.time() - t0:,.0f}s)")

    # Per-stock file (stays on the runner).
    next_of = {}
    for k in MARKET:
        nxt = [m["date"] for m in market if m["event"] == k and m["date"] >= today]
        next_of[k] = nxt[0].isoformat() if nxt else ""
    names = {"results": "Results date (expected)", **labels}
    out_rows = []
    for t, cik, est, basis, last, n in rows:
        top = coming_up(d(est) if est else None, market, today)
        slots = []
        for day, ev in top:
            slots += [day.isoformat(), names[ev]]
        slots += [""] * (6 - len(slots))
        out_rows.append([t, cik, est, basis, last, next_of["fed"], next_of["cpi"],
                         next_of["jobs"]] + slots)
    write_csv(RUNNER_OUT / f"coming_up_{today.isoformat()}.csv",
              ["ticker", "cik", "results_date", "results_basis", "last_results_filing",
               "next_fed", "next_cpi", "next_jobs",
               "date_1", "event_1", "date_2", "event_2", "date_3", "event_3"], out_rows)

    # Measured check (aggregate) and spot check (public SEC data).
    errs = [e for e, _ in check]
    def share(pred, xs):
        return f"{100 * sum(1 for x in xs if pred(x)) / len(xs):.0f}%" if xs else ""
    acc = []
    for basis in ["all"] + sorted({b for _, b in check}):
        xs = errs if basis == "all" else [e for e, b in check if b == basis]
        acc.append([basis, len(xs), share(lambda x: x == 0, xs),
                    share(lambda x: abs(x) <= 1, xs), share(lambda x: abs(x) <= 3, xs),
                    share(lambda x: abs(x) <= 7, xs), share(lambda x: abs(x) > 14, xs),
                    f"{statistics.median([abs(x) for x in xs]):.0f}" if xs else ""])
    write_csv(OUT / "results_date_check.csv",
              ["basis", "releases", "exact", "within_1_day", "within_3_days",
               "within_7_days", "off_by_over_14_days", "median_days_off"], acc)
    write_csv(OUT / "spot_check.csv",
              ["ticker", "last_results_filing", "expected_next", "basis",
               "same_quarter_last_year"], spot_rows)

    # Tests.
    with_date = sum(1 for r in rows if r[2])
    has_cik = sum(1 for r in rows if r[1])
    tests = []
    for k, label in labels.items():
        nxt = [m["date"] for m in market if m["event"] == k]
        tests.append((f"{label}: at least one date ahead", bool(nxt),
                      f"next {nxt[0].isoformat()}, {len(nxt)} in the next {MARKET_DAYS} days"
                      if nxt else "none found"))
    for k, (same, only_bls, only_fred) in compare.items():
        tests.append((f"{labels[k]}: BLS and FRED agree", not only_bls and not only_fred,
                      f"{same} dates match; only BLS: {', '.join(map(str, only_bls)) or 'none'}; "
                      f"only FRED: {', '.join(map(str, only_fred)) or 'none'}"))
    tests.append(("Most stocks matched to an SEC number", has_cik >= 0.9 * len(rows),
                  f"{has_cik:,} of {len(rows):,}"))
    # Coverage is measured over stocks that file results with SEC. Most foreign
    # companies file 6-Ks and 20-Fs instead, so they can't get a date this way.
    # Usual-gap dates hidden on purpose (SHOW_USUAL_GAP) count as covered.
    hidden = sum(1 for r in rows if r[3].endswith("(hidden: too rough)"))
    no_filings = sum(1 for r in rows if r[1] and r[3] == "no results filings")
    filers = has_cik - no_filings
    tests.append(("Most stocks that file results with SEC get a date",
                  with_date + hidden >= 0.8 * max(filers, 1),
                  f"{with_date:,} of {filers:,} with a date, plus {hidden:,} hidden as too rough; "
                  f"{no_filings:,} more file no results with SEC"))
    within7 = sum(1 for e in errs if abs(e) <= 7)
    tests.append(("Estimates within a week for most past releases",
                  bool(errs) and within7 >= 0.75 * len(errs),
                  f"{within7:,} of {len(errs):,} releases in the past year"))
    no_past = sum(1 for r in rows if r[2] and d(r[2]) < today)
    tests.append(("No results date before the run date", no_past == 0, f"{no_past} found"))

    # Report.
    L = [f"# Upcoming dates check report", "",
         f"Run: {today.isoformat()}. Written by scripts/upcoming_dates.py in "
         f"{time.time() - t0:,.0f}s ({f.sec_calls:,} SEC requests).", "",
         "## Checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    L += [f"| {n} | {'pass' if ok else 'FAIL'} | {det} |" for n, ok, det in tests]
    L += ["", "## Stocks", "",
          f"- **Stocks:** {len(rows):,} ({universe}, plus the six spot-check companies).",
          f"- **SEC numbers from:** {cik_source or 'nowhere (see notes)'}.",
          "- **Results date basis:** " + ", ".join(f"{b} {n:,}" for b, n in bases.most_common()) + "."]
    if errors:
        L.append("- **SEC read errors:** " + ", ".join(f"{e} {n:,}" for e, n in errors.most_common(5)) + ".")
    L += ["- **Per-stock file:** raw/upcoming/ on the runner (the stock list comes "
          "from the licensed company data).", "",
          "## Measured check of the results date estimate", "",
          f"Each 8-K item 2.02 filed in the past year, estimated {CHECK_LEAD} days before "
          "it from the filings before then. Negative errors mean the estimate was early.", "",
          "| Basis | Releases | Exact | Within 1 day | Within 3 days | Within 7 days | Off by over 14 days | Median days off |",
          "|---|---|---|---|---|---|---|---|"]
    L += ["| " + " | ".join(str(x) for x in a) + " |" for a in acc]
    if errs:
        early = sum(1 for e in errs if e < 0)
        L += ["", f"{early:,} estimates were early and {sum(1 for e in errs if e > 0):,} late."]
    L += ["", "## Spot check", "", "| Stock | Last results filing | Expected next | Basis | Same quarter last year |",
          "|---|---|---|---|---|"]
    L += ["| " + " | ".join(r) + " |" for r in spot_rows]
    L += ["", "## Next market dates", "", "| Date | Event | Time | Source |", "|---|---|---|---|"]
    shown = Counter()
    for m in market:
        if shown[m["event"]] < 4:
            shown[m["event"]] += 1
            L.append(f"| {m['date'].isoformat()} | {labels[m['event']]} | {times[m['event']]} | {m['source']} |")
    if notes:
        L += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "UPCOMING_CHECK_REPORT.md").write_text("\n".join(L) + "\n")
    for n, ok, det in tests:
        print(f"{n}: {'pass' if ok else 'FAIL'} ({det})")
    for n in notes:
        print(f"note: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
