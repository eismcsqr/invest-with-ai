"""Filings data for the first letter-grade test of the stock score
(Kshitij, Dec 23: "agree with filings"), from free SEC data only.

Two tables, for every US tech filer in the eight peer groups
(scripts/new_products.tech_ciks):

1. raw/filings/tenk.csv: one row per 10-K filed from 2009 on.
   - sim: how alike this 10-K's Business and Risk factors sections are to
     last year's (cosine similarity of word counts). A low value is a big
     change ("Lazy prices", Cohen, Malloy and Nguyen; Grove's strategic
     inflection points).
   - n_<family>: mentions of each Strategy rubric family (RUBRIC below) in the
     Business and management's discussion sections, with words, the length
     of those sections, to turn counts into a rate.
2. raw/filings/insider.csv: open-market insider purchases (P) and sales (S)
   from SEC's quarterly insider transaction data sets (Forms 3, 4 and 5,
   2006 on): issuer CIK, owner CIK, transaction date, filing date, code.

No language model reads any text: every count comes from the fixed word
rules below, so a test on past filings can't be helped by hindsight. The
tables stay on the runner and in the workflow's cache; the log shows counts
only. Resumable: NEWFILINGS_MINUTES caps a run, and finished companies and
quarters are skipped next time. raw/filings/complete.txt is written when
both tables are done.

    NEWFILINGS_MINUTES=300 python scripts/filings_signals.py
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import io
import math
import os
import re
import sys
import time
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import new_products as npd           # noqa: E402
import stock_sections as ss          # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "raw" / "filings"
TENK = OUT / "tenk.csv"
TENK_DONE = OUT / "tenk_done.txt"
INSIDER = OUT / "insider.csv"
INSIDER_DONE = OUT / "insider_done.txt"
COMPLETE = OUT / "complete.txt"
FROM = "2009-01-01"
INSIDER_FROM = (2006, 1)
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nd}/{doc}"
INSIDER_URLS = [
    "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip",
    "https://www.sec.gov/files/datastandardsinnovation/data/insider-transactions-data-sets/{q}_form345.zip",
]

# Strategy rubric (Strategy doc, Stock score tab, "Strategy rubric", Dec 23).
# Each family is one question a 10-K can answer; the source of each is named.
RUBRIC = {
    # Helmer (7 Powers) and Morningstar: network effects.
    "network": r"network effects?|(?:developer|partner|app|application) ecosystems?|"
               r"ecosystem of (?:developers|partners|applications|apps)|two-sided|multi-sided|"
               r"marketplaces?|platform effects?",
    # Helmer and Morningstar: switching costs.
    "switching": r"switching costs?|mission[- ]critical|deeply (?:integrated|embedded)|"
                 r"multi-year (?:contracts?|agreements?|subscriptions?)|renewal rates?|"
                 r"retention rates?|net (?:dollar |revenue )?retention|recurring revenues?|"
                 r"subscription revenues?|long-term contracts?",
    # Helmer and Morningstar: scale economies.
    "scale": r"economies of scale|scale advantages?|benefits? of (?:our )?scale|"
             r"largest (?:provider|supplier|manufacturer|vendor|company|player)s?|"
             r"leading (?:market )?share|market leader(?:ship)?|"
             r"low(?:est)?[- ]cost (?:producer|provider|structure)",
    # Helmer (cornered resource, brand) and Morningstar (intangibles).
    "cornered": r"\bpatents?\b|proprietary (?:technolog\w+|software|platforms?|data|algorithms?|"
                r"process\w*)|trade secrets?|exclusive (?:licen[cs]e\w*|rights|agreements?)|"
                r"\bbrands?\b|brand recognition",
    # Thompson (aggregation theory): owning the user relationship.
    "aggregator": r"(?:monthly|daily) active (?:users|people)|\bMAUs?\b|\bDAUs?\b|"
                  r"active (?:users|members|buyers|accounts)|paid (?:subscribers|members|"
                  r"memberships)|free (?:to|of charge for) (?:users|consumers)|self-serve|"
                  r"advertisers",
    # Christensen (disruption) and Helmer (counter-positioning): counts against.
    "disruption": r"lower[- ]cost (?:alternatives?|competitors?|products?)|"
                  r"low[- ]cost (?:alternatives?|competitors?)|open[- ]source (?:alternatives?|"
                  r"software|solutions|offerings)|free (?:alternatives?|offerings)|"
                  r"new business models?|commoditi[sz]\w*|disruptive (?:technolog\w+|"
                  r"innovations?|entrants?|competitors?)",
    # Morningstar and operators: pricing evidence.
    "pricing": r"price increases?|pricing power|premium pric\w*|increased (?:our )?prices|"
               r"raised? (?:our )?prices|higher (?:average )?selling prices",
}
RUBRIC_RE = {k: re.compile(v, re.I) for k, v in RUBRIC.items()}
FAMILIES = list(RUBRIC)
SECTIONS = {
    "business": (r"\bItem\s*1\.?\s*[-–—:.]?\s*Business\b", r"\bItem\s*1A\.?"),
    "risk": (r"\bItem\s*1A\.?\s*[-–—:.]?\s*Risk\s+Factors", r"\bItem\s*(?:1B|2)\.?\s"),
    "mdna": (r"\bItem\s*7\.?\s*[-–—:.]?\s*Management", r"\bItem\s*(?:7A|8)\.?\s"),
}
WORD = re.compile(r"[a-z]{3,}")


# ---------------------------------------------------------------- 10-K text --

def fast_text(body: bytes) -> str:
    """Plain text of a filing's HTML, quickly (tags dropped, entities read)."""
    raw = body.decode("utf-8", "replace")
    raw = re.sub(r"(?is)<ix:header>.*?</ix:header>|<script.*?</script>|<style.*?</style>", " ", raw)
    raw = re.sub(r"(?i)<(?:br|/p|/div|/tr|/li|/h\d|/table)[^>]*>", "\n", raw)
    raw = re.sub(r"<[^>]+>", " ", raw)
    raw = html.unescape(raw).replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in raw.split("\n")]
    return "\n".join(ln for ln in lines if ln)


HEADING = re.compile(r"\n\s*Item\s*\d{1,2}[A-C]?\s*[.:\-–—]?\s", re.I)


def section(text: str, start_rx: str, end_rx: str) -> str:
    """The longest stretch from a heading to its end, cut at any other item
    heading that starts a line (so a table of contents can't swallow the
    whole document)."""
    best = ""
    for m in re.finditer(start_rx, text, re.I):
        rest = text[m.end():]
        e = re.search(end_rx, rest, re.I)
        stop = e.start() if e else 60000
        h = HEADING.search(rest[:stop])
        if h:
            stop = h.start()
        chunk = text[m.start(): m.end() + stop]
        if len(chunk) > len(best):
            best = chunk
    return best


def sections(text: str) -> dict:
    return {k: section(text, a, b) for k, (a, b) in SECTIONS.items()}


def words(text: str) -> Counter:
    return Counter(WORD.findall(text.lower()))


def cosine(a: Counter, b: Counter) -> float | None:
    if not a or not b:
        return None
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else None


def rubric_counts(text: str) -> dict:
    return {k: len(rx.findall(text)) for k, rx in RUBRIC_RE.items()}


def tenk_row(body: bytes, prev: Counter | None) -> tuple[dict, Counter]:
    """Counts for one 10-K and its word counts (for next year's similarity)."""
    sec = sections(fast_text(body))
    sim_text = sec["business"] + "\n" + sec["risk"]
    wc = words(sim_text) if sec["business"] else Counter()
    bus = sec["business"] + "\n" + sec["mdna"]
    row = {"words": len(WORD.findall(bus.lower())),
           "sim": "" if prev is None or not wc else f"{cosine(wc, prev):.4f}"}
    row.update({f"n_{k}": v for k, v in rubric_counts(bus).items()})
    return row, wc


def annual_filings(cik: str) -> list[dict]:
    sub = ss.fetch_json(ss.SUBMISSIONS.format(cik=cik)) or {}
    keys = ["form", "filingDate", "accessionNumber", "primaryDocument"]
    blocks = [sub.get("filings", {}).get("recent", {})]
    for f in sub.get("filings", {}).get("files", []):
        if f.get("filingTo", "9999") >= "2008-01-01":
            blocks.append(ss.fetch_json(npd.OLDER.format(name=f["name"])) or {})
    out = [dict(zip(keys, v)) for b in blocks for v in zip(*(b.get(k, []) for k in keys))]
    out = [r for r in out if r["form"] in ("10-K", "10-KT") and r["filingDate"] >= "2008-01-01"]
    return sorted(out, key=lambda r: r["filingDate"])


def one_company(cik: str) -> list[list]:
    rows, prev = [], None
    for f in annual_filings(cik):
        url = ARCHIVE.format(cik=int(cik), acc_nd=f["accessionNumber"].replace("-", ""),
                             doc=f["primaryDocument"])
        body = npd.fetch_once(url)
        if not body:
            continue
        r, wc = tenk_row(body, prev)
        if wc:
            prev = wc
        if f["filingDate"] < FROM:
            continue          # 2008 10-Ks only set up the first similarity
        rows.append([cik, f["accessionNumber"], f["filingDate"], r["words"], r["sim"]] +
                    [r[f"n_{k}"] for k in FAMILIES])
    return rows


# ---------------------------------------------------------------- insiders --

def quarters(today: dt.date) -> list[str]:
    y, q = INSIDER_FROM
    out = []
    while (y, q) <= (today.year, (today.month - 1) // 3 + 1):
        out.append(f"{y}q{q}")
        y, q = (y, q + 1) if q < 4 else (y + 1, 1)
    return out


def sec_date(s: str) -> str:
    """DD-MON-YYYY to YYYY-MM-DD ('' if unreadable)."""
    try:
        return dt.datetime.strptime(s.strip(), "%d-%b-%Y").date().isoformat()
    except ValueError:
        return ""


def table(zf: zipfile.ZipFile, name: str):
    member = next((n for n in zf.namelist() if n.upper().endswith(name + ".TSV")), None)
    if member is None:
        return
    with zf.open(member) as f:
        rd = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"),
                            delimiter="\t", quoting=csv.QUOTE_NONE)
        yield from rd


def insider_rows(blob: bytes, ciks: set) -> list[list]:
    """Open-market purchases and sales by insiders of the given issuers."""
    zf = zipfile.ZipFile(io.BytesIO(blob))
    subs = {}
    for r in table(zf, "SUBMISSION"):
        c = (r.get("ISSUERCIK") or "").strip().zfill(10)
        if c in ciks and (r.get("DOCUMENT_TYPE") or "").strip() in ("4", "4/A", "5", "5/A"):
            subs[r["ACCESSION_NUMBER"]] = (c, sec_date(r.get("FILING_DATE", "")))
    owners = {}
    for r in table(zf, "REPORTINGOWNER"):
        a = r["ACCESSION_NUMBER"]
        if a in subs and a not in owners:
            owners[a] = (r.get("RPTOWNERCIK") or "").strip()
    out = []
    for r in table(zf, "NONDERIV_TRANS"):
        a = r["ACCESSION_NUMBER"]
        code = (r.get("TRANS_CODE") or "").strip().upper()
        if a not in subs or code not in ("P", "S"):
            continue
        d = sec_date(r.get("TRANS_DATE", ""))
        if not d:
            continue
        c, filed = subs[a]
        out.append([c, owners.get(a, ""), d, filed or d, code])
    return out


def build_insiders(ciks: set, deadline: float) -> tuple[int, int]:
    done = set(INSIDER_DONE.read_text().split()) if INSIDER_DONE.exists() else set()
    todo = [q for q in quarters(dt.date.today()) if q not in done]
    head = not INSIDER.exists()
    n = 0
    with INSIDER.open("a", newline="") as fh, INSIDER_DONE.open("a") as dh:
        w = csv.writer(fh)
        if head:
            w.writerow(["issuer_cik", "owner_cik", "trans_date", "filed", "code"])
        for q in todo:
            if time.time() > deadline:
                break
            blob = None
            for u in INSIDER_URLS:
                blob = npd.fetch_once(u.format(q=q))
                if blob:
                    break
            if blob is None:
                if q >= quarters(dt.date.today())[-1]:
                    continue        # this quarter's file isn't out yet
                print(f"{q}: no insider file found", flush=True)
                continue
            rows = insider_rows(blob, ciks)
            w.writerows(rows)
            dh.write(q + "\n")
            fh.flush()
            dh.flush()
            n += len(rows)
    left = [q for q in quarters(dt.date.today())[:-1]
            if q not in set(INSIDER_DONE.read_text().split())]
    return n, len(left)


# -------------------------------------------------------------------- run --

def build_tenk(ciks: list, deadline: float) -> tuple[int, int, int]:
    done = set(TENK_DONE.read_text().split()) if TENK_DONE.exists() else set()
    todo = [c for c in ciks if c not in done]
    head = not TENK.exists()
    finished = n = errors = 0
    with TENK.open("a", newline="") as fh, TENK_DONE.open("a") as dh, \
            ThreadPoolExecutor(max_workers=8) as pool:
        w = csv.writer(fh)
        if head:
            w.writerow(["cik", "accession", "filed", "words", "sim"] +
                       [f"n_{k}" for k in FAMILIES])
        it, running, stop = iter(todo), {}, False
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
                    finished += 1
                    n += len(rows)
                    if finished == 20 or finished % 100 == 0:
                        with_sim = sum(1 for r in rows if r[4] != "")
                        print(f"10-Ks: {finished:,} companies, {n:,} filings "
                              f"(last company: {with_sim} with a similarity)", flush=True)
                except Exception:           # noqa: BLE001 - counted, retried next run
                    errors += 1
                break
            fh.flush()
            dh.flush()
            if time.time() > deadline and not stop:
                stop = True
                print("time budget reached; stopping after the companies in flight", flush=True)
    left = [c for c in ciks if c not in set(TENK_DONE.read_text().split())]
    return n, errors, len(left)


def main() -> int:
    budget = float(os.environ.get("NEWFILINGS_MINUTES", "300")) * 60
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    ciks = npd.tech_ciks()
    print(f"{len(ciks):,} tech filers", flush=True)
    n_ins, q_left = build_insiders(set(ciks), t0 + budget)
    print(f"insider trades: {n_ins:,} added this run; {q_left} quarters left", flush=True)
    n_k, err, c_left = build_tenk(ciks, t0 + budget)
    print(f"10-Ks: {n_k:,} filings added this run, {err} errors; {c_left:,} companies left",
          flush=True)
    if q_left == 0 and c_left == 0:
        COMPLETE.write_text(f"{dt.date.today()} {len(ciks)} companies\n")
        print("all filings data done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
