"""Temporary diagnostic for the company card bugs (not for merge)."""
import csv, sys, json, datetime as dt
from collections import Counter
from pathlib import Path
sys.path.insert(0, "scripts")
import company_measures as cm, edgar_fundamentals as ef, site_scores as ss
import stock_view as sv

src = sorted(Path("raw/company_results").glob("company_scores_*.csv"))[-1]
rows = list(csv.DictReader(src.open()))
out = [f"rows {len(rows)} from {src.name}"]
asof = rows[0]["asof"]
# growth missing with a fresh filing
miss = Counter(); who = []
for r in rows:
    lf = r["latest_filing"]
    fresh = lf and (dt.date.fromisoformat(asof) - dt.date.fromisoformat(lf)).days <= 200
    for f in ("growth", "profitability", "capital"):
        if r[f + "_reading"] == "" and fresh:
            miss[f] += 1
            if f == "growth":
                ms = {k: (r.get(k + "_value", ""), r.get(k + "_pct", "")) for k in
                      ("rev_growth", "rev_accel", "deferred_growth", "deposit_growth", "tbvps_growth")}
                who.append(f"{r['ticker']} {r['broad_group']} {r['detailed_group']} {r['growth_measures']} lf={lf} " +
                           " ".join(f"{k}=({v},{p})" for k, (v, p) in ms.items() if v or p))
out.append(f"fresh filing but factor unscored: {dict(miss)}")
out += who
# headline mismatch
bad = Counter(); badlist = []
for r in rows:
    s = sv.num(r["score"])
    if s is None: continue
    lab = sv.label(s, sv.PEER_BANDS)
    if lab == "In line with peers": continue
    up = s > 0
    reads = {f: sv.num(r[f + "_reading"]) for f in ("growth", "profitability", "capital")}
    off = [f for f, x in reads.items() if x is None or (x < 0.5 if up else x > -0.5)]
    if off:
        bad[lab] += 1
        badlist.append(f"{r['ticker']} {lab} {s} " + " ".join(f"{f}={reads[f]}" for f in reads))
out.append(f"headline names a factor that doesn't match: {sum(bad.values())} {dict(bad)}")
out += badlist[:40]
for t in ("GOOGL", "AAPL"):
    r = next((x for x in rows if x["ticker"] == t), None)
    if r:
        out.append(t + " " + " ".join(f"{k}={r[k]}" for k in r if k.startswith(("growth","profitability","capital","score","confidence","latest","peers","rev_","deferred"))))
# explain revenue rows for GOOGL
for cik in ("0001652044",):
    facts = ss.get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json")
    art, arq, notes = ef.company_rows(facts, None)
    out.append(f"CIK {cik} notes {notes}")
    for cal, filed, v in art[-14:]:
        out.append(f"  cal {dt.date.fromordinal(cal)} filed {dt.date.fromordinal(filed)} rev {v.get('revenue')} defrev {v.get('deferredrev')}")
    fx = ef.Facts(facts)
    for acc, (form, filed, end) in sorted(fx.filings.items(), key=lambda x: x[1][1])[-10:]:
        out.append(f"  filing {acc} {form} filed {dt.date.fromordinal(filed)} end {dt.date.fromordinal(end)}")
    g = facts.get("us-gaap", {})
    for tag in ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "ContractWithCustomerLiability",
                "ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent", "ContractWithCustomerLiabilityNoncurrent"):
        u = g.get(tag, {}).get("units", {}).get("USD", [])
        last = sorted(u, key=lambda f: f.get("filed", ""))[-4:]
        out.append(f"  tag {tag}: {len(u)} facts; last " + "; ".join(f"{f.get('start','')}..{f['end']} {f['form']} {f['filed']}" for f in last))
txt = "\n".join(out)
print(txt)
Path("diag.txt").write_text(txt)
for i in range(0, len(txt), 30000):
    print("::notice title=diag%d::" % i + txt[i:i+30000].replace("%", "%25").replace("\r", "").replace("\n", "%0A"))
