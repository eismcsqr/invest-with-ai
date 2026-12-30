"""Evals for What if (design approved Dec 30, 2026).

Offline: needs the What if JSON, the peer inputs and the company scores, and
optionally a built site.

1. Past days: every change and direction has days; a step with fewer than
   min_days pools with the next step and says so; each check's verdict
   matches its own numbers (ranges hold 75 to 90% of later days).
2. Peer re-rank: with growth as today, the re-rank gives back each company's
   stored percentiles, factor readings and score, exactly as the company card
   (so a changed growth moves the reading the same way the real score would).
3. Your math: a hand-worked example, and on the real numbers the identity
   that with nothing changed the value grows with today's growth.
4. Formats: a result that rounds to zero reads 0.0%, never −0.0% or +0.0%.
5. Longer windows (1 month, 3 months; approved Dec 30): every change and
   direction has both windows with their own steps and checks; each window's
   moves, recomputed here straight from the industry returns file, match the
   stored ones; ordinary stretches are the same length and wider the longer
   the window; prints how many checks pass per window.
6. Built site (with --built): every company with What if data has the bar,
   the What if tab and a What if page whose data parses, covers every change
   and carries expected results that match the re-rank and math here.

    python tests/what_if_check.py --data DIR_OR_JSON --scores CSV [--peers JSON] [--built DIST]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import what_if_view as wiv   # noqa: E402

CHANGES = {"rates": ["up", "down"], "inflation": ["hot", "cool"], "tariffs": ["new", "deal"],
           "oil": ["jump", "drop"], "war": ["shock"]}


def pick(path: Path, pattern: str) -> Path:
    if path.is_dir():
        files = sorted(path.glob(pattern))
        if not files:
            raise SystemExit(f"no {pattern} in {path}")
        return files[-1]
    return path


def check_days(d: dict, bad: list) -> None:
    mind = d["min_days"]
    lo, hi = d["range_ok"]
    for g, gd in d["groups"].items():
        for c, dirs in CHANGES.items():
            for dn in dirs:
                ch = gd["changes"].get(c, {}).get(dn)
                if not ch or not any(ch["steps"].values()):
                    bad.append(f"{g} {c} {dn}: no past days")
                    continue
                for s, st in ch["steps"].items():
                    if not st:
                        continue
                    if st["n"] != len(st["moves"]):
                        bad.append(f"{g} {c} {dn} {s}: count {st['n']} vs {len(st['moves'])} moves")
                    if st["own_days"] < mind and not st["pooled"] and st["n"] >= mind:
                        bad.append(f"{g} {c} {dn} {s}: {st['own_days']} own days but not pooled")
                    if st["n"] < mind:
                        bad.append(f"{g} {c} {dn} {s}: only {st['n']} days even after pooling")
                    if not (st["lo"] <= st["mid"] <= st["hi"]):
                        bad.append(f"{g} {c} {dn} {s}: range out of order")
                k = ch["check"]
                if "inside" in k and k["range_ok"] != (lo <= k["inside"] <= hi):
                    bad.append(f"{g} {c} {dn}: range verdict doesn't match {k['inside']}")
                if "median_train" in k and k["lean_ok"] != ((k["median_train"] > 0) == (k["median_test"] > 0)):
                    bad.append(f"{g} {c} {dn}: lean verdict doesn't match its medians")
    for t, comp in d["companies"].items():
        for c, dirs in (comp.get("changes") or {}).items():
            for dn, ch in dirs.items():
                for s, st in ch["steps"].items():
                    if st and st["n"] < mind:
                        bad.append(f"{t} {c} {dn} {s}: own days used with only {st['n']}")


def _french(group: str) -> tuple[list[str], list[float]]:
    ds, rs = [], []
    with (ROOT / "data" / "french" / "industry49_daily_vw.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            v = r.get(group)
            if r["date"] < "1990-01-01" or v in (None, "", "-99.99", "-999"):
                continue
            ds.append(r["date"])
            rs.append(float(v) / 100)
    return ds, rs


def _move(ds: list[str], rs: list[float], day0: str, n: int) -> float | None:
    import bisect
    import datetime as dt
    i = bisect.bisect_left(ds, day0)
    if i >= len(ds) or (dt.date.fromisoformat(ds[i]) - dt.date.fromisoformat(day0)).days > 5 or i + n > len(ds):
        return None
    return math.prod(1 + r for r in rs[i:i + n]) - 1


def check_windows(d: dict, bad: list) -> dict:
    """Longer windows: structure, verdicts, moves recomputed from the
    industry returns, ordinary stretches. Returns pass counts per window."""
    import what_if_data as wid
    wins = d.get("windows") or {}
    if set(wins) != {"1m", "3m"} or wins["1m"] != 21 or wins["3m"] != 63:
        bad.append(f"windows should be 1 month (21 days) and 3 months (63), got {wins}")
        return {}
    mind, (lo, hi) = d["min_days"], d["range_ok"]
    ev = wid.event_days()
    passed = {"day": [0, 0], "1m": [0, 0], "3m": [0, 0]}
    for g, gd in d["groups"].items():
        ds, rs = _french(g)
        for w, n in wins.items():
            ow = (gd.get("ordinary_w") or {}).get(w) or []
            if len(ow) < 500:
                bad.append(f"{g}: only {len(ow)} ordinary {w} stretches")
                continue
            i0 = next(i for i, x in enumerate(ds) if x >= wid.START)
            first = math.prod(1 + r for r in rs[i0:i0 + n]) - 1
            if abs(ow[0] - round(first, 5)) > 1e-5:
                bad.append(f"{g}: first ordinary {w} stretch {ow[0]} vs {first:.5f} from the returns file")
        spread = lambda xs: wid.quantile(xs, 0.9) - wid.quantile(xs, 0.1)
        o = gd["ordinary"]
        o1, o3 = gd["ordinary_w"]["1m"], gd["ordinary_w"]["3m"]
        if not (spread(o) < spread(o1) < spread(o3)):
            bad.append(f"{g}: ordinary ranges don't widen with the window")
        for c, dirs in CHANGES.items():
            for dn in dirs:
                ch = gd["changes"][c][dn]
                if "why" not in ch["check"]:
                    passed["day"][1] += 1
                    passed["day"][0] += bool(ch["check"].get("range_ok"))
                steps = wid.pooled(ev["days"][c][dn])
                for w, n in wins.items():
                    cw = (ch.get("w") or {}).get(w)
                    if not cw or not any(cw["steps"].values()):
                        bad.append(f"{g} {c} {dn}: no {w} window")
                        continue
                    k = cw["check"]
                    if "why" not in k:
                        passed[w][1] += 1
                        passed[w][0] += bool(k["range_ok"])
                    if "inside" in k and k["range_ok"] != (lo <= k["inside"] <= hi):
                        bad.append(f"{g} {c} {dn} {w}: range verdict doesn't match {k['inside']}")
                    for s_, st in cw["steps"].items():
                        if not st:
                            continue
                        want = [_move(ds, rs, day, n) for day in steps[s_]["days"]]
                        want = [round(m, 5) for m in want if m is not None]
                        if len(want) != len(st["moves"]) or any(abs(a - b) > 1e-5 for a, b in zip(want, st["moves"])):
                            bad.append(f"{g} {c} {dn} {w} {s_}: stored moves differ from the returns file")
                        if st["n"] < mind:
                            bad.append(f"{g} {c} {dn} {w} {s_}: only {st['n']} days even after pooling")
                        if not (st["lo"] <= st["mid"] <= st["hi"]):
                            bad.append(f"{g} {c} {dn} {w} {s_}: range out of order")
    for t, comp in d["companies"].items():
        if not comp.get("own_prices"):
            continue
        if set((comp.get("ordinary_w") or {})) != {"1m", "3m"}:
            bad.append(f"{t}: own prices but no ordinary 1-month and 3-month stretches")
        for c, dirs in (comp.get("changes") or {}).items():
            for dn, ch in dirs.items():
                for w in wins:
                    for s_, st in ((ch.get("w") or {}).get(w, {}).get("steps") or {}).items():
                        if st and st["n"] < mind:
                            bad.append(f"{t} {c} {dn} {w} {s_}: own days used with only {st['n']}")
    return passed


def check_peers(pins: dict, scores: dict, bad: list) -> int:
    n = 0
    for t, p in pins.items():
        for k, v in p["growth"].items():
            peers = p.get(k + "_peers")
            if peers and abs(wiv.percentile(v["value"], peers) - v["pct"]) > 1e-9:
                bad.append(f"{t}: {k} percentile {v['pct']} not reproduced from its peers")
        today = wiv.rerank(p, None)
        if today is None:
            continue
        n += 1
        if p["score"] is not None and abs(today["score"] - p["score"]) > 1e-4:
            bad.append(f"{t}: re-rank score {today['score']} vs stored {p['score']}")
        row = scores.get(t)
        if row and row.get("score") and abs(float(row["score"]) - today["score"]) > 0.006:
            bad.append(f"{t}: re-rank score {today['score']} vs card score {row['score']}")
        if row and row.get("growth_reading") and wiv.FACTOR_WORDS.get(float(row["growth_reading"])) != today["growth"]:
            bad.append(f"{t}: growth reading {today['growth']} vs card {row['growth_reading']}")
        rg = p["growth"].get("rev_growth")
        if rg and wiv.rerank(p, rg["value"]) != today:
            bad.append(f"{t}: re-rank at today's growth differs from today")
        if rg:
            # Slower growth never ranks a company higher.
            slower = wiv.rerank(p, rg["value"] - 0.2)
            if slower["score"] > today["score"] + 1e-9:
                bad.append(f"{t}: slower growth raised the score")
    return n


def check_math(d: dict, bad: list) -> int:
    val = {"revenue_ttm": 100.0, "net_margin": 0.2, "pe_now": 30.0, "market_value": 600.0}
    m = wiv.your_math(val, 0.10, 0.0, None)           # 100 x 1.0 x 0.2 x 30 = 600
    if not math.isclose(m["pct"], 0.0, abs_tol=1e-12) or not math.isclose(m["earnings"], 20.0):
        bad.append(f"math: hand example gives {m}")
    m = wiv.your_math(val, 0.10, 0.10, 15.0)          # 22 x 15 = 330 -> -45%
    if not math.isclose(m["pct"], -0.45, abs_tol=1e-12):
        bad.append(f"math: hand example 2 gives {m['pct']}")
    n = 0
    for t, comp in d["companies"].items():
        v, g = comp.get("valuation"), comp.get("growth")
        if not v or not v.get("pe_now") or not g:
            continue
        n += 1
        m = wiv.your_math(v, g["now"], None, None)
        if not math.isclose(m["pct"], g["now"], abs_tol=1e-9):
            bad.append(f"{t}: with nothing changed, math gives {m['pct']:.4f}, not today's growth {g['now']:.4f}")
        if not math.isclose(v["pe_now"] * v["netinc_ttm"], v["market_value"], rel_tol=1e-9):
            bad.append(f"{t}: price to earnings doesn't match market value and profit")
        for s, x in g["steps"].items():
            if x > g["now"] + 1e-12:
                bad.append(f"{t}: growth step {s} is faster than today")
        ps = v.get("pe_steps")
        if ps and not (ps["extreme"] <= ps["lot"] <= ps["little"] + 1e-9):
            bad.append(f"{t}: price to earnings steps out of order {ps}")
    return n


ZERO_CASES = [(-0.0004, 1, "0.0%"), (0.0004, 1, "0.0%"), (-0.0, 1, "0.0%"), (0.0, 0, "0%"),
              (-0.004, 0, "0%"), (-0.0006, 1, "\u22120.1%"), (0.0006, 1, "+0.1%"), (-0.03, 0, "\u22123%")]


def check_formats(bad: list) -> None:
    """Near-zero results read 0.0%, never −0.0% or +0.0%, in the page (Python)
    and in the run script (JavaScript, through node when it's installed)."""
    for x, nd, want in ZERO_CASES:
        got = wiv.pct_txt(x, nd)
        if got != want:
            bad.append(f"format: pct_txt({x}, {nd}) gives {got}, want {want}")
    node = shutil.which("node")
    if not node:
        print("node not found: the run script's format check is skipped")
        return
    js = (ROOT / "site" / "assets" / "what-if.js").read_text(encoding="utf-8")
    m = re.search(r"  function pct\(x, nd\) \{.*?\n  \}\n", js, re.S)
    if not m:
        bad.append("format: pct() not found in what-if.js")
        return
    prog = m.group(0) + "console.log(JSON.stringify(%s.map(c => pct(c[0], c[1]))));" % json.dumps(
        [[x, nd] for x, nd, _ in ZERO_CASES])
    out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    if out.returncode:
        bad.append(f"format: node failed: {out.stderr.strip()[:200]}")
        return
    for (x, nd, want), got in zip(ZERO_CASES, json.loads(out.stdout)):
        if got != want:
            bad.append(f"format: pct({x}, {nd}) in what-if.js gives {got}, want {want}")


def check_built(dist: Path, d: dict, bad: list) -> int:
    n = 0
    for t in d["companies"]:
        page = dist / "stock" / t / "index.html"
        wi = dist / "stock" / t / "what-if" / "index.html"
        if not page.exists():
            continue
        s = page.read_text(encoding="utf-8")
        if 'class="wi-bar"' not in s or 'href="what-if/"' not in s:
            bad.append(f"{t}: stock page lacks the What if bar or tab")
        if not wi.exists():
            bad.append(f"{t}: no What if page")
            continue
        h = wi.read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="wi-data">(.*?)</script>', h, re.S)
        if not m:
            bad.append(f"{t}: What if page has no data")
            continue
        data = json.loads(m.group(1).replace("<\\/", "</"))
        for c, dirs in CHANGES.items():
            for dn in dirs:
                if not data["changes"].get(c, {}).get(dn, {}).get("steps"):
                    bad.append(f"{t}: What if page has no days for {c} {dn}")
        if not data.get("gordinary"):
            bad.append(f"{t}: What if page lacks the group's ordinary days")
        for w in ("1m", "3m"):
            if not (data.get("ordw") or {}).get(w) or not (data.get("gordw") or {}).get(w):
                bad.append(f"{t}: What if page lacks ordinary {w} stretches")
        for c, dirs in data["changes"].items():
            for dn, ch in dirs.items():
                if "gcheck" not in ch:
                    bad.append(f"{t}: {c} {dn} lacks the group's check")
                for w in ("1m", "3m"):
                    cw = (ch.get("w") or {}).get(w)
                    if not cw or not cw.get("steps") or "gcheck" not in cw:
                        bad.append(f"{t}: {c} {dn} lacks the {w} window")
                        continue
                    for s_, st in cw["steps"].items():
                        if st["src"] == "own" and not st.get("g"):
                            bad.append(f"{t}: {c} {dn} {w} {s_} uses own days but lacks the group's")
                for s_, st in ch["steps"].items():
                    if st["src"] == "own" and not st.get("g"):
                        bad.append(f"{t}: {c} {dn} {s_} uses own days but lacks the group's")
        exp = data.get("expected", {})
        if data.get("peers") and exp.get("today", {}).get("peers") != wiv.rerank(data["peers"], None):
            bad.append(f"{t}: expected peer result differs from the re-rank")
        if re.search(r"\[[^\]]{1,40}\]", re.sub(r"<script.*?</script>", "", h, flags=re.S)):
            bad.append(f"{t}: bracketed placeholder on the What if page")
        if 'style="' in re.sub(r"<script.*?</script>", "", h, flags=re.S).split('<main', 1)[-1]:
            bad.append(f"{t}: inline style on the What if page (the site's CSP blocks it)")
        n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "raw" / "what_if")
    ap.add_argument("--scores", type=Path, default=ROOT / "raw" / "company_results")
    ap.add_argument("--peers", type=Path)
    ap.add_argument("--built", type=Path)
    ap.add_argument("--min-pages", type=int, default=0)
    a = ap.parse_args()
    d = json.loads(pick(a.data, "what_if_*.json").read_text())
    sc_path = pick(a.scores, "company_scores_*.csv")
    with sc_path.open(newline="") as f:
        scores = {r["ticker"]: r for r in csv.DictReader(f)}
    pin_path = a.peers or pick(sc_path.parent, "peer_inputs_*.json")
    pins = json.loads(pin_path.read_text())["companies"]
    bad: list[str] = []
    check_formats(bad)
    check_days(d, bad)
    wp = check_windows(d, bad)
    np_ = check_peers(pins, scores, bad)
    nm = check_math(d, bad)
    nb = check_built(a.built, d, bad) if a.built else 0
    if a.built and nb < a.min_pages:
        bad.append(f"only {nb} What if pages (want {a.min_pages})")
    print(f"What if checks: {len(d['companies'])} companies, peer re-rank on {np_}, "
          f"math on {nm}, built pages {nb}; Sharadar: {d.get('sharadar')}")
    if wp:
        print("Range check passes by window (industry groups): " +
              ", ".join(f"{w} {a} of {b}" for w, (a, b) in wp.items()) +
              " (3 months is always shown as not checked)")
    for b in bad[:60]:
        print(f"::error::{b}")
    if len(bad) > 60:
        print(f"::error::... and {len(bad) - 60} more")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
