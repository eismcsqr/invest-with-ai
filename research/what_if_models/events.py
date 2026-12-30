"""Past event days for the What if research, with the site's current
grouping ("current") and a finer grouping ("finer"):

- rates, inflation, oil, war: finer size bins from each day's own size
  (a rules pass on numbers already in the data);
- tariffs: a language-model grade of each Federal Register title
  (tariff_grades.csv: raise / lower / none, 0 to 3), so routine notices
  stop counting as tariff news.
"""
from __future__ import annotations

import bisect
import csv
import re
from pathlib import Path

START = "1994-01-01"


def _read(p: Path) -> list[dict]:
    with p.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _bins(x: float, edges: list[float]) -> int:
    return bisect.bisect_right(edges, x)


def load(root: Path, grades: Path) -> list[dict]:
    ev = []
    y2 = {r["date"]: float(r["value"]) for r in _read(root / "data/fred/DGS2.csv") if r["value"] not in ("", ".")}
    yd = sorted(y2)
    for r in _read(root / "data/events/fomc_decisions.csv"):
        d = r["date"]
        if d < START or d not in y2:
            continue
        i = bisect.bisect_left(yd, d)
        if i == 0:
            continue
        bp = (y2[d] - y2[yd[i - 1]]) * 100
        a = abs(bp)
        if a < 5:
            continue
        step = 0 if a < 10 else 1 if a < 20 else 2
        ev.append(dict(day0=d, change="rates", dir="up" if bp > 0 else "down", size=a, days=1,
                       cur=step, fine=_bins(a, [7.5, 10, 15, 20])))
    for r in _read(root / "data/events/release_first_prints.csv"):
        if r["series_id"] != "CPILFESL" or not r["data_surprise_pp"] or r["release_date"] < START:
            continue
        s = float(r["data_surprise_pp"])
        a = abs(s)
        if a < 0.05:
            continue
        step = 0 if a < 0.1 else 1 if a < 0.2 else 2
        ev.append(dict(day0=r["release_date"], change="inflation", dir="hot" if s > 0 else "cool", size=a,
                       days=1, cur=step, fine=_bins(a, [0.075, 0.1, 0.15, 0.2])))
    g = {r["event_id"]: r for r in _read(grades)}
    for r in _read(root / "data/events/pull/market_events.csv"):
        if r.get("role") != "main" or r["date"] < START:
            continue
        typ, sub, d = r["type"], r["subtype"], r["day0"]
        if typ.startswith("Trade"):
            if "uncertainty" in sub:
                continue
            if sub == "trade agreement":
                cdir, cstep = "deal", 0
            elif re.search(r"232|301|executive", sub):
                cdir, cstep = "new", 1
            else:
                cdir, cstep = "new", 0
            gr = g.get(r["event_id"])
            gd, gg = (gr["direction"], int(gr["grade"])) if gr else ("none", 0)
            if gd == "raise" and gg >= 1:
                fdir, fstep = "new", gg - 1          # 0 narrow, 1 notable, 2 broad
            elif gd == "lower" and gg >= 1:
                fdir, fstep = "deal", 0
            else:
                fdir, fstep = "quiet", 0             # notices with no real tariff change
            ev.append(dict(day0=d, change="tariffs", dir=cdir, size=float(gg), days=2, cur=cstep,
                           fdir=fdir, fine=fstep, grade=gg, gdir=gd))
        elif typ.startswith("Energy"):
            m = re.search(r"([+-]?\d+(?:\.\d+)?)% in a day", r["detail"])
            if not m:
                continue
            a = abs(float(m.group(1)))
            step = 0 if a < 8 else 1 if a < 12 else 2
            ev.append(dict(day0=d, change="oil", dir="jump" if "jump" in sub else "drop", size=a, days=2,
                           cur=step, fine=_bins(a, [6, 8, 10, 12])))
        elif typ.startswith("Geopolitical"):
            m = re.search(r"above (\d+(?:\.\d+)?)%", r["detail"])
            p = float(m.group(1)) if m else 0.0
            esc = "escalation" in sub
            step = 1 if (esc or p >= 99) else 0
            ev.append(dict(day0=d, change="war", dir="shock", size=p + (1 if esc else 0), days=2, cur=step,
                           fine=3 if esc else _bins(p, [97, 99, 99.5])))
    for e in ev:
        e.setdefault("fdir", e["dir"])
        e.setdefault("grade", -1)
        e["cur_cell"] = (e["change"], e["dir"], e["cur"])
        e["fine_cell"] = (e["change"], e["fdir"], e["fine"])
    ev.sort(key=lambda e: e["day0"])
    return ev
