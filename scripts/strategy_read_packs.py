"""Evidence packs for the Strategy reading (Kshitij, Dec 23: read each 10-K
for real strategy, not word counts).

For each company on the MVP list (config/mvp_list.csv), every 10-K filed
from 2009 on becomes one short evidence pack that a reader grades against the
Strategy reading guide (eight questions from Helmer, Thompson, Christensen,
Grove and Morningstar; guide kept with the grades in the project files).

A pack holds only what that one 10-K said, so a grade dated at the filing
date uses nothing that came later:
  - the opening of Item 1 (Business);
  - paragraphs from Item 1, Item 1A and Item 7 picked for the eight questions
    (numbers kept);
  - reported figures from that filing's own XBRL (this year and last year).

Each pack is written twice: masked (company name, former names and tickers
become "the Company"; calendar years become [Y0], [Y-1], ... relative to the
fiscal year) and named (as filed), so the masked-vs-named hindsight check can
run. Free SEC data only. Packs go to raw/strategy_packs and leave the runner
as a short-lived workflow artifact; nothing per company is committed.

    STRATEGY_MINUTES=240 python scripts/strategy_read_packs.py
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stock_sections as ss          # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "raw" / "strategy_packs"
FROM = "2009-01-01"
OLDER = "https://data.sec.gov/submissions/{name}"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nd}/{doc}"
PACK_WORDS = 2600          # picked paragraphs (the overview comes on top)
OVERVIEW_WORDS = 350
PARA_MAX_WORDS = 160

SECTIONS = {
    "business": (r"\bItem\s*1\.?\s*[-–—:.]?\s*Business\b", r"\n\s*Item\s*1A\b"),
    "risk": (r"\bItem\s*1A\.?\s*[-–—:.]?\s*Risk\s+Factors", r"\n\s*Item\s*(?:1B|1C|2)\b"),
    "mdna": (r"\bItem\s*7\.?\s*[-–—:.]?\s*Management", r"\n\s*Item\s*(?:7A|8)\b"),
}
HEADING = re.compile(r"\n\s*Item\s*\d{1,2}[A-C]?\s*[.:\-–—]?\s", re.I)

# Topics the eight questions need. A paragraph is picked for the evidence it
# may hold; the reader, not these rules, judges it.
TOPICS = {
    "network": r"network effect|ecosystem|developers?\b|partners?\b|marketplace|two-sided|"
               r"third-party (?:apps|applications|sellers|developers)|platform",
    "switching": r"retention|renewal|recurring|subscription|multi-year|remaining performance "
                 r"obligation|backlog|deferred revenue|installed base|switching|mission[- ]critical|"
                 r"long-term (?:contracts?|agreements?)|design wins?",
    "scale": r"market share|share of (?:the )?market|largest|leading|economies of scale|scale\b|"
             r"volume|utilization|cost per|unit cost",
    "unique": r"patent|licens|proprietary|trade secret|exclusive|brand|intellectual property|royalt",
    "users": r"active (?:users|people|accounts|buyers|members)|subscribers|members|paid "
             r"memberships|advertis|daily active|monthly active|customers? (?:count|grew|increased)",
    "pricing": r"price increase|pricing|average selling price|\bASPs?\b|prices|premium|mix",
    "disruption": r"low(?:er)?[- ]cost|open[- ]source|free (?:alternatives?|products?|offerings?)|"
                  r"commoditi|price (?:declines?|erosion|pressure|competition)|new entrants?|"
                  r"disrupt|alternative (?:technolog|business model)",
    "turning": r"restructur|exit(?:ed|ing)?\b|divest|discontinu|transition|shift(?:ed|ing)? (?:to|from|"
               r"toward)|new segment|reorgani[sz]|declin|wind down|acquisition of",
    "drivers": r"\b(?:increas|decreas|grew|growth|declin|rose|fell)\w*\b.{0,120}(?:primarily|mainly|"
               r"driven|due to|reflect|attributable)",
}
TOPIC_RE = {k: re.compile(v, re.I) for k, v in TOPICS.items()}
NUMBER = re.compile(r"\d+(?:\.\d+)?\s?%|\$\s?\d|\d{1,3}(?:,\d{3})+|\b\d+(?:\.\d+)?\s?(?:million|billion)\b",
                    re.I)
BOILER = re.compile(r"forward-looking statements|safe harbor|incorporated (?:herein )?by reference|"
                    r"table of contents|indicate by check mark|aggregate market value|"
                    r"securities registered pursuant|commission file number|large accelerated filer", re.I)
YEAR = re.compile(r"(?<![\d,.$])(19[89]\d|20[0-3]\d)(?!\d|,\d)")
SUFFIX = re.compile(r"[\s,]+(?:inc|incorporated|corp|corporation|co|company|ltd|limited|plc|n\.?v|"
                    r"s\.?a|ag|llc|l\.?p|holdings?|group|technologies|technology|the)\.?$", re.I)
GENERIC_FIRST = {"applied", "advanced", "analog", "international", "texas", "general", "global",
                 "super", "micro", "first", "united", "american", "western", "digital", "motorola",
                 "the", "lam", "on", "teradyne", "arista"}
COMMON_TICKERS = {"NOW", "GEN", "ALL", "IT", "ON", "Q", "TEL", "FLEX", "META", "DELL", "JBL"}

# This filing's own XBRL facts (accession match), current and prior year.
FACT_TAGS = [
    ("Revenue", ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                 "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
                 "SalesRevenueGoodsNet", "SalesRevenueServicesNet"], "dur"),
    ("Gross profit", ["GrossProfit"], "dur"),
    ("Cost of revenue", ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"], "dur"),
    ("R&D", ["ResearchAndDevelopmentExpense",
             "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"], "dur"),
    ("Sales and admin", ["SellingGeneralAndAdministrativeExpense"], "dur"),
    ("Operating income", ["OperatingIncomeLoss"], "dur"),
    ("Deferred revenue", ["ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent"], "inst"),
    ("Remaining obligations", ["RevenueRemainingPerformanceObligation"], "inst"),
]


def log(*a):
    print(*a, flush=True)


def fast_text(body: bytes) -> str:
    """Plain text with blank lines between paragraphs (HTML block ends, or
    the blank lines of an old plain-text filing)."""
    raw = body.decode("utf-8", "replace")
    is_html = re.search(r"(?i)<(?:p|div|font|td)\b", raw) is not None
    if is_html:
        raw = re.sub(r"(?is)<ix:header>.*?</ix:header>|<script.*?</script>|<style.*?</style>", " ", raw)
        raw = re.sub(r"[\r\n]+", " ", raw)
        raw = re.sub(r"(?i)<(?:br)[^>]*>", "\n", raw)
        raw = re.sub(r"(?i)<(?:/p|/div|/tr|/li|/h\d|/table)[^>]*>", "\n\n", raw)
        raw = re.sub(r"(?i)</t[dh]>", " | ", raw)
        raw = re.sub(r"<[^>]+>", " ", raw)
    raw = html.unescape(raw).replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip(" |") for ln in raw.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text)


def section(text: str, start_rx: str, end_rx: str) -> str:
    best = ""
    for m in re.finditer(start_rx, text, re.I):
        rest = text[m.end():]
        e = re.search(end_rx, rest, re.I)
        stop = e.start() if e else 120000
        h = HEADING.search(rest[:stop])
        if h:
            stop = h.start()
        chunk = text[m.start(): m.end() + stop]
        if len(chunk) > len(best):
            best = chunk
    return best


def paragraphs(text: str) -> list[str]:
    """Paragraphs of 25+ words; long ones split at sentence ends so that no
    piece passes PARA_MAX_WORDS (nothing is cut off mid-sentence)."""
    out = []
    for block in re.split(r"\n\s*\n", text):
        p = re.sub(r"\s+", " ", block).strip()
        if len(p.split()) < 25 or BOILER.search(p) or p.count("|") > 6:
            continue
        if len(p.split()) <= PARA_MAX_WORDS:
            out.append(p)
            continue
        cur = []
        for sent in re.split(r"(?<=[.;])\s+(?=[A-Z(])", p):
            if cur and len(" ".join(cur + [sent]).split()) > PARA_MAX_WORDS:
                out.append(" ".join(cur))
                cur = []
            cur.append(sent)
        if cur and len(" ".join(cur).split()) >= 25:
            out.append(" ".join(cur))
    return [p for p in out if len(p.split()) <= PARA_MAX_WORDS * 2]


def pick(secs: dict) -> tuple[str, list[tuple[str, str, list[str]]]]:
    """Overview text and the picked paragraphs (section, text, topics), in
    document order, within PACK_WORDS."""
    bus = paragraphs(secs["business"])
    overview, n = [], 0
    for p in bus:
        if n >= OVERVIEW_WORDS:
            break
        overview.append(p)
        n += len(p.split())
    taken = set(overview)
    cands = []
    for sname in ("business", "mdna", "risk"):
        for i, p in enumerate(paragraphs(secs[sname])):
            if p in taken:
                continue
            taken.add(p)
            tops = [k for k, rx in TOPIC_RE.items() if rx.search(p)]
            if not tops:
                continue
            has_num = bool(NUMBER.search(p))
            if sname == "risk" and not set(tops) & {"disruption", "pricing"}:
                continue
            score = len(tops) + (2 if has_num else 0) + (1 if sname == "mdna" else 0)
            if sname == "risk":
                score -= 1
            cands.append((score, sname, i, p, tops))
    # Fill each topic a little first, then by score, so no question is starved.
    chosen, words, per_topic = {}, 0, {k: 0 for k in TOPICS}
    order = sorted(cands, key=lambda c: -c[0])
    for rnd_cap in (2, 4, 7):
        for c in order:
            key = (c[1], c[2])
            if key in chosen:
                continue
            need = [t for t in c[4] if per_topic[t] < rnd_cap]
            if not need:
                continue
            w = len(c[3].split())
            if words + w > PACK_WORDS:
                continue
            chosen[key] = c
            words += w
            for t in c[4]:
                per_topic[t] += 1
    rank = {"business": 0, "mdna": 1, "risk": 2}
    picked = sorted(chosen.values(), key=lambda c: (rank[c[1]], c[2]))
    return "\n\n".join(overview), [(c[1], c[3], c[4]) for c in picked]


def name_variants(sub: dict, mvp_name: str, tickers: list[str]) -> list[str]:
    names = [sub.get("name", ""), mvp_name] + [f.get("name", "") for f in sub.get("formerNames", [])]
    out = set()
    for nm in names:
        nm = (nm or "").strip()
        if not nm:
            continue
        core = nm
        for _ in range(3):
            core = SUFFIX.sub("", core).strip(" ,.")
        core = re.sub(r"\s+com$", ".com", core, flags=re.I)
        for v in {nm, core}:
            if len(v) >= 3:
                out |= {v, v.title(), v.upper()}
        first = core.split()[0] if core.split() else ""
        first = first.rstrip(",.")
        if len(first) >= 5 and first.lower() not in GENERIC_FIRST:
            out |= {first, first.title(), first.upper()}
            out.add(first + ".com")
    for t in tickers:
        if len(t) >= 3 and t.upper() not in COMMON_TICKERS:
            out.add(t.upper())
    return sorted(out, key=len, reverse=True)


def masker(variants: list[str], fy: int):
    rx = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(v) for v in variants) +
                    r")(?:['’]s)?(?![A-Za-z0-9])") if variants else None

    def year(m):
        k = int(m.group(1)) - fy
        return "[Y0]" if k == 0 else f"[Y{k:+d}]"

    def mask(s: str) -> str:
        if rx:
            s = rx.sub("the Company", s)
        return YEAR.sub(year, s)
    return mask


def annual_filings(cik: str) -> tuple[dict, list[dict]]:
    sub = ss.fetch_json(ss.SUBMISSIONS.format(cik=cik)) or {}
    keys = ["form", "filingDate", "accessionNumber", "primaryDocument", "reportDate"]
    blocks = [sub.get("filings", {}).get("recent", {})]
    for f in sub.get("filings", {}).get("files", []):
        if f.get("filingTo", "9999") >= FROM:
            blocks.append(ss.fetch_json(OLDER.format(name=f["name"])) or {})
    rows = [dict(zip(keys, v)) for b in blocks for v in zip(*(b.get(k, []) for k in keys))]
    rows = [r for r in rows if r["form"] in ("10-K", "10-KT") and r["filingDate"] >= FROM]
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: r["filingDate"]):
        if r["accessionNumber"] not in seen:
            seen.add(r["accessionNumber"])
            out.append(r)
    return sub, out


def filing_facts(facts: dict, acc: str) -> list[tuple[str, str, float | None, float | None]]:
    """(label, unit, this year, last year) from the facts this filing reported."""
    rows = []
    for label, tags, kind in FACT_TAGS:
        vals = {}
        for tag in tags:
            for e in ss.entries(facts, tag, "USD"):
                if e.get("accn") != acc:
                    continue
                if kind == "dur":
                    if "start" not in e:
                        continue
                    n = (ss.d(e["end"]) - ss.d(e["start"])).days
                    if not 350 <= n <= 380:
                        continue
                elif "start" in e:
                    continue
                end = e["end"]
                v = float(e["val"])
                if label == "Revenue":
                    vals[end] = max(vals.get(end, v), v)
                else:
                    vals.setdefault(end, v)
            if vals and label != "Revenue":
                break
        ends = sorted(vals, reverse=True)
        if ends:
            cur = vals[ends[0]]
            prev = vals[ends[1]] if len(ends) > 1 else None
            rows.append((label, ends[0], cur, prev))
    return rows


def facts_text(rows) -> str:
    if not rows:
        return "No XBRL figures in this filing."
    get = {r[0]: r for r in rows}
    lines = ["Figure | [Y0] ($M) | [Y-1] ($M) | Change"]
    for label, _, cur, prev in rows:
        ch = f"{(cur / prev - 1) * 100:+.1f}%" if prev not in (None, 0) and cur is not None else "n/a"
        p = f"{prev / 1e6:,.0f}" if prev is not None else "n/a"
        lines.append(f"{label} | {cur / 1e6:,.0f} | {p} | {ch}")
    rev = get.get("Revenue")
    if rev:
        for label, num in (("Gross margin", "Gross profit"), ("Operating margin", "Operating income"),
                           ("R&D share of revenue", "R&D")):
            r = get.get(num)
            if num == "Gross profit" and not r and get.get("Cost of revenue"):
                c = get["Cost of revenue"]
                r = ("", "", rev[2] - c[2], (rev[3] - c[3]) if rev[3] and c[3] is not None else None)
            if r and rev[2]:
                cur = r[2] / rev[2] * 100
                prev = (r[3] / rev[3] * 100) if r[3] is not None and rev[3] else None
                ps = f"{prev:.1f}%" if prev is not None else "n/a"
                lines.append(f"{label} | {cur:.1f}% | {ps} | " +
                             (f"{cur - prev:+.1f} pts" if prev is not None else "n/a"))
    return "\n".join(lines)


def build_pack(secs, rows, mask) -> str:
    overview, picked = pick(secs)
    parts = ["## Business overview (opening of Item 1)", overview or "(not found)", "",
             "## Reported figures (this filing's XBRL)", facts_text(rows), "",
             "## Selected paragraphs"]
    label = {"business": "Item 1", "mdna": "Item 7", "risk": "Item 1A"}
    for i, (sname, p, tops) in enumerate(picked, 1):
        parts.append(f"[P{i}] ({label[sname]}) {p}")
    text = "\n".join(parts)
    return mask(text) if mask else text


def one_company(row: dict, deadline: float) -> tuple[int, int]:
    cik = row["cik"].zfill(10)
    sub, filings = annual_filings(cik)
    try:
        facts = ss.company_facts(cik)
    except Exception as e:  # noqa: BLE001 - packs still build without figures
        log(f"  facts failed for one company: {type(e).__name__}")
        facts = {}
    tickers = sorted(set(row["tickers"]) | set(sub.get("tickers", [])))
    variants = name_variants(sub, row["name"], tickers)
    made = skipped = 0
    for f in filings:
        if time.time() > deadline:
            break
        acc = f["accessionNumber"]
        dest = OUT / "packs" / f"{cik}_{acc}.json"
        if dest.exists():
            continue
        url = ARCHIVE.format(cik=int(cik), acc_nd=acc.replace("-", ""), doc=f["primaryDocument"])
        try:
            body = ss.fetch(url)
        except Exception:  # noqa: BLE001
            body = None
        if not body:
            skipped += 1
            continue
        text = fast_text(body)
        secs = {k: section(text, a, b) for k, (a, b) in SECTIONS.items()}
        fallback = []
        for k in ("business", "mdna"):
            if len(secs[k].split()) < 400:
                # Some 10-Ks (Intel's since 2017) drop the usual item order;
                # read the narrative before the financial statements instead.
                cut = re.search(r"\n\s*(?:Consolidated Statements? of (?:Income|Operations)|"
                                r"Report of Independent Registered)", text[len(text) // 5:], re.I)
                end = len(text) // 5 + cut.start() if cut else int(len(text) * 0.6)
                secs[k] = text[:end]
                fallback.append(k)
        period = f.get("reportDate") or f["filingDate"]
        fy = int(period[:4])
        rows = filing_facts(facts, acc)
        named = build_pack(secs, rows, None)
        masked = build_pack(secs, rows, masker(variants, fy))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps({
            "cik": cik, "ticker": row["tickers"][0], "name": row["name"], "group": row["group"],
            "accession": acc, "filed": f["filingDate"], "period": period, "fy": fy,
            "form": f["form"],
            "found": {k: len(v.split()) for k, v in secs.items()}, "fallback": fallback,
            "pack_masked": masked, "pack_named": named,
            "words": len(masked.split()),
        }))
        made += 1
    return made, skipped


def mvp_rows() -> list[dict]:
    by_cik: dict[str, dict] = {}
    lookup = None
    with open(ROOT / "config" / "mvp_list.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            cik = r["cik"].strip()
            if not cik:
                if lookup is None:
                    raw = ss.fetch_json(ss.SEC_TICKERS) or {}
                    lookup = {v["ticker"].upper(): str(v["cik_str"]) for v in raw.values()}
                cik = lookup.get(r["ticker"].upper(), "")
                if not cik:
                    log(f"no CIK for {r['ticker']}")
                    continue
            cik = cik.zfill(10)
            if cik in by_cik:
                by_cik[cik]["tickers"].append(r["ticker"])
                continue
            by_cik[cik] = {"cik": cik, "name": r["name"], "group": r["group"], "tickers": [r["ticker"]]}
    return list(by_cik.values())


def main() -> int:
    minutes = float(os.environ.get("STRATEGY_MINUTES", "240"))
    deadline = time.time() + minutes * 60
    only = os.environ.get("STRATEGY_ONLY", "").split()
    rows = mvp_rows()
    if only:
        rows = [r for r in rows if set(r["tickers"]) & set(only)]
    log(f"{len(rows)} companies")
    made = skipped = failed = 0
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(one_company, r, deadline): r for r in rows}
        for i, fu in enumerate(as_completed(futs), 1):
            try:
                m, s = fu.result()
                made += m
                skipped += s
            except Exception as e:  # noqa: BLE001
                failed += 1
                log(f"  one company failed: {type(e).__name__}: {str(e)[:120]}")
            if i % 10 == 0:
                log(f"{i}/{len(rows)} companies, {made} packs, {skipped} skipped")
    total = len(list((OUT / "packs").glob("*.json"))) if (OUT / "packs").exists() else 0
    log(f"done: {made} new packs, {total} total, {skipped} skipped, {failed} companies failed")
    if time.time() <= deadline and not failed:
        (OUT / "complete.txt").write_text(f"{total} packs {dt.datetime.now(dt.timezone.utc).isoformat()}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
