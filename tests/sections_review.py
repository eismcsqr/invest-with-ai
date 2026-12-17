"""One line per company from a sections_<date>.json, for a person to read
over the data behind the stock page sections (published beside the
preview's screenshots as review.txt).

    python tests/sections_review.py SECTIONS_DIR > review.txt
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def money(x):
    if x is None:
        return "-"
    a = abs(x)
    s = f"{a / 1e9:.1f}B" if a >= 1e9 else f"{a / 1e6:.0f}M"
    return ("-" if x < 0 else "") + s


def main() -> int:
    files = sorted(Path(sys.argv[1]).rglob("sections_*.json"))
    if not files:
        print("no sections file")
        return 0
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    print(f"asof {data['asof']}, {len(data['companies'])} companies\n")
    for t, c in sorted(data["companies"].items()):
        f = c.get("financials") or {}
        o = c.get("outlook") or {}
        seg = c.get("segments") or {}
        st = c.get("strategy") or {}
        ys = f.get("years", [])
        q = f.get("quarters", [])
        m = o.get("momentum") or {}
        b = o.get("booked") or {}
        inv = o.get("inventory") or {}
        parts = [
            t,
            f"FY{ys[0]['fy']}-{ys[-1]['fy']}({len(ys)}) rev {money(ys[-1]['revenue'])}" if ys else "no years",
            f"q{len(q)} last {q[-1]['end']} {money(q[-1]['revenue'])}" if q else "no quarters",
            f"ttm {money((f.get('ttm') or {}).get('revenue'))}",
            f"{o.get('word') or '-'}/{o.get('confidence') or '-'}",
            f"mom {m.get('latest')} vs {m.get('pace')}" if m else "mom -",
            (f"booked {b.get('growth')} vs {b.get('revenue_growth')}{' HELD' if b.get('review') else ''}" if b else
             f"inv {inv.get('days')}d vs {inv.get('days_before')}d" if inv else "second -"),
        ]
        lines = (seg.get("lines") or {}).get("rows", [])
        regions = (seg.get("regions") or {}).get("rows", [])
        parts.append("lines " + ("; ".join(f"{r['name']} {r['share']:.0f}%" for r in lines[:6]) or "-"))
        parts.append("regions " + ("; ".join(f"{r['name']} {r['share']:.0f}%" for r in regions[:5]) or "-"))
        sl = st.get("lines", [])
        parts.append("strategy " + ("; ".join(f"{x['name']}={x['tag']}{'' if x['fresh'] else '(old)'}"
                                             for x in sl) or "-"))
        parts.append("company quote " + ("yes" if st.get("company") else "no"))
        docs = ", ".join(f"{d['kind']} {d['filed']}" for d in st.get("docs", []))
        parts.append(f"docs [{docs}]")
        if seg.get("tried") or seg.get("axes"):
            parts.append(f"seg tried {seg.get('tried')} axes {seg.get('axes')}")
        if c.get("errors"):
            parts.append("ERRORS " + " | ".join(c["errors"]))
        print(" · ".join(parts))
        for x in sl[:2]:
            print(f"    {x['name']}: {x['quote'][:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
