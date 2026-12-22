"""New products signal for the stock score (round three, try 7): how much of
each earnings release talks about new products, from free SEC filings.

For each US tech filer (the eight tech peer groups, scripts/score_design_check.py),
every 8-K with Item 2.02 (results of operations) filed from 2009 on: its
press release (exhibit 99.1, or the first exhibit 99) is read from the
filing's full text, split into sentences, and two numbers are kept:

- sentences: plain sentences in the release (40 to 500 characters), leaving
  out cautionary language (could, may, risks, forward-looking...) and results
  boilerplate (financial results, earnings, conference call, GAAP...).
- new: how many of those use the stock page's "New products" words
  (scripts/stock_sections.py DIRECTIONS: introduced, launched, new products,
  next-generation, unveiled, rolled out...).

Rows go to raw/newprod/releases.csv (CIK, accession, filing date, sentences,
new). They come from public SEC filings only, but stay on the runner and in
the workflow's cache like the other per-company results; the log shows
counts only. The run stops cleanly after NEWPROD_MINUTES and picks up where
it left off next time (companies already done are skipped). When every
company is done it writes raw/newprod/complete.txt.

    NEWPROD_MINUTES=300 python scripts/new_products.py
"""
from __future__ import annotations

import csv
import datetime as dt
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stock_sections as ss          # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "raw" / "newprod"
RELEASES = OUT / "releases.csv"
DONE = OUT / "done_ciks.txt"
COMPLETE = OUT / "complete.txt"
FROM = "2009-01-01"
FULL_TXT = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nd}/{acc}.txt"
OLDER = "https://data.sec.gov/submissions/{name}"
SCALE = {"6 - mega": 6, "5 - large": 5, "4 - mid": 4, "3 - small": 3, "2 - micro": 2,
         "1 - nano": 1}

NEW = ss.DIRECTION_RE["New products"]
BOILER = re.compile(r"\b(financial results|results (?:for|of)|quarterly results|earnings|"
                    r"conference call|webcast|press release|non-GAAP|GAAP|dividend|"
                    r"share repurchase|guidance|outlook for)\b", re.I)
DOC = re.compile(r"<DOCUMENT>(.*?)</DOCUMENT>", re.S | re.I)
TYPE = re.compile(r"<TYPE>\s*([^\s<]+)", re.I)
TEXT = re.compile(r"<TEXT>(.*?)</TEXT>", re.S | re.I)


# ------------------------------------------------------------ the counting --

def release_text(full: bytes) -> str | None:
    """The press release in a filing's full text: exhibit 99.1, else the
    first exhibit 99. None when the filing has none."""
    raw = full.decode("utf-8", "replace")
    best, rank = None, 9
    for m in DOC.finditer(raw):
        body = m.group(1)
        t = TYPE.search(body)
        if not t:
            continue
        typ = t.group(1).upper()
        if not typ.startswith("EX-99"):
            continue
        r = 0 if re.fullmatch(r"EX-99(\.0?1)?", typ) else 1
        if r < rank:
            tx = TEXT.search(body)
            if tx:
                best, rank = tx.group(1), r
    if best is None:
        return None
    return ss.page_text(best.encode("utf-8"))


def count(text: str) -> tuple[int, int]:
    """(plain sentences, of them about new products)."""
    n = k = 0
    for s in ss.sentences(text):
        if not 40 <= len(s) <= 500 or ss.HEDGE.search(s) or BOILER.search(s):
            continue
        n += 1
        k += bool(NEW.search(s))
    return n, k


# -------------------------------------------------------------- companies --

def fetch_once(url: str, tries: int = 4) -> bytes | None:
    """GET within SEC's rate limit (shared with stock_sections.fetch), with
    retries, and no disk cache: each release is read once."""
    import gzip
    import urllib.error
    import urllib.request
    last = ""
    for attempt in range(tries):
        with ss._lock:
            wait = ss._last[0] + 0.125 - time.time()
            if wait > 0:
                time.sleep(wait)
            ss._last[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": ss.user_agent(),
                                                   "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
            return body
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code == 404:
                return None
        except Exception as e:       # noqa: BLE001 - retried, then reported
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 ** attempt)
    raise RuntimeError(f"{url}: {last}")


def tech_ciks() -> list[str]:
    """CIKs of US common stocks in the eight tech peer groups, priced since
    2010, MVP list first, then by size."""
    import company_measures as cm
    import edgar_compare as ec
    import score_design_check as dc
    cik_map, _ = ec.sharadar_ciks()
    of = {t: c for c, ts in cik_map.items() for t in ts}
    mvpg = dc.mvp_groups()
    header, rows = cm.open_rows(cm.find_table("tickers"))
    ix = {h: i for i, h in enumerate(header)}
    best = {}
    for r in rows:
        if len(r) < len(header):
            continue
        if r[ix["table"]].strip().lower() not in ("fundamentals", "sf1"):
            continue
        cat = r[ix["category"]].strip().lower()
        if "common" not in cat or "adr" in cat or "canadian" in cat:
            continue
        t = r[ix["ticker"]]
        if t not in of or not dc.group8(t, r[ix["siccode"]], mvpg):
            continue
        last = r[ix["lastpricedate"]] if "lastpricedate" in ix else ""
        if last and last < "2010-01-01":
            continue
        scale = SCALE.get(r[ix["scalemarketcap"]].strip().lower(), 0) if "scalemarketcap" in ix else 0
        pri = (0 if t in mvpg else 1, -scale)
        c = of[t]
        if c not in best or pri < best[c]:
            best[c] = pri
    return [c for c, _ in sorted(best.items(), key=lambda kv: (kv[1], kv[0]))]


def earnings_filings(cik: str) -> list[dict]:
    """8-Ks with Item 2.02 filed from 2009 on, from SEC's submissions data
    (recent filings plus the older pages)."""
    sub = ss.fetch_json(ss.SUBMISSIONS.format(cik=cik)) or {}
    keys = ["form", "filingDate", "accessionNumber", "items"]
    blocks = [sub.get("filings", {}).get("recent", {})]
    for f in sub.get("filings", {}).get("files", []):
        if f.get("filingTo", "9999") >= FROM:
            blocks.append(ss.fetch_json(OLDER.format(name=f["name"])) or {})
    out = []
    for b in blocks:
        for vals in zip(*(b.get(k, []) for k in keys)):
            r = dict(zip(keys, vals))
            if r["form"] in ("8-K", "8-K/A") and "2.02" in (r.get("items") or "") \
                    and r["filingDate"] >= FROM:
                out.append(r)
    return out


def one_company(cik: str) -> list[list]:
    rows = []
    for f in earnings_filings(cik):
        acc = f["accessionNumber"]
        body = fetch_once(FULL_TXT.format(cik=int(cik), acc_nd=acc.replace("-", ""), acc=acc))
        if not body:
            continue
        text = release_text(body)
        if not text:
            continue
        n, k = count(text)
        rows.append([cik, acc, f["filingDate"], n, k])
    return rows


# -------------------------------------------------------------------- run --

def main() -> int:
    budget = float(os.environ.get("NEWPROD_MINUTES", "300")) * 60
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    ciks = tech_ciks()
    todo = [c for c in ciks if c not in done]
    print(f"{len(ciks):,} tech filers; {len(done):,} done before; {len(todo):,} to read",
          flush=True)
    new_rows = errors = finished = with_new = sent = 0
    write_head = not RELEASES.exists()
    with RELEASES.open("a", newline="") as fh, DONE.open("a") as dh, \
            ThreadPoolExecutor(max_workers=8) as pool:
        w = csv.writer(fh)
        if write_head:
            w.writerow(["cik", "accession", "filed", "sentences", "new"])
        it = iter(todo)
        running = {}
        stop = False
        while True:
            while not stop and len(running) < 16:
                c = next(it, None)
                if c is None:
                    stop = True
                    break
                running[pool.submit(one_company, c)] = c
            if not running:
                break
            for fut in as_completed(list(running)):
                c = running.pop(fut)
                try:
                    rows = fut.result()
                    w.writerows(rows)
                    dh.write(c + "\n")
                    new_rows += len(rows)
                    with_new += sum(1 for r in rows if r[4] > 0)
                    sent += sum(r[3] for r in rows)
                    finished += 1
                    if finished == 20 or finished % 100 == 0:
                        print(f"{finished:,} companies read, {new_rows:,} releases, "
                              f"{sent / max(1, new_rows):.0f} plain sentences a release, "
                              f"{100 * with_new / max(1, new_rows):.0f}% with a new-product "
                              f"sentence ({time.time() - t0:,.0f}s)", flush=True)
                except Exception:           # noqa: BLE001 - counted, retried next run
                    errors += 1
                break
            fh.flush()
            dh.flush()
            if time.time() - t0 > budget and not stop:
                stop = True
                print("time budget reached; stopping after the companies in flight",
                      flush=True)
    done = set(DONE.read_text().split())
    left = [c for c in ciks if c not in done]
    print(f"this run: {finished:,} companies, {new_rows:,} releases, {errors:,} errors; "
          f"{len(left):,} companies left", flush=True)
    if not left:
        COMPLETE.write_text(f"{dt.date.today()} {len(ciks)} companies\n")
        print("all companies done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
