"""Views lane data, phase 4 of the stock score plan (Kshitij, Dec 23: "we also
need to understand their sentiments"): dated forward claims by company
leaders, from free SEC filings only.

For every US tech filer in the eight peer groups (new_products.tech_ciks),
every earnings release (8-K Item 2.02, exhibit 99.1) filed from 2009 on is
read once, and three tables are built:

1. raw/views/claims.csv: revenue guidance for the quarter in progress, as a
   range in dollars (cik, accession, filed, low, high). Only sentences with
   a forward verb (expect, anticipate, outlook, guidance...) and no past
   tense count, so reported results aren't read as claims.
2. raw/views/tone.csv: per release, the chief executive quoted in it (if a
   quote names one), its length in words, and counts of fixed word lists:
   confident, cautious and promotional words (TONE below).
3. raw/views/actuals.csv: quarterly revenue as first reported to SEC (XBRL
   company facts): cik, quarter end, value, date filed. A fourth quarter is
   the year less the first three when only the year was reported.
   raw/views/names.csv: cik and the company's SEC name.

No language model reads any text: every claim and count comes from the fixed
rules below, so a test on past releases can't be helped by hindsight. The
tables stay on the runner and in the workflow's cache; the log shows counts
only. Resumable: VIEWS_MINUTES caps a run, companies already done are
skipped, and raw/views/complete.txt is written when every company is done.

    VIEWS_MINUTES=300 python scripts/views_signals.py
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "raw" / "views"
CLAIMS = OUT / "claims.csv"
TONE_CSV = OUT / "tone.csv"
ACTUALS = OUT / "actuals.csv"
NAMES = OUT / "names.csv"
TEXTS = OUT / "text"                 # one gzip JSON-lines file per company
DONE = OUT / "done_ciks.txt"
COMPLETE = OUT / "complete.txt"
REFRESH_FILE = ROOT / "config" / "refresh_views.txt"   # a date: read every filing again
REFRESHED = OUT / "refreshed.txt"
FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
REVENUE_TAGS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax"]

# ---------------------------------------------------------------- guidance --

FORWARD = re.compile(r"\b(expects?|expected|anticipates?|anticipated|outlook|guidance|"
                     r"forecasts?|projects?|projected|estimates?|targets?)\b", re.I)
PAST = re.compile(r"\b(was|were|reported|grew|increased|decreased|declined|totaled|"
                  r"compared (?:to|with) revenue)\b", re.I)
REVENUE = re.compile(r"\b(?:total |net )?(?:revenues?|net sales|sales)\b", re.I)
QUARTER = re.compile(r"\b(quarter|Q[1-4])\b", re.I)
YEAR_ONLY = re.compile(r"\b(full[- ]year|fiscal (?:year|20\d\d)|for the year|annual)\b", re.I)
MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|thousand|[BMK]\b)?", re.I)
RANGE_GLUE = re.compile(r"^\s*(?:billion|million|thousand)?\s*(?:to|and|-|–|—)\s*$", re.I)
PLUS_MINUS = re.compile(r"\s*,?\s*(?:plus or minus|\+/-|±)\s*(\d+(?:\.\d+)?)\s*%", re.I)
OUTLOOK_HEAD = re.compile(r"\b(outlook|guidance|expects?|expected|anticipates?)\b", re.I)
SCALE = {"billion": 1e9, "b": 1e9, "million": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3}


def money(m: re.Match, unit: str | None) -> float:
    v = float(m.group(1).replace(",", ""))
    u = (m.group(2) or unit or "").lower()
    return v * SCALE.get(u, 1.0)


def guidance(sentence: str, before: str = "") -> tuple[float, float] | None:
    """(low, high) revenue guidance for the quarter in progress, or None.
    before: the text just ahead of the sentence, for guidance listed under
    an outlook heading that names the quarter ("Outlook for the third
    quarter: Revenue is expected to be...")."""
    heading = bool(OUTLOOK_HEAD.search(before)) and bool(QUARTER.search(before))
    if not (FORWARD.search(sentence) and REVENUE.search(sentence)
            and (QUARTER.search(sentence) or heading)) or PAST.search(sentence):
        return None
    if YEAR_ONLY.search(sentence) and not re.search(r"\bquarter\b", sentence, re.I):
        return None
    if YEAR_ONLY.search(sentence + " " + before[-150:]) and not QUARTER.search(sentence) \
            and not re.search(r"\bquarter\b", before[-150:], re.I):
        return None
    rv = REVENUE.search(sentence)
    tail = sentence[rv.end():]
    ms = list(MONEY.finditer(tail))
    if not ms:
        return None
    a = ms[0]
    if a.start() > 120:
        return None
    if len(ms) > 1 and RANGE_GLUE.match(tail[a.end():ms[1].start()]):
        b = ms[1]
        unit = b.group(2) or a.group(2)
        lo, hi = money(a, unit), money(b, unit)
    elif (pm := PLUS_MINUS.match(tail[a.end():])):
        mid, band = money(a, None), float(pm.group(1)) / 100
        lo, hi = mid * (1 - band), mid * (1 + band)
    elif re.search(r"\b(approximately|about|around|roughly|to be|of)\s*$", tail[:a.start()], re.I):
        lo = hi = money(a, None)
    else:
        return None
    if lo <= 0 or hi < lo or lo < 1e6:
        return None
    return lo, hi


# -------------------------------------------------------------------- tone --

TONE = {
    "confident": r"\bconfident\b|\bconfidence\b|\bstrong demand\b|\bmomentum\b|\baccelerat\w*|"
                 r"\brecord\b|\brobust\b|\boutperform\w*",
    "cautious": r"\buncertain\w*|\bchalleng\w*|\bheadwinds?\b|\bsoftness\b|\bweak\w*|"
                r"\bcautious\w*|\bdifficult\b|\bslowdown\b|\bmacroeconomic\b",
    "promo": r"\bunprecedented\b|\brevolutionary\b|\btransformational\b|\bgame[- ]chang\w*|"
             r"\bincredible\b|\bextraordinary\b|\bamazing\b|\bphenomenal\b|\btremendous\b|"
             r"\bbest[- ]in[- ]class\b|\bworld[- ]class\b|\bgroundbreaking\b|\bunparalleled\b",
}
TONE_RE = {k: re.compile(v, re.I) for k, v in TONE.items()}
WORDS = re.compile(r"[A-Za-z]{2,}")
NAME = r"((?:[A-Z][a-z]+|[A-Z]\.)(?:[- ][A-Z]\.?)?(?:\s+[A-Z][a-z]+)?\s+[A-Z][A-Za-z'’-]+)"
CEO_TITLE = r"(?i:chief executive officer|ceo)"
SAID = r"(?i:said)"
CEO_PATTERNS = [   # the name part is case-sensitive, so "and President" isn't a name
    re.compile(r"\b" + SAID + r"\s+(?:[A-Z][\w&.'’-]*\s+){0,4}?(?:(?i:chair(?:man|woman)?|president|founder)"
               r"(?:,)?\s+(?i:and\s+)?)*" + CEO_TITLE
               + r"(?:\s+(?i:and)\s+(?i:president|chair(?:man|woman)?))?\s+(?:Dr\.\s+)?" + NAME),
    re.compile(r"[\"”]\s*,?\s*" + SAID + r"\s+" + NAME + r"\s*,[^.\"“”]{0,120}?" + CEO_TITLE),
    re.compile(r"\b" + SAID + r"\s+" + NAME + r"\s*,[^.\"“”]{0,120}?" + CEO_TITLE),
    re.compile(NAME + r"\s*,[^.\"“”]{0,120}?" + CEO_TITLE + r"[^.\"“”]{0,60}?,\s*" + SAID + r"\b"),
]


OTHER_TITLE = re.compile(r"chief financial|\bcfo\b|chief operating|\bcoo\b|chief technology|"
                         r"\bcto\b|chief marketing|\bcmo\b|vice president", re.I)


def ceo_name(text: str) -> str:
    for rx in CEO_PATTERNS:
        for m in rx.finditer(text):
            if OTHER_TITLE.search(m.group(0)):
                continue                 # a finance or operating chief, not the CEO
            name = re.sub(r"\s+", " ", m.group(1)).strip()
            if name.split()[0].lower() not in {"the", "our", "we", "said", "chief"}:
                return name
    return ""


def tone(text: str) -> dict:
    out = {k: len(rx.findall(text)) for k, rx in TONE_RE.items()}
    out["words"] = len(WORDS.findall(text))
    return out


def read_release(text: str) -> tuple[list, dict]:
    """([(low, high)], tone counts with ceo) from one release's text."""
    import stock_sections as ss
    claims = []
    pos = 0
    for s in ss.sentences(text):
        at = text.find(s[:40], pos)
        if at >= 0:
            pos = at
        if 30 <= len(s) <= 600:
            g = guidance(s, text[max(0, pos - 400):pos])
            if g:
                claims.append(g)
    t = tone(text)
    t["ceo"] = ceo_name(text)
    return claims[:1], t


# ----------------------------------------------------------------- actuals --

def quarterly_revenue(facts: dict) -> list[tuple[str, float, str]]:
    """[(quarter end, value, date filed)] as first reported; a fourth
    quarter is the year less three quarters when only the year is there."""
    usg = facts.get("facts", {}).get("us-gaap", {})
    q, years = {}, {}
    for tag in REVENUE_TAGS:
        for f in usg.get(tag, {}).get("units", {}).get("USD", []):
            try:
                s = dt.date.fromisoformat(f["start"])
                e = dt.date.fromisoformat(f["end"])
            except (KeyError, ValueError):
                continue
            days = (e - s).days
            filed = f.get("filed", "")
            if 80 <= days <= 100:
                cur = q.get(f["end"])
                if cur is None or filed < cur[1] or (filed == cur[1] and cur[2] > REVENUE_TAGS.index(tag)):
                    q[f["end"]] = (float(f["val"]), filed, REVENUE_TAGS.index(tag), f["start"])
            elif 350 <= days <= 380:
                cur = years.get(f["end"])
                if cur is None or filed < cur[1]:
                    years[f["end"]] = (float(f["val"]), filed, f["start"])
    out = {e: (v, fl) for e, (v, fl, _, _) in q.items()}
    for e, (v, fl, start) in years.items():
        if e in out:
            continue
        inside = [x for x in q.items() if start <= x[1][3] and x[0] < e]
        if len(inside) == 3:
            out[e] = (v - sum(x[1][0] for x in inside), fl)
    return sorted((e, v, fl) for e, (v, fl) in out.items())


# -------------------------------------------------------------- companies --

def save_texts(cik: str, texts: list) -> None:
    import gzip
    TEXTS.mkdir(parents=True, exist_ok=True)
    with gzip.open(TEXTS / f"{cik}.jsonl.gz", "wt", encoding="utf-8") as fh:
        for acc, filed, text in texts:
            fh.write(json.dumps({"accession": acc, "filed": filed, "text": text}) + "\n")


def load_texts(path: Path) -> list:
    import gzip
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def rows_from_texts(cik: str, texts: list) -> tuple[list, list]:
    claims, tones = [], []
    for r in texts:
        cl, t = read_release(r["text"])
        for lo, hi in cl:
            claims.append([cik, r["accession"], r["filed"], f"{lo:.0f}", f"{hi:.0f}"])
        tones.append([cik, r["accession"], r["filed"], t["ceo"], t["words"], t["confident"],
                      t["cautious"], t["promo"]])
    return claims, tones


def ceo_snippet(text: str) -> str:
    """The text a chief executive name was read from (for checking a name)."""
    for rx in CEO_PATTERNS:
        for m in rx.finditer(text):
            if not OTHER_TITLE.search(m.group(0)):
                return m.group(0)[:200]
    return ""


def reread() -> int:
    """Rebuild claims and tone from the saved release texts, with no download
    (VIEWS_REREAD=1), after a change to the reading rules. VIEWS_DEBUG_CIKS
    (comma-separated) prints where the name in the latest releases of those
    public filers was read from."""
    for c in filter(None, os.environ.get("VIEWS_DEBUG_CIKS", "").split(",")):
        p = TEXTS / f"{c.strip()}.jsonl.gz"
        if p.exists():
            for r in sorted(load_texts(p), key=lambda r: r["filed"])[-2:]:
                print(f"name check {c} {r['filed']}: {ceo_snippet(r['text'])!r}", flush=True)
        else:
            print(f"name check {c}: no saved texts ({', '.join(x.name for x in list(TEXTS.glob('*'))[:3])})", flush=True)
    files = sorted(TEXTS.glob("*.jsonl.gz"))
    n_c = n_t = 0
    with CLAIMS.open("w", newline="") as fc, TONE_CSV.open("w", newline="") as ft:
        wc, wt = csv.writer(fc), csv.writer(ft)
        wc.writerow(["cik", "accession", "filed", "low", "high"])
        wt.writerow(["cik", "accession", "filed", "ceo", "words", "confident", "cautious", "promo"])
        for p in files:
            cl, tn = rows_from_texts(p.name.split(".")[0], load_texts(p))
            wc.writerows(cl)
            wt.writerows(tn)
            n_c += len(cl)
            n_t += len(tn)
    print(f"reread {len(files):,} companies: {n_t:,} releases, {n_c:,} claims", flush=True)
    return 0


def one_company(cik: str) -> tuple[list, list, list, str]:
    import new_products as npd
    texts = []
    for f in npd.earnings_filings(cik):
        acc = f["accessionNumber"]
        body = npd.fetch_once(npd.FULL_TXT.format(cik=int(cik), acc_nd=acc.replace("-", ""),
                                                  acc=acc))
        if not body:
            continue
        text = npd.release_text(body)
        if not text:
            continue
        texts.append((acc, f["filingDate"], text))
    save_texts(cik, texts)
    claims, tones = rows_from_texts(cik, [{"accession": a, "filed": fd, "text": t}
                                          for a, fd, t in texts])
    acts, name = [], ""
    body = npd.fetch_once(FACTS.format(cik=int(cik)))
    if body:
        try:
            facts = json.loads(body)
            name = facts.get("entityName", "") or ""
            acts = [[cik, e, f"{v:.0f}", fl] for e, v, fl in quarterly_revenue(facts)]
        except ValueError:
            pass
    return claims, tones, acts, name


def start_refresh() -> str | None:
    """A new date in config/refresh_views.txt starts a full read of every
    company's filings, to pick up quarters filed since the last read."""
    want = REFRESH_FILE.read_text().strip() if REFRESH_FILE.exists() else ""
    have = REFRESHED.read_text().strip() if REFRESHED.exists() else ""
    if not want or want == have:
        return None
    if not DONE.exists() or not COMPLETE.exists():
        return want                     # a refresh already under way: carry on
    for p in (DONE, COMPLETE, CLAIMS, TONE_CSV, ACTUALS, NAMES):
        p.unlink(missing_ok=True)
    print(f"refresh {want}: reading every company's filings again", flush=True)
    return want


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    refresh = start_refresh()
    if refresh is None and os.environ.get("VIEWS_REREAD") == "1" and TEXTS.exists():
        return reread()
    import new_products as npd
    budget = float(os.environ.get("VIEWS_MINUTES", "300")) * 60
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    ciks = npd.tech_ciks()
    todo = [c for c in ciks if c not in done]
    print(f"{len(ciks):,} tech filers; {len(done):,} done before; {len(todo):,} to read",
          flush=True)
    files = {CLAIMS: ["cik", "accession", "filed", "low", "high"],
             TONE_CSV: ["cik", "accession", "filed", "ceo", "words", "confident", "cautious", "promo"],
             ACTUALS: ["cik", "end", "value", "filed"], NAMES: ["cik", "name"]}
    handles = {}
    for p, head in files.items():
        new = not p.exists()
        handles[p] = p.open("a", newline="")
        if new:
            csv.writer(handles[p]).writerow(head)
    w = {p: csv.writer(h) for p, h in handles.items()}
    n_claims = n_rel = n_ceo = finished = errors = 0
    with DONE.open("a") as dh, ThreadPoolExecutor(max_workers=8) as pool:
        it = iter(todo)
        running = {}
        stop = False
        while True:
            while not stop and len(running) < 16:
                if time.time() - t0 > budget:
                    stop = True
                    break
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
                    cl, tn, ac, name = fut.result()
                except Exception as e:          # noqa: BLE001
                    errors += 1
                    print(f"error ({type(e).__name__})", flush=True)
                    continue
                w[CLAIMS].writerows(cl)
                w[TONE_CSV].writerows(tn)
                w[ACTUALS].writerows(ac)
                w[NAMES].writerow([c, name])
                for h in handles.values():
                    h.flush()
                dh.write(c + "\n")
                dh.flush()
                finished += 1
                n_claims += len(cl)
                n_rel += len(tn)
                n_ceo += sum(1 for r in tn if r[3])
                if finished == 20 or finished % 100 == 0:
                    print(f"{finished:,} companies, {n_rel:,} releases, {n_claims:,} guidance "
                          f"claims, {100 * n_ceo / max(1, n_rel):.0f}% name a chief executive "
                          f"({time.time() - t0:,.0f}s)", flush=True)
                break
    for h in handles.values():
        h.close()
    left = len(todo) - finished
    print(f"this run: {finished:,} companies, {n_rel:,} releases, {n_claims:,} claims, "
          f"{errors} errors; {left:,} companies left", flush=True)
    if left == errors:            # every company read, or failing every time
        COMPLETE.write_text(dt.date.today().isoformat() + "\n")
        if refresh:
            REFRESHED.write_text(refresh + "\n")
        print("all views data done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
