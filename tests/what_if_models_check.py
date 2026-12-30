#!/usr/bin/env python3
"""Evals for the What if ways (picker design approved Dec 30, 2026).

Offline: needs the What if JSON and the ways JSON (models_<date>.json from
scripts/what_if_models.py), and optionally a built site.

1. Shape: every company with ways has both, for every change and direction
   the site offers; each step has the page's number of moves, sorted and
   finite, and its middle and 8 in 10 range are those moves' own.
2. Same steps as the page (when the What if data sits beside it): each way
   has exactly the steps the What if data has for that change and direction,
   pooled the same way.
3. Verdicts: each check's Checked or Not checked matches its own numbers
   (ranges held 75 to 90% of later days, 20 days or more), and each stock's
   total is the day-weighted mean of its checks.
4. The test: built from days before 2010 and judged on the MVP stocks' later
   days; on real data (--real) each way's ranges hold 75 to 86% of them, as
   in the research run (Similar stocks 79.6%, Learning model 78.2%).
5. The stretch: a made-up pool mapped so its 10th, 50th and 90th
   percentiles land on the asked ones keeps its order and lands on them.
6. Built site (with --built): each What if page carries the ways it has
   data for, the same moves as the ways JSON, and a picker whose test lines
   give the same percentages; a way with no data is greyed out.

    python tests/what_if_models_check.py --data DIR [--built DIST] [--real]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import what_if_models as wm   # noqa: E402

CHANGES = {"rates": ["up", "down"], "inflation": ["hot", "cool"], "tariffs": ["new", "deal"],
           "oil": ["jump", "drop"], "war": ["shock"]}
WAYS = ("similar", "model")


def pick(path: Path, pattern: str) -> Path | None:
    if path.is_dir():
        files = sorted(path.glob(pattern))
        return files[-1] if files else None
    return path


def check_shape(mj: dict, wi: dict, bad: list) -> int:
    n = 0
    grid = mj["grid"]
    for t, comp in mj["companies"].items():
        g = (wi["companies"].get(t) or {}).get("group") if wi else None
        gch = wi["groups"][g]["changes"] if g else None
        for way in WAYS:
            if not comp.get(way):
                bad.append(f"{t}: no {way} way")
                continue
            for c, dirs in CHANGES.items():
                for d in dirs:
                    v = comp[way].get(c, {}).get(d)
                    if not v or not v.get("steps"):
                        bad.append(f"{t} {way}: no steps for {c} {d}")
                        continue
                    if gch:
                        site = {s: st["pooled"] for s, st in gch[c][d]["steps"].items() if st}
                        mine = {s: st["pooled"] for s, st in v["steps"].items()}
                        if site != mine:
                            bad.append(f"{t} {way} {c} {d}: steps {mine} differ from the page's {site}")
                    for s, st in v["steps"].items():
                        m = np.array(st["m"], dtype=float)
                        if len(m) != grid or not np.isfinite(m).all() or (np.diff(m) < -1e-12).any():
                            bad.append(f"{t} {way} {c} {d} {s}: moves not {grid} sorted numbers")
                            continue
                        q = wm.quant(m, wm.QS)
                        if not (math.isclose(st["lo"], q[0], abs_tol=2e-5) and math.isclose(st["mid"], q[1], abs_tol=2e-5)
                                and math.isclose(st["hi"], q[2], abs_tol=2e-5)):
                            bad.append(f"{t} {way} {c} {d} {s}: middle or range isn't its moves' own")
                        if not (st["lo"] <= st["mid"] <= st["hi"]):
                            bad.append(f"{t} {way} {c} {d} {s}: range out of order")
                        if st["n"] < 1 or st["moves"] < st["n"]:
                            bad.append(f"{t} {way} {c} {d} {s}: day count {st['n']} or move count {st['moves']} wrong")
                    n += 1
    return n


def check_verdicts(mj: dict, bad: list) -> tuple[int, int]:
    lo, hi = mj["range_ok"]
    k = ok = 0
    for t, comp in mj["companies"].items():
        for way in WAYS:
            num = den = cnt = passed = 0
            for c, dirs in (comp.get(way) or {}).items():
                for d, v in dirs.items():
                    chk = v.get("check") or {}
                    k += 1
                    if chk.get("inside") is None:
                        if chk.get("range_ok"):
                            bad.append(f"{t} {way} {c} {d}: Checked with no later days")
                        continue
                    want = chk["test"] >= wm.MIN_TEST and lo <= chk["inside"] <= hi
                    if bool(chk["range_ok"]) != want:
                        bad.append(f"{t} {way} {c} {d}: verdict {chk['range_ok']} but {chk['inside']} of {chk['test']} days")
                    ok += bool(chk["range_ok"])
                    num += chk["inside"] * chk["test"]
                    den += chk["test"]
                    cnt += 1
                    passed += bool(chk["range_ok"])
            tot = comp.get(way + "_total")
            if den and (not tot or not math.isclose(tot["inside"], num / den, abs_tol=6e-4)
                        or tot["test"] != den or tot["changes"] != cnt or tot["passed"] != passed):
                bad.append(f"{t} {way}: total {tot} isn't the mean of its checks ({num / den:.3f} of {den})")
            if not den and tot:
                bad.append(f"{t} {way}: a total with no checks")
    return ok, k


def check_test(mj: dict, real: bool, bad: list) -> None:
    for way in WAYS:
        tt = mj["test"].get(way) or {}
        ins = tt.get("inside")
        if ins is None or not tt.get("moves"):
            bad.append(f"{way}: no test result")
            continue
        band = (0.75, 0.86) if real else (0.5, 1.0)
        if not band[0] <= ins <= band[1]:
            bad.append(f"{way}: ranges held {ins:.1%} of later days, outside {band[0]:.0%} to {band[1]:.0%}")
    if mj.get("split") != 2010:
        bad.append(f"test split is {mj.get('split')}, not 2010")


def check_stretch(bad: list) -> None:
    rnd = np.random.default_rng(1230)
    pool = np.sort(rnd.standard_t(4, 5000))
    src = wm.quant(pool, wm.QS)
    for dst in ([-2.0, 0.1, 1.5], [-0.5, -0.4, 3.0], [-1, 0, 1]):
        out = wm.stretch(pool, src, np.array(dst, dtype=float))
        if (np.diff(out) < -1e-12).any():
            bad.append(f"stretch to {dst} breaks the order")
        q = wm.quant(out, wm.QS)
        if not np.allclose(q, dst, atol=1e-9):
            bad.append(f"stretch to {dst} lands on {q.round(4).tolist()}")
    g = wm.grid_of(pool)
    if len(g) != wm.GRID or (np.diff(g) < 0).any():
        bad.append("grid_of doesn't give the page's sorted moves")


def check_built(dist: Path, mj: dict, wi: dict, bad: list) -> int:
    n = 0
    split = str(mj["split"])
    for t in wi["companies"]:
        f = dist / "stock" / t / "what-if" / "index.html"
        if not f.exists():
            continue
        h = f.read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="wi-data">(.*?)</script>', h, re.S)
        if not m:
            continue
        data = json.loads(m.group(1).replace("<\\/", "</"))
        comp = mj["companies"].get(t)
        ways = data.get("models") or {}
        if 'class="mpick"' not in h:
            bad.append(f"{t}: What if page has no picker")
            continue
        for way in WAYS:
            radio = re.search(rf'<input type="radio" name="wi-method" value="{way}"[^>]*>', h)
            if not radio:
                bad.append(f"{t}: picker lacks {way}")
                continue
            has = bool(comp and comp.get(way))
            if (way in ways) != has:
                bad.append(f"{t}: page {'has' if way in ways else 'lacks'} {way} but the ways file {'has' if has else 'lacks'} it")
            if ("disabled" in radio.group(0)) == has:
                bad.append(f"{t}: {way} is {'greyed out' if has else 'usable'} on the picker")
            if not has:
                continue
            for c, dirs in comp[way].items():
                for d, v in dirs.items():
                    for s, st in v["steps"].items():
                        if ways[way]["changes"][c][d]["steps"][s]["m"] != st["m"]:
                            bad.append(f"{t} {way} {c} {d} {s}: page moves differ from the ways file")
            tot = comp.get(way + "_total")
            if tot:
                pct = round(tot["inside"] * 100)
                if f"held {pct}% of" not in h and f"held only {pct}% of" not in h:
                    bad.append(f"{t}: picker doesn't give {way}'s {pct}%")
        if 'value="own" data-method="own" checked' not in h:
            bad.append(f"{t}: the standard way isn't picked to start")
        if split not in h:
            bad.append(f"{t}: picker doesn't name {split}")
        n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "raw" / "what_if")
    ap.add_argument("--built", type=Path)
    ap.add_argument("--real", action="store_true", help="real data: hold the test to 75 to 86%")
    ap.add_argument("--min-companies", type=int, default=1)
    a = ap.parse_args()
    mf = pick(a.data, "models_*.json")
    wf = pick(a.data, "what_if_*.json")
    if not mf or not mf.exists():
        print("::error::no models_*.json")
        return 1
    mj = json.loads(mf.read_text())
    # The page's steps to compare with, when the What if data sits beside it.
    wi = json.loads(wf.read_text()) if wf and wf.exists() else None
    if a.built and not wi:
        bad_early = "built-site checks need the What if data beside the ways"
        print(f"::error::{bad_early}")
        return 1
    bad: list[str] = []
    check_stretch(bad)
    ns = check_shape(mj, wi, bad)
    ok, k = check_verdicts(mj, bad)
    check_test(mj, a.real, bad)
    nb = check_built(a.built, mj, wi, bad) if a.built else 0
    if len(mj["companies"]) < a.min_companies:
        bad.append(f"ways for {len(mj['companies'])} companies (want {a.min_companies})")
    t = mj["test"]
    print(f"What if ways: {len(mj['companies'])} companies, {ns} change tables, {ok} of {k} checks pass, "
          f"built pages {nb}; test since {mj['split']}: Similar stocks {t['similar']['inside']:.1%}, "
          f"Learning model {t['model']['inside']:.1%} of {t['model']['moves']:,} later moves")
    inaim = {w: sum(1 for c in mj["companies"].values() if (c.get(w + "_total") or {}).get("inside") is not None
                    and 0.745 <= c[w + "_total"]["inside"] <= 0.905) for w in WAYS}
    print("Stocks whose ranges held 75 to 90% of their later days: " +
          ", ".join(f"{w} {n} of {len(mj['companies'])}" for w, n in inaim.items()))
    for b in bad[:60]:
        print(f"::error::{b}")
    if len(bad) > 60:
        print(f"::error::... and {len(bad) - 60} more")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
