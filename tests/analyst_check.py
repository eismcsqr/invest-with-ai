"""Evals for the analyst ratings block (design approved by Kshitij, Dec 22).

Without arguments, checks the pieces on made-up input: cleaning Finnhub rows
and Alpha Vantage targets, the bar adding up to 100%, the block's parts and
captions, made-up numbers always labelled, a missing target or empty months
falling back, the shades staying neutral (never green or red), and the pull
skipping cleanly with no keys.

With --built, checks a built site against what it should show:

- off: no ratings block anywhere; every stock page links out;
- sample: every stock page shows the block with the sample label, and no
  page names Finnhub or Alpha Vantage as a source;
- real: no sample label; every company with ratings in --data shows the
  block with the counts from that file, the rest link out.
- auto: what the Site workflow should have built: real when
  config/site_flags.json turns ratings on, or on a preview build
  (ANALYST_PREVIEW=1, private behind Cloudflare Access) with a ratings file;
  sample on a preview build without one; otherwise off. This keeps sample
  numbers off the live site and real ratings off it until the switch is on.

    python tests/analyst_check.py
    python tests/analyst_check.py --built DIST --expect off|sample|real|auto [--data FILE_OR_DIR]
"""
from __future__ import annotations

import argparse
import colorsys
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import analyst_data as ad  # noqa: E402
import market_view as mv   # noqa: E402

FAILS: list[str] = []


def want(ok: bool, what: str) -> None:
    if not ok:
        FAILS.append(what)


def unit_checks() -> None:
    rows = [{"period": "2026-10-01", "strongBuy": 1, "buy": 2, "hold": 3, "sell": 0, "strongSell": 0},
            {"period": "2026-12-01", "strongBuy": 2, "buy": 2, "hold": 2, "sell": 1, "strongSell": 0},
            {"period": "2026-12-01", "strongBuy": 3, "buy": 2, "hold": 2, "sell": 1, "strongSell": 0},
            {"period": "2026-11-01", "strongBuy": 0, "buy": 0, "hold": 0, "sell": 0, "strongSell": 0},
            {"period": "2026-09-01", "strongBuy": 1, "buy": 1, "hold": 1, "sell": 1, "strongSell": 1},
            {"period": "2026-08-01", "strongBuy": 1, "buy": 1, "hold": 1, "sell": 1, "strongSell": 1},
            {"period": "2026-07-01", "strongBuy": 1, "buy": 1, "hold": 1, "sell": 1, "strongSell": 1},
            {"period": "bad", "buy": 1}, {"hold": 4}, "junk"]
    got = ad.clean_recs(rows)
    want([r["period"] for r in got] == ["2026-12-01", "2026-10-01", "2026-09-01", "2026-08-01"],
         f"clean_recs keeps 4 newest non-empty months, newest first: got {[r['period'] for r in got]}")
    want(got and got[0]["strongBuy"] == 3, "clean_recs keeps the last copy of a repeated month")
    want(ad.clean_recs({"error": "x"}) == [], "clean_recs ignores an error answer")
    for raw, exp in (("280.5", 280.5), ("1,204.10", 1204.1), ("None", None), ("-", None), (None, None), ("0", None)):
        want(ad.clean_target(raw) == exp, f"clean_target({raw!r}) should be {exp!r}")

    for r in ({"strongBuy": 1, "buy": 1, "hold": 1, "sell": 0, "strongSell": 0},
              {"strongBuy": 7, "buy": 13, "hold": 9, "sell": 2, "strongSell": 1},
              {"strongBuy": 0, "buy": 0, "hold": 5, "sell": 0, "strongSell": 0}):
        w = mv.bar_widths(r)
        want(abs(sum(w) - 100) < 0.05 and min(w) >= 0, f"bar widths add up to 100: {w}")

    want(mv.analysts_block(None, "Apple Inc.") is None, "no data: no block")
    want(mv.analysts_block({"recs": [{"period": "2026-12-01", "strongBuy": 0, "buy": 0, "hold": 0,
                                      "sell": 0, "strongSell": 0}]}, "X") is None, "empty months: no block")
    full = {"recs": ad.clean_recs(rows), "target": {"value": 301.5, "date": "2026-12-20"}}
    b = mv.analysts_block(full, "Apple Inc.") or ""
    want('class="rbar5"' in b and 'class="rleg"' in b and 'class="rtr"' in b, "block has bar, legend and months")
    want("Counts from Finnhub" in b and "Alpha Vantage" in b and "$301.50" in b, "real block names sources and target")
    want("rsample" not in b, "real block has no sample label")
    block = re.search(r'<div class="mkt-a">.*?</div>', b, re.S)
    want(block is not None and "style=" not in block.group(0),
         "no inline style attributes in the block (the site's CSP drops them)")
    want(b.count("<rect") == 4 and 'fill="#0E1A2B"' in b, "bar has a shaded part per rating")
    want(b.count("<tr") == 1 + 4 + 1, "four month rows plus header and target row")
    want("8 analysts" in b, "lead counts this month's analysts (3+2+2+1)")
    want("Apple Inc.," in b and "Apple Inc..," not in b, "company name without a double period")
    nt = mv.analysts_block({"recs": rows[:1]}, "X") or ""
    want('class="kv"' not in nt and "Counts from Finnhub" in nt and "Alpha Vantage" not in nt,
         "no target: no target row, caption names Finnhub only")
    s = mv.analysts_block(mv.sample_ratings("AAPL", dt.date(2026, 12, 22)), "Apple Inc.", sample=True) or ""
    want('class="rsample"' in s and "not real analyst ratings" in s, "sample block carries the sample label")
    want("Counts from Finnhub" not in s, "sample block never claims Finnhub as the source")
    sr = mv.sample_ratings("AAPL", dt.date(2027, 2, 3))["recs"]
    want([r["period"] for r in sr] == ["2027-02-01", "2027-01-01", "2026-12-01", "2026-11-01"],
         "sample months run back across a year end")
    want(mv.sample_ratings("AAPL", dt.date(2026, 12, 22)) == mv.sample_ratings("AAPL", dt.date(2026, 12, 22)),
         "sample numbers are steady per ticker")
    for html in (b, s, nt):
        want(not re.search(r'class="[^"]*\b(pos|neg|up|down|green|red)\b', html), "no price colours in the block")

    off = mv.market_part({}, "AAPL", "Apple Inc.")
    want("stockanalysis.com/stocks/aapl/forecast/" in off and "rbar5" not in off, "default still links out")
    real = mv.market_part({}, "AAPL", "Apple Inc.", full, False)
    want("Finnhub · Alpha Vantage · FINRA · SEC" in real and "counted by Finnhub" in real, "real block updates sources")
    samp = mv.market_part({}, "AAPL", "Apple Inc.", mv.sample_ratings("AAPL", dt.date(2026, 12, 22)), True)
    want("Finnhub · Alpha Vantage" not in samp and "counted by Finnhub" not in samp,
         "sample section keeps the FINRA and SEC source line")

    css = (ROOT / "site" / "assets" / "site.css").read_text(encoding="utf-8")
    for c in ("r1", "r2", "r3", "r4", "r5"):
        want(f".{c}{{background:{mv.SHADES[c]}}}" in css, f"bar shade {c} matches its legend swatch in site.css")
        m = re.search(r"\." + c + r"\{background:#([0-9A-Fa-f]{6})\}", css)
        want(bool(m), f".{c} shade is set in site.css")
        if m:
            r, g, bl = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
            h, l_, sat = colorsys.rgb_to_hls(r, g, bl)
            want(sat < 0.12 or 0.5 <= h <= 0.72,
                 f".{c} is a neutral navy or grey, not green or red")
    flags = json.loads((ROOT / "config" / "site_flags.json").read_text(encoding="utf-8"))
    want(flags.get("analyst_ratings") in (True, False), "site_flags.json has analyst_ratings true or false")

    # One retry on a rate limit or server error, none on a client error.
    import urllib.error
    calls = []

    def fake_urlopen(req, timeout=30):
        calls.append(1)
        code = codes.pop(0)
        if code:
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
        class R:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'[{"period": "2026-12-01", "buy": 1}]'
        return R()
    real_open = ad.urllib.request.urlopen
    ad.urllib.request.urlopen = fake_urlopen
    try:
        for seq, ok, n in (([502, 0], True, 2), ([429, 0], True, 2), ([502, 502], False, 2), ([404], False, 1)):
            codes, calls[:] = list(seq), []
            got = ad.fetch("https://example.invalid/x", {"symbol": "T"}, "Test", retry_wait=0.01)
            want((got is not None) == ok and len(calls) == n, f"fetch with answers {seq}: {len(calls)} calls")
    finally:
        ad.urllib.request.urlopen = real_open

    env = {k: v for k, v in os.environ.items() if k not in ("FINNHUB_API_KEY", "ALPHAVANTAGE_API_KEY")}
    before = set((ROOT / "raw" / "analysts").glob("*")) if (ROOT / "raw" / "analysts").exists() else set()
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "analyst_data.py")], env=env,
                       capture_output=True, text=True, timeout=60)
    after = set((ROOT / "raw" / "analysts").glob("*")) if (ROOT / "raw" / "analysts").exists() else set()
    want(p.returncode == 0 and "skipping" in p.stdout and before == after,
         f"pull with no keys exits cleanly and writes nothing (code {p.returncode})")


def page(dist: Path, t: str) -> str:
    return (dist / "stock" / t / "index.html").read_text(encoding="utf-8")


def built_checks(dist: Path, expect: str, data_path: Path | None) -> None:
    files = (sorted(data_path.glob("analysts_*.json")) if data_path.is_dir() else [data_path]) \
        if data_path and data_path.exists() else []
    data = json.loads(files[-1].read_text(encoding="utf-8")).get("companies", {}) if files else {}
    if expect == "auto":
        flags = json.loads((ROOT / "config" / "site_flags.json").read_text(encoding="utf-8"))
        preview = os.environ.get("ANALYST_PREVIEW") == "1"
        expect = ("real" if flags.get("analyst_ratings") is True or (preview and data)
                  else "sample" if preview or os.environ.get("ANALYST_SAMPLE") == "1" else "off")
        print(f"Expecting analyst ratings: {expect}")
    pages = sorted(p.parent.name for p in (dist / "stock").glob("*/index.html"))
    want(bool(pages), "built site has stock pages")
    shown = 0
    for t in pages:
        h = page(dist, t)
        has_block, has_label = 'class="rbar5"' in h, 'class="rsample"' in h
        if has_block:
            a_part = h.split('<div class="mkt-a">', 1)[1].split('<div class="mkt-b">', 1)[0]
            want("style=" not in a_part, f"{t}: inline style in the ratings block (dropped by the site's CSP)")
        if expect == "off":
            want(not has_block and not has_label, f"{t}: ratings block shows while ratings are off")
            want("/forecast/" in h, f"{t}: no link out while ratings are off")
        elif expect == "sample":
            want(has_block and has_label, f"{t}: preview page lacks the labelled sample block")
            want("Counts from Finnhub" not in h and "Finnhub · Alpha Vantage" not in h,
                 f"{t}: sample page names Finnhub or Alpha Vantage as a source")
        else:
            want(not has_label, f"{t}: sample label on a real build")
            rows = mv.ratings_rows(data.get(t))
            if rows:
                shown += 1
                want(has_block and "Counts from Finnhub" in h, f"{t}: has ratings data but no block")
                n = sum(int(rows[0].get(k) or 0) for k in ("strongBuy", "buy", "hold", "sell", "strongSell"))
                want(f"{n} analysts" in h, f"{t}: analyst count on the page doesn't match the data ({n})")
            else:
                want(not has_block and "/forecast/" in h, f"{t}: no ratings data but no link out")
    if expect == "real":
        print(f"Ratings block on {shown} of {len(pages)} pages")
    print(f"Checked {len(pages)} stock pages for analyst ratings ({expect})")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--built", type=Path)
    ap.add_argument("--expect", choices=("off", "sample", "real", "auto"), default="auto")
    ap.add_argument("--data", type=Path)
    a = ap.parse_args()
    if a.built:
        built_checks(a.built, a.expect, a.data)
    else:
        unit_checks()
    for f in FAILS:
        print(f"::error::{f}")
    print("Analyst ratings checks: " + ("all pass" if not FAILS else f"{len(FAILS)} problem(s)"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
