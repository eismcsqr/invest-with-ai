"""Temporary diagnostic: why revenue is missing (not for merge)."""
import sys, datetime as dt
sys.path.insert(0, "scripts")
import edgar_fundamentals as ef, site_scores as ss

D = lambda o: dt.date.fromordinal(o).isoformat() if o else "-"
TAGS = ef.TAGS["revenue"]
CIKS = {"GOOGL": "0001652044", "AOS": "0000091142", "PEP": "0000077476", "XOM": "0000034088"}
for t, cik in CIKS.items():
    out = [t]
    facts = ss.get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json")["facts"]
    fx = ef.Facts(facts)
    art, _, _ = ef.company_rows(facts, None)
    out.append("rows: " + " ".join(f"{D(c)}/{D(f)}/{'R' if v.get('revenue') else '-'}" for c, f, v in art[-9:]))
    fl = sorted(fx.filings.items(), key=lambda x: x[1][1])
    for acc, (form, filed, end) in fl[-6:]:
        out.append(f"filing {form} filed {D(filed)} end {D(end)}")
        for tag in TAGS:
            got = fx.tags.get(tag)
            if not got:
                continue
            fy = fx.duration(tag, end, filed, 330, 380)
            ytd = None
            for lo, hi in ((260, 285), (170, 190), (80, 100)):
                ytd = fx.duration(tag, end, filed, lo, hi)
                if ytd: break
            s = f"  {tag[:40]} fy={'Y' if fy else '-'}"
            if ytd:
                start, val, fld, e = ytd
                dur = e - start
                lfy = fx.duration(tag, start - 1, filed, 330, 380, tol=5)
                pr = fx.duration(tag, end - 365, filed, dur - 12, dur + 12, tol=8)
                s += f" ytd {D(start)}..{D(e)} lastfy={'Y' if lfy else '-'} prior={'Y' if pr else '-'}"
                if not pr:
                    ends, by = got
                    near = [(D(st), D(e2)) for e2 in ends if abs(e2 - (end - 365)) <= 20 for st, _, _ in by[e2]]
                    s += f" near={near[:6]}"
            else:
                s += " ytd=-"
            s += f" ttm={'Y' if fx.ttm(tag, end, filed, form.startswith('10-K')) is not None else '-'}"
            out.append(s)
    txt = "\n".join(out)
    print(txt)
    for i in range(0, len(txt), 3800):
        print(f"::notice title={t}-{i}::" + txt[i:i+3800].replace("%", "%25").replace("\n", "%0A"))
