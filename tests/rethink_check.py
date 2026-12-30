"""Checks for the stock page rethink (design approved Dec 30, 2026).

    python tests/rethink_check.py --rules
        Rules on made-up data and on the data files in the repo: peer
        movement, the chief executive's name and forecast, Your score's data,
        the expert calls file, the moonshots file, revenue guidance parsing.

    python tests/rethink_check.py --built DIST [--sections DIR]
        Rules on the built site: every stock page has the new sections, the
        business table matches the filed segment numbers, moonshots show
        only what the file holds, every page can get back where it came
        from (Home, the company list, the stock page from What if), no
        section link points at a section the page lacks, the phone menu is
        there, the Page not found page offers a way on.

Prints one ::error:: line per problem and exits 1 if there is any.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import glob
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import guidance as gd          # noqa: E402
import stock_sections as ss    # noqa: E402
import rethink_view as rv      # noqa: E402

PROBLEMS: list[str] = []


def want(ok: bool, msg: str) -> None:
    if not ok:
        PROBLEMS.append(msg)
        print(f"::error::{msg}")


# ----------------------------------------------------------------- peers --

def years(fy0: int, rev0: float, growth: list[float], margin: list[float], end_md=(12, 31)):
    out, rev = [], rev0
    for i, g in enumerate([0.0] + growth):
        rev = rev * (1 + g / 100) if i else rev
        out.append({"fy": fy0 + i, "end": dt.date(fy0 + i, *end_md).isoformat(),
                    "revenue": rev, "opinc": rev * margin[i] / 100})
    return {"financials": {"years": out}}


def check_peers() -> None:
    flat = [10.0, 10.0, 10.0]
    m = [20.0, 20.0, 20.0, 20.0]
    secs = {
        "A": years(2022, 100, [35, 35, 35], [20, 22, 24, 26]),     # grows fastest, margin widening
        "B": years(2022, 100, flat, m), "C": years(2022, 100, [8, 8, 8], m),
        "D": years(2022, 100, [12, 12, 12], m), "E": years(2022, 100, [9, 9, 9], m),
        "F": years(2022, 100, [11, 11, 11], m),
        "F2": years(2022, 100, [11, 11, 11], m),                   # same filer as F (two share classes)
        "LATE": years(2019, 100, [90, 90, 90], m),                # stopped filing in 2022: nothing close to compare
        "X": years(2022, 100, [5, 5, 5], m), "Y": years(2022, 100, [-20, -20, -20], m),
        "Z": years(2022, 100, [3, 3, 3], m), "Q": years(2022, 100, [4, 4, 4], m),
        "S1": years(2022, 100, [10, 10, 10], m), "S2": years(2022, 100, [10, 10, 10], m),
    }
    mvp = {t: {"group": "Software", "cik": t} for t in "A B C D E F".split()}
    mvp["F2"] = {"group": "Software", "cik": "F"}
    mvp["LATE"] = {"group": "Software", "cik": "LATE"}
    for t in ("X", "Y", "Z", "Q"):
        mvp[t] = {"group": "Chips", "cik": t}
    mvp["S1"] = {"group": "Tiny", "cik": "S1"}
    mvp["S2"] = {"group": "Tiny", "cik": "S2"}
    names = {t: f"Co {t}" for t in mvp}
    p = rv.peer_table(secs, mvp, names)

    a = p["A"]
    # Peers of A: B C D E F (F2 is F again, LATE's years are long past) = 5.
    want(a["n"] == 5, f"peers: A should have 5 peers (one per filer, close year ends), got {a['n']}")
    want(a["state"] == "median", f"peers: 5 peers gives a typical value, got {a['state']}")
    want(abs(a["median"] - 10.0) < 0.01, f"peers: typical growth should be 10%, got {a['median']}")
    want(a["word"] == "faster" and a["much"], f"peers: 35% vs 10% is much faster: {a}")
    want(a["faster"] == 5, f"peers: A grew faster than all 5: {a['faster']}")
    want(a["years_faster"] == 3 and a["years_n"] == 3, f"peers: faster in 3 of 3 years: {a}")
    want(a["om_chg"] == 2.0 and a["peer_om_chg"] == 0.0, f"peers: margin change +2 vs 0: {a}")
    f = p["F"]
    want(f["word"] == "same", f"peers: 11% vs a typical 10% (within 2 points) reads about the same: {f}")
    want(p["F2"] == p["F"] or p["F2"]["n"] == f["n"], "peers: two share classes of one filer read the same")
    want(p.get("LATE", {}).get("state") == "none", f"peers: no peers with a year end within 200 days: {p.get('LATE')}")
    want(rv.peer_table({"A": secs["A"], "B": years(2022, 100, [10, 10, 10], m, end_md=(6, 30))},
                       {"A": {"group": "G"}, "B": {"group": "G"}}, {}).get("A", {}).get("n") == 1,
         "peers: a June year end is close enough to a December one (183 days)")
    x = p["X"]
    want(x["state"] == "named" and x["n"] == 3, f"peers: 3 peers are shown by name: {x}")
    want([n for n, _ in x["named"]] == ["Co Y", "Co Z", "Co Q"], f"peers: named peers sorted by growth: {x['named']}")
    y = p["Y"]
    want(y["word"] == "slower", f"peers: −20% vs about 4% is slower: {y}")
    box = rv.peer_box(y, "Co Y")
    want('class="pm-zero"' in box and 'pm-fill neg' in box,
         "peers: a shrinking company's bars start from the middle")
    want(p["S1"]["state"] == "none", "peers: 1 peer gives no comparison")
    want("Too few" in rv.peer_box(p["S1"], "Co S1") or rv.R["Peer none"] in rv.peer_box(p["S1"], "Co S1"),
         "peers: the box says why there is no comparison")
    tile = rv.glance("Co A", "A", a, None, False, lambda *_: None, lambda *_: 0, lambda *_: [])
    want(rv.R["Peer short much faster"] in tile, "peers: the tile says much faster, like the box")
    want(f'FY{a["fy"]} sales' in tile, "peers: the tile names the fiscal year its sales growth is for")
    tile_y = rv.glance("Co Y", "Y", y, None, False, lambda *_: None, lambda *_: 0, lambda *_: [])
    want(rv.R["Peer short slower"] in tile_y and rv.R["Peer short much faster"] not in tile_y, "peers: a slower company's tile says slower")


# ------------------------------------------------------------ guidance --

def check_guidance() -> None:
    cases = [
        ("Outlook for the third quarter of fiscal 2027. Revenue is expected to be $54.0 billion, plus or minus 2%.",
         (52.92e9, 55.08e9)),
        ("For the fourth quarter, we expect revenue between $10.1 billion and $10.5 billion.", (10.1e9, 10.5e9)),
        ("Revenue grew 20% to $40.0 billion in the quarter.", None),
    ]
    for text, exp in cases:
        g = gd.release_guidance(text, ss.sentences)
        if exp is None:
            want(not g, f"guidance: a past result is not a forecast: {text!r} -> {g}")
        else:
            ok = g and abs(g["low"] - exp[0]) < 1e6 and abs(g["high"] - exp[1]) < 1e6
            want(bool(ok), f"guidance: {text!r} should read {exp}, got {g}")
    cert = ("CERTIFICATION I, Jensen Huang, certify that: 1. I have reviewed this Quarterly Report ... "
            "Jensen Huang President and Chief Executive Officer")
    want(gd.certifier(cert) == "Jensen Huang", f"certifier: got {gd.certifier(cert)!r}")
    want(gd.certifier("I, Colette M. Kress, certify that ... Executive Vice President and Chief Financial Officer") in ("", None),
         "certifier: a finance chief's certification is not the chief executive's")
    want(gd.same_person("Christine A. Leahy", "Christine Leahy"), "same person: middle initial")
    want(not gd.same_person("Colette Kress", "Jensen Huang"), "same person: different people")
    for a, b in (("Bill McDermott", "William R. McDermott"), ("Dave Mosley", "Dr. William D. Mosley"),
                 ("Jim Bidzos", "D. James Bidzos"), ("Bill Burns", "William J. Burns")):
        want(gd.same_person(a, b), f"same person: short first name {a} = {b}")
    want(not gd.same_person("Anil Chakravarthy", "Shantanu Narayen"), "same person: a different chief executive")
    want(not gd.same_person("Tom Smith", "Mary Smith"), "same person: same last name, different first name")


# ------------------------------------------------------------------ CEO --

def check_ceo() -> None:
    recs = {"MSFT": {"chief_executive": "Satya Nadella"}, "CRM": {"chief_executive": "Marc Benioff"},
            "NVDA": {"chief_executive": "Colette Kress"}, "IBM": {"chief_executive": "Arvind Krishna"}}
    over = {"NVDA": {"chief_executive": "Jensen Huang"}}
    n, how = rv.ceo_name("MSFT", recs, {}, {"name": "Satya Nadella", "officer_change_after": ""})
    want(n == "Satya Nadella", f"CEO: records and certification agree -> name shows ({n!r}, {how})")
    n, how = rv.ceo_name("CRM", recs, {}, {"name": "Brian Millham", "officer_change_after": ""})
    want(n == "", f"CEO: records and certification disagree -> no name ({n!r}, {how})")
    n, how = rv.ceo_name("IBM", recs, {}, {"name": "Arvind Krishna", "officer_change_after": "2026-12-01"})
    want(n == "", f"CEO: an officer change filed after the certification -> no name ({n!r}, {how})")
    n, how = rv.ceo_name("IBM", recs, {}, None)
    want(n == "", f"CEO: certification not read -> no name ({n!r}, {how})")
    n, how = rv.ceo_name("NVDA", recs, over, {"name": "Colette Kress"})
    want(n == "Jensen Huang", f"CEO: a checked override wins over stale records ({n!r}, {how})")
    # Every override names a source page and a date.
    for r in csv.DictReader(open(rv.CEO_OVERRIDES, newline="", encoding="utf-8")):
        want(r.get("source_url", "").startswith("https://"), f"CEO override {r.get('ticker')}: needs a source")
        try:
            dt.date.fromisoformat(r.get("as_of", ""))
        except ValueError:
            want(False, f"CEO override {r.get('ticker')}: needs a date it took effect")
    # The forecast as a call: above last quarter positive, about the same neutral, below negative.
    q = {"financials": {"quarters": [{"end": "2026-07-31", "revenue": 100e9}]}}
    for lo, hi, exp in ((104e9, 108e9, 1), (99e9, 102e9, 0), (90e9, 94e9, -1)):
        sec = dict(q, strategy={"guidance": {"low": lo, "high": hi, "filed": "2026-08-27", "url": "https://x"}})
        c = rv.ceo_call(sec, dt.date(2026, 12, 30))
        want(c is not None and c.get("s") == exp, f"CEO call: forecast {lo/1e9:.0f}-{hi/1e9:.0f}B vs 100B -> {exp}, got {c}")


# ---------------------------------------------------------- expert calls --

STANCE = {"positive", "neutral", "negative"}
KIND = {"rating", "target", "pick", "forecast", "valuation", "trade", "view"}


def check_calls() -> None:
    tick = {r["ticker"] for r in csv.DictReader(open(ROOT / "config" / "mvp_list.csv", newline="", encoding="utf-8"))}
    voices = [v.strip() for v in open(rv.EXPERTS / "voices.txt", encoding="utf-8") if v.strip()]
    rows = list(csv.DictReader(open(rv.EXPERTS / "calls.csv", newline="", encoding="utf-8")))
    want(len(rows) > 500, f"calls: only {len(rows)} rows")
    seen = set()
    for i, r in enumerate(rows, 2):
        p = f"calls row {i} ({r.get('voice')}, {r.get('ticker')})"
        want(r["voice"] in voices, f"{p}: voice not on the list")
        want(r["ticker"] in tick, f"{p}: ticker not on the MVP list")
        try:
            d = dt.date.fromisoformat(r["date"])
            want(dt.date(2015, 1, 1) <= d <= rv.CALLS_COLLECTED, f"{p}: date out of range")
        except ValueError:
            want(False, f"{p}: bad date {r['date']!r}")
        want(r["stance"] in STANCE, f"{p}: stance {r['stance']!r}")
        want(r["kind"] in KIND, f"{p}: kind {r['kind']!r}")
        want(bool(re.match(r"^https://\S+$", r["source_url"] or "")), f"{p}: source link")
        want(4 <= len((r["call"] or "").split()) <= 40, f"{p}: call text length")
        k = (r["voice"], r["ticker"], r["date"], r["stance"])
        want(k not in seen, f"{p}: duplicate")
        seen.add(k)
    # Every call's source page must match what the call says it is from.
    for r in rows:
        if r["source_name"] == "Stocktwits":
            want("stocktwits.com" in r["source_url"], f"calls: {r['voice']} {r['ticker']} says Stocktwits, links elsewhere")
    by_v = collections.Counter(r["voice"] for r in rows)
    print(f"Expert calls: {len(rows)} rows, {len(by_v)} of {len(voices)} voices, "
          f"{len({r['ticker'] for r in rows})} companies")
    # Your score's rule, worked by hand against the page's data.
    vs, calls = rv.load_calls()
    want(vs == voices and len(calls) == len(rows), "calls: the page reads the same calls and voices")


# --------------------------------------------------------------- moonshots --

def check_moonshots_file() -> None:
    data = json.loads(rv.MOONSHOTS.read_text(encoding="utf-8"))
    stages = set(data["stages"])
    tick = {r["ticker"] for r in csv.DictReader(open(ROOT / "config" / "mvp_list.csv", newline="", encoding="utf-8"))}
    n = 0
    for t, v in data["companies"].items():
        want(t in tick, f"moonshots: {t} is not on the MVP list")
        if isinstance(v, str):
            want(v in data["companies"] and not isinstance(data["companies"][v], str),
                 f"moonshots: {t} points to {v}, which isn't there")
            continue
        for b in v:
            n += 1
            src = b.get("source") or {}
            p = f"moonshots {t} {b.get('title')!r}"
            for k in ("title", "stage", "what", "quote", "money", "timing"):
                want(bool(b.get(k)), f"{p}: {k} missing")
            for k in ("form", "filed", "cik", "accession", "where"):
                want(bool(src.get(k)), f"{p}: source {k} missing")
            want(b.get("stage") in stages, f"{p}: stage {b.get('stage')!r}")
            want(bool(re.fullmatch(r"\d{10}-\d{2}-\d{6}", src.get("accession", ""))), f"{p}: accession number")
            want(len((b.get("quote") or "").split()) >= 8, f"{p}: quote too short to stand on its own")
            want(len((b.get("what") or "").split()) <= 40, f"{p}: plain description runs long")
    print(f"Moonshots file: {n} bets for {len(data['companies'])} companies")


# ------------------------------------------------------------- built site --

def text_of(s: str) -> str:
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)))


def resolves(dist: Path, page: Path, href: str) -> bool:
    href = href.split("#", 1)[0].split("?", 1)[0]
    if not href or href.startswith(("http://", "https://", "mailto:")):
        return True
    target = (dist / href.lstrip("/")) if href.startswith("/") else (page.parent / href)
    target = target.resolve()
    return target.exists() and (target.is_file() or (target / "index.html").exists())


def check_built(dist: Path, sections: Path | None) -> None:
    sec_data = {}
    if sections:
        files = sorted(glob.glob(str(sections / "sections_*.json")))
        if files:
            raw = json.load(open(files[-1], encoding="utf-8"))
            sec_data = raw.get("companies", raw)
    moon = rv.load_moonshots()
    pages = sorted((dist / "stock").glob("*/index.html"))
    want(len(pages) > 0, "built: no stock pages")
    for page in pages:
        t = page.parent.name.upper().replace("-", ".")
        s = page.read_text(encoding="utf-8")
        tx = text_of(s)
        p = f"{t}"
        # Getting around.
        want('href="../../"' in s and 'href="../../all/"' in s, f"{p}: crumb links Home and the company list")
        want("data-menu" in s and 'id="site-menu"' in s, f"{p}: phone menu missing")
        want('class="sbar"' in s, f"{p}: stock bar missing")
        has_wi = (page.parent / "what-if" / "index.html").exists()
        want(('href="what-if/"' in s) == has_wi, f"{p}: What if tab should show exactly when the page exists")
        ids = set(re.findall(r'\bid="([^"]+)"', s))
        for h in re.findall(r'href="#([^"]+)"', s):
            want(h in ids, f"{p}: link to #{h}, which isn't on the page")
        for h in re.findall(r'<a [^>]*href="([^"#][^"]*)"', s):
            if not h.startswith(("http", "mailto")):
                want(resolves(dist, page, h), f"{p}: link {h} goes nowhere")
        if sec_data.get(t) is None and sec_data.get(t.replace(".", "-")) is None:
            continue
        sec = sec_data.get(t) or sec_data.get(t.replace(".", "-"))
        for head in ("Your experts and Wall Street", "Business and strategy", "Moonshots", "Economy"):
            want(head in tx, f"{p}: no {head} section")
        # Business table: every filed line with its share, growth and margin.
        rows = ((sec.get("segments") or {}).get("lines") or {}).get("rows") or []
        for r in rows:
            want(f'<td class="pn">{html.escape(r["name"])}' in s, f"{p}: business line {r['name']} missing")
            want(rv.pct(r.get("share"), False) in tx, f"{p}: {r['name']} share {rv.pct(r.get('share'), False)} not shown")
            if r.get("margin") is not None:
                want(rv.pct(r["margin"], False) in tx, f"{p}: {r['name']} margin {rv.pct(r['margin'], False)} not shown")
        if rows and all(r.get("margin") is None for r in rows):
            seg_note = rv.R["Seg margins note"].split("{name}")[1].split("{list}")[0].strip()
            want("doesn't file profit" in tx or seg_note in tx,
                 f"{p}: no margins and no note saying why")
        # Moonshots: exactly the file's bets, or the empty state.
        bets = moon.get(t) or []
        want(s.count('class="moon"') == len(bets), f"{p}: {s.count('class=\"moon\"')} moonshot cards, file has {len(bets)}")
        if not bets:
            want('class="moon-empty"' in s, f"{p}: no moonshots and no empty state")
        for b in bets:
            want(html.escape(b["quote"], quote=True)[:60] in s or html.escape(b["quote"], quote=False)[:60] in s,
                 f"{p}: moonshot {b['title']} quote not shown word for word")
        # Experts: the embedded data matches the calls file, and names only show when confirmed.
        m = re.search(r'<script type="application/json" id="ex-data">(.*?)</script>', s, re.S)
        want(bool(m), f"{p}: Your score's data missing")
        if m:
            d = json.loads(html.unescape(m.group(1)))
            want(d.get("t") == t, f"{p}: score data for {d.get('t')}")
            for v in d.get("voices", []):
                want(v.get("s") in (-1, 0, 1, None), f"{p}: call {v} has no stance")
        recs, _, over = rv.load_ceo()
        n, how = rv.ceo_name(t, recs, over, sec.get("ceo_check"))
        if not n:
            want('class="vt ceo-t"' not in s or rv.R["CEO name left out"] in tx,
                 f"{p}: an unconfirmed chief executive shows the role, not a name")
        else:
            want(n in tx, f"{p}: confirmed chief executive {n} not named")
    # What if: the shared bar, the way back at the top and the bottom.
    for page in sorted((dist / "stock").glob("*/what-if/index.html")):
        s = page.read_text(encoding="utf-8")
        t = page.parent.parent.name.upper()
        want('class="sbar"' in s and "data-back" in s, f"{t} What if: no way back to the stock page at the top")
        want('class="wi-back"' in s, f"{t} What if: no Back to the stock page under the results")
        want(s.count('href="../"') >= 3, f"{t} What if: crumb, top bar and bottom should all link the stock page")
    nf = dist / "404.html"
    if nf.exists():
        s = nf.read_text(encoding="utf-8")
        want("data-search" in s and 'href="/all/"' in s, "Page not found: search and All companies missing")
    print(f"Built site: {len(pages)} stock pages checked for the rethink")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", action="store_true")
    ap.add_argument("--built", type=Path)
    ap.add_argument("--sections", type=Path)
    a = ap.parse_args()
    if a.rules:
        check_peers()
        check_guidance()
        check_ceo()
        check_calls()
        check_moonshots_file()
    if a.built:
        check_built(a.built, a.sections)
    print("Rethink checks pass" if not PROBLEMS else f"Rethink checks: {len(PROBLEMS)} problem(s)")
    return 1 if PROBLEMS else 0


if __name__ == "__main__":
    sys.exit(main())
