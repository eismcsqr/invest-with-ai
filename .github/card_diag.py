"""Temporary diagnostic (not for merge): counts after the fix, card text."""
import csv, sys, datetime as dt
from collections import Counter
from pathlib import Path
sys.path.insert(0, "scripts")
import edgar_fundamentals as ef, site_scores as ss, stock_view as sv
from stock_mapping import Mapper

src = sorted(Path("raw/company_results").glob("company_scores_*.csv"))[-1]
rows = list(csv.DictReader(src.open()))
out = [f"rows {len(rows)} scored {sum(1 for r in rows if r['score'])}"]
miss = Counter(); who = []
for r in rows:
    lf = r["latest_filing"]
    fresh = lf and (dt.date.fromisoformat(r["asof"]) - dt.date.fromisoformat(lf)).days <= 200
    for f in ("growth", "profitability", "capital"):
        if r[f + "_reading"] == "" and fresh:
            miss[f] += 1
            who.append(f"{r['ticker']}:{f[0]}")
out.append(f"fresh but unscored: {dict(miss)} " + " ".join(who))
m = Mapper(); bad = 0; labs = Counter()
for r in rows:
    link = m.link(r.get("detailed_group", ""), r.get("broad_group", ""))
    c = sv.company_pillar(r, link["detailed_name"])
    labs[c["label"]] += 1
    if r["ticker"] in ("AAPL", "GOOGL", "PEP", "AOS"):
        out.append(f"{r['ticker']} | {c['label']} | {c['headline']} | " +
                   " ; ".join(f"{x['factor']}: {x['word']}: {x['line']}" for x in c["factors"]))
out.append(f"labels {dict(labs)}")
facts = ss.get_json("https://data.sec.gov/api/xbrl/companyfacts/CIK0000091142.json")["facts"]["us-gaap"]
for tag in ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", "Assets"):
    u = facts.get(tag, {}).get("units", {}).get("USD", [])
    sel = [x for x in u if x["end"].startswith("2024-12") or x["filed"].startswith("2025-0")]
    out.append(f"AOS {tag}: " + "; ".join(f"{x.get('start','')}..{x['end']} {x['form']} {x['filed']}" for x in sel[:8]))
txt = "\n".join(out)
print(txt)
for i in range(0, len(txt), 3800):
    print(f"::notice title=d-{i}::" + txt[i:i+3800].replace("%", "%25").replace("\n", "%0A"))
