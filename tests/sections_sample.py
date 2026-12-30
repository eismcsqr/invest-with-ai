"""Made-up SEC data for the stock page sections, for testing offline.

Builds fake companyfacts (XBRL numbers), a fake XBRL instance with business
lines and regions, and fake filing text for the sample tickers in
tests/site_sample.py, then runs them through the real code in
scripts/stock_sections.py (financials, outlook, segments, strategy) and
writes what the site build reads:

    OUT_DIR/sections_<date>.json      like raw/sections/
    OUT_DIR/text/<sha1 of url>.txt    the filing text each quote came from

It also checks the arithmetic on cases built to catch mistakes: a fourth
quarter taken as the year minus nine months, cash flow given only as
year-to-date, a 10-for-1 stock split, a short history (CoreWeave, since
FY2023), a company with no SEC numbers at all (Astera Labs), business lines
that don't add up to the total (left out), and quotes that must not carry
numbers or hedging words. Every number and sentence is made up.

    python tests/sections_sample.py OUT_DIR [--asof 2026-11-28]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import stock_sections as ss   # noqa: E402

CIKS = {"AAPL": "0000320193", "NVDA": "0001045810", "MSFT": "0000789019", "CRM": "0001108524",
        "WMT": "0000104169", "CRWV": "0001769628", "ALAB": "0001736297"}

# (first fiscal year, revenue that year in $B, yearly growth, operating margin,
#  shares in billions, extra)
SHAPES = {
    "AAPL": (2011, 108.0, 0.07, 0.29, 6.5, {"inventory": True, "lines": "apple"}),
    "NVDA": (2011, 4.0, 0.33, 0.25, 0.6, {"inventory": True, "split": 2024, "lines": "nvidia"}),
    "MSFT": (2011, 70.0, 0.10, 0.38, 8.4, {"rpo": 0.18, "lines": "microsoft"}),
    "CRM": (2011, 2.3, 0.24, 0.10, 0.9, {"rpo": 0.62, "lines": "bad_sum"}),   # booked jump: held
    "WMT": (2011, 440.0, 0.03, 0.045, 3.3, {"inventory": True, "lines": "places"}),
    "CRWV": (2023, 0.23, 1.60, -0.05, 0.45, {"rpo": 1.5, "lines": "split"}),                     # short history
}
NO_DATA = {"ALAB"}
LAST_FY = 2025        # fiscal years end Dec 31; Q1 to Q3 2026 are filed too

LINES = {
    # "Products" is a subtotal on the same axis, as in Apple's filings: it must be dropped.
    "apple": [("iPhone", 0.51), ("Services", 0.24), ("Mac", 0.08), ("iPad", 0.07),
              ("Wearables, Home and Accessories", 0.10), ("Products", 0.76)],
    # Segments that are places, as in Apple's segment note: regions, not lines.
    "places": [("Americas", 0.43), ("Europe", 0.26), ("Greater China", 0.17), ("Rest of Asia Pacific", 0.14)],
    "nvidia": [("Data Center", 0.88), ("Gaming", 0.08), ("Professional Visualization", 0.02),
               ("Automotive", 0.02)],
    "microsoft": [("Intelligent Cloud", 0.43), ("Productivity and Business Processes", 0.33),
                  ("More Personal Computing", 0.24)],
    "bad_sum": [("Sales Cloud", 0.30), ("Service Cloud", 0.30), ("Platform", 0.25)],  # adds to 85%
    # Two segments and a small remainder (Applied Materials), plus a member
    # whose label is only "Total" (Hewlett Packard Enterprise).
    "amat": [("Semiconductor Systems", 0.72), ("Applied Global Services", 0.24), ("Extra", 0.10)],
    # A plain product-or-service split (Intuit's "Service" and "Product and
    # other"), with reporting segments beside it that carry operating income.
    "split": [("Service", 0.90), ("Product and other", 0.10)],
}
SPLIT_SEGMENTS = [("Cloud Platform", 0.70, 0.18), ("Managed Hosting", 0.30, -0.04)]
LABELS = {"Extra": "Total"}
REGIONS = [("US", 0.45), ("CN", 0.18), ("JP", 0.07), ("RestOfWorldMember", 0.30)]

# Filing text. Sentences meant to be picked carry a direction word; the
# others are there to be passed over (numbers, hedging, too short).
TEXT = {
    "iPhone": "We introduced the new iPhone lineup with a faster chip and a brighter display for consumers.",
    "Services": "We expanded Services into new markets reaching more people with offerings for consumers and businesses.",
    "Mac": "Mac continued to sell through our retail stores and online to individuals and businesses alike.",
    "iPad": "The company launched new iPad models designed for students and education institutions.",
    "Wearables, Home and Accessories": "Wearables, Home and Accessories added new features for health tracking "
                                       "used by consumers around the world.",
    # Data Center stays the course while the small Gaming line launches
    # something: Gaming must still not be called the main push.
    "Data Center": "Data Center kept serving hyperscalers and cloud service providers through the same "
                   "partners.",
    "Gaming": "Gaming launched a next-generation graphics card family aimed at gamers and creators.",
    "Professional Visualization": "Professional Visualization kept serving enterprises with workstation "
                                  "products through the same channel partners.",
    "Automotive": "Automotive is introducing a new platform for self-driving systems used by automakers.",
    "Intelligent Cloud": "Intelligent Cloud is adding capacity in our data centers to meet demand from "
                         "enterprises and developers.",
    "Productivity and Business Processes": "Productivity and Business Processes moved more customers to "
                                           "new per-user pricing for businesses of every size.",
    "More Personal Computing": "More Personal Computing introduced new devices for consumers and businesses.",
}
LAST_YEAR_TEXT = {
    "iPhone": "We introduced the new iPhone lineup with an improved camera system for consumers.",
    "Services": "Services kept growing through the same set of offerings that consumers already use today.",
    "Data Center": "Data Center introduced a new accelerator family for cloud service providers and enterprises.",
    "Intelligent Cloud": "Intelligent Cloud is adding capacity in our data centers for enterprises worldwide.",
}
NOISE = [
    # A sentence naming several lines is about none of them, and a list of
    # what the company sells isn't a plan: neither may be picked.
    "Today, the company leads the world in innovation with iPhone, iPad, Mac and Services, and we introduced new ideas.",
    "The Company designs, manufactures and markets smartphones, computers, tablets, wearables and accessories.",
    # How revenue is booked isn't a plan, even with a direction word in it.
    "Services revenue is recognized ratably as we satisfy the performance obligation for new customers and businesses.",
    "Revenue grew 12% to $94.9 billion in the quarter.",
    # A line named as one item of a list, a product definition, and a hedging
    # note: none says where the line is headed, though each has a direction word.
    "Net sales include fees, which include commissions and shipping fees, Mac sales, advertising, and new subscriptions.",
    "•iPad: We introduced a new range of tablets for students and new customers.",
    "Management uses the adjustment for hedged exposures for the iPhone segment to reflect new programs.",
    "For reporting purposes the company comprises two segments: iPhone and new Services offerings.",
    "It also announced new tools for Gemini, Copilot, and Wearables, Home and Accessories partners.",
    "New Services customers sharing one iPhone account are counted as a single customer.",
    "We may face risks from competition that could adversely affect results.",
    "See Note 3 for more.",
    "These results could change.",
]
COMPANY_LINE = ("Our strategy is to design and deliver products and services that people and businesses "
                "use every day.")


def qend(y: int, q: int) -> dt.date:
    return {1: dt.date(y, 3, 31), 2: dt.date(y, 6, 30), 3: dt.date(y, 9, 30), 4: dt.date(y, 12, 31)}[q]


def qstart(y: int, q: int) -> dt.date:
    return dt.date(y, 3 * q - 2, 1)


def entry(start, end, val, form, filed=None):
    e = {"end": end.isoformat(), "val": val, "form": form,
         "filed": (filed or end + dt.timedelta(days=35)).isoformat()}
    if start is not None:
        e["start"] = start.isoformat()
    return e


def quarters_of(first: int, asof: dt.date):
    """Every (year, quarter) from the first fiscal year to the latest filed."""
    out = []
    for y in range(first, asof.year + 1):
        for q in (1, 2, 3, 4):
            if qend(y, q) + dt.timedelta(days=35) <= asof:
                out.append((y, q))
    return out


def build_facts(t: str, asof: dt.date) -> dict:
    first, rev0, g, m, sh, extra = SHAPES[t]
    qs = quarters_of(first, asof)
    rev = {(y, q): rev0 * 1e9 / 4 * (1 + g) ** (y - first + (q - 1) / 4) for y, q in qs}
    opi = {k: v * m for k, v in rev.items()}
    cfo = {k: v * (m + 0.06) for k, v in rev.items()}
    cap = {k: v * 0.04 for k, v in rev.items()}
    gaap: dict[str, list] = {}

    def add(tag, unit, e):
        gaap.setdefault(tag, {"units": {unit: []}})["units"][unit].append(e)

    for (y, q) in qs:
        form = "10-K" if q == 4 else "10-Q"
        if q < 4:
            # Revenue and operating income: the quarter alone, plus year to date.
            add("Revenues", "USD", entry(qstart(y, q), qend(y, q), rev[(y, q)], form))
            add("OperatingIncomeLoss", "USD", entry(qstart(y, q), qend(y, q), opi[(y, q)], form))
            if q > 1:
                add("Revenues", "USD", entry(dt.date(y, 1, 1), qend(y, q),
                                             sum(rev[(y, k)] for k in range(1, q + 1)), form))
        else:
            # The 10-K gives the year only: the fourth quarter is the year minus nine months.
            add("Revenues", "USD", entry(dt.date(y, 1, 1), qend(y, 4), sum(rev[(y, k)] for k in range(1, 5)), form))
            add("OperatingIncomeLoss", "USD",
                entry(dt.date(y, 1, 1), qend(y, 4), sum(opi[(y, k)] for k in range(1, 5)), form))
            add("OperatingIncomeLoss", "USD",
                entry(dt.date(y, 1, 1), qend(y, 3), sum(opi[(y, k)] for k in range(1, 4)), "10-Q"))
        # Cash flow: year to date only, as companies file it.
        add("NetCashProvidedByUsedInOperatingActivities", "USD",
            entry(dt.date(y, 1, 1), qend(y, q), sum(cfo[(y, k)] for k in range(1, q + 1)), form))
        add("PaymentsToAcquirePropertyPlantAndEquipment", "USD",
            entry(dt.date(y, 1, 1), qend(y, q), sum(cap[(y, k)] for k in range(1, q + 1)), form))
        # Balance sheet at the quarter end.
        size = rev[(y, q)] * 4
        add("CashAndCashEquivalentsAtCarryingValue", "USD", entry(None, qend(y, q), size * 0.15, form))
        add("ShortTermInvestments", "USD", entry(None, qend(y, q), size * 0.10, form))
        add("LongTermDebt", "USD", entry(None, qend(y, q), size * (0.35 if t == "WMT" else 0.12), form))
        if extra.get("inventory"):
            add("InventoryNet", "USD", entry(None, qend(y, q), rev[(y, q)] * (0.30 if y < asof.year else 0.22), form))
            add("CostOfRevenue", "USD", entry(qstart(y, q), qend(y, q), rev[(y, q)] * 0.6, form))
        if extra.get("rpo"):
            k = y - first + (q - 1) / 4
            add("RevenueRemainingPerformanceObligation", "USD",
                entry(None, qend(y, q), rev[(y, q)] * 6 * (1 + g + extra["rpo"]) ** k / (1 + g) ** k, form))
    # Diluted shares by year; a 10-for-1 split shows as a jump in the later filings.
    for y in range(first, LAST_FY + 1):
        n = sh * 1e9 * (1 - 0.01 * (y - first))
        if extra.get("split") and y < extra["split"]:
            n /= 10
        add("WeightedAverageNumberOfDilutedSharesOutstanding", "shares",
            entry(dt.date(y, 1, 1), qend(y, 4), n, "10-K"))
    return {"us-gaap": gaap}


def instance_xml(kind: str, total: float, start: dt.date, end: dt.date) -> bytes:
    """A small XBRL instance: revenue by business line and by region for the
    latest year and the year before."""
    ctx, facts = [], []

    def context(cid, s, e, axis=None, member=None, extra=""):
        dims = (f'<xbrli:segment><xbrldi:explicitMember dimension="{axis}">{member}</xbrldi:explicitMember>'
                f'{extra}</xbrli:segment>') if axis else ""
        ctx.append(f'<xbrli:context id="{cid}"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>'
                   f'{dims}</xbrli:entity><xbrli:period><xbrli:startDate>{s}</xbrli:startDate>'
                   f'<xbrli:endDate>{e}</xbrli:endDate></xbrli:period></xbrli:context>')

    for yr, (s, e), size in (("now", (start, end), total), ("prior", (start.replace(year=start.year - 1),
                                                                    end.replace(year=end.year - 1)), total / 1.08)):
        context(f"T_{yr}", s, e)
        facts.append(f'<us-gaap:Revenues contextRef="T_{yr}" unitRef="usd" decimals="-6">{size:.0f}</us-gaap:Revenues>')
        for i, (name, share) in enumerate(LINES[kind]):
            mem = "x:" + name.replace(",", "").replace(" ", "") + "Member"
            if kind == "nvidia":
                # Segment revenue with a second axis marking it as an operating
                # segment, as newer filings (Alphabet, Intel) tag it.
                context(f"L{i}_{yr}", s, e, "us-gaap:StatementBusinessSegmentsAxis", mem,
                        '<xbrldi:explicitMember dimension="srt:ConsolidationItemsAxis">'
                        'srt:OperatingSegmentsMember</xbrldi:explicitMember>')
            else:
                context(f"L{i}_{yr}", s, e, "srt:ProductOrServiceAxis", mem)
            v = size * share * (1.0 if yr == "now" else 1 + 0.02 * (i - 2))
            facts.append(f'<us-gaap:Revenues contextRef="L{i}_{yr}" unitRef="usd" decimals="-6">{v:.0f}</us-gaap:Revenues>')
            if kind == "nvidia":
                # Operating income for each segment, so the page shows each
                # line's margin (Automotive loses money).
                m = {"Data Center": 0.62, "Gaming": 0.35, "Professional Visualization": 0.30, "Automotive": -0.12}[name]
                facts.append(f'<us-gaap:OperatingIncomeLoss contextRef="L{i}_{yr}" unitRef="usd" decimals="-6">'
                             f'{v * m:.0f}</us-gaap:OperatingIncomeLoss>')
        if kind == "split":
            for i, (name, share, m) in enumerate(SPLIT_SEGMENTS):
                mem = "x:" + name.replace(" ", "") + "Member"
                context(f"S{i}_{yr}", s, e, "us-gaap:StatementBusinessSegmentsAxis", mem)
                v = size * share * (1.0 if yr == "now" else 1 + 0.05 * (1 - 2 * i))
                facts.append(f'<us-gaap:Revenues contextRef="S{i}_{yr}" unitRef="usd" decimals="-6">{v:.0f}</us-gaap:Revenues>')
                facts.append(f'<us-gaap:OperatingIncomeLoss contextRef="S{i}_{yr}" unitRef="usd" decimals="-6">'
                             f'{v * m:.0f}</us-gaap:OperatingIncomeLoss>')
        if kind == "places":
            # The company's own axis for what it sells, named as Analog Devices names its
            # end-market axis (the word Customer in it doesn't make it a customer axis).
            for i, (name, share) in enumerate([("Grocery", 0.6), ("General Merchandise", 0.4)]):
                context(f"P{i}_{yr}", s, e, "x:RevenueFromContractWithCustomerEndMarketAxis", f"x:{name.replace(' ', '')}Member")
                facts.append(f'<us-gaap:Revenues contextRef="P{i}_{yr}" unitRef="usd" decimals="-6">'
                             f'{size * share:.0f}</us-gaap:Revenues>')
        for i, (code, share) in enumerate(REGIONS):
            mem = ("country:" + code) if len(code) == 2 else "x:" + code
            context(f"R{i}_{yr}", s, e, "srt:StatementGeographicalAxis", mem)
            # Microsoft here files regions as contract revenue beside a
            # "Revenues" total, as Alphabet and Netflix do.
            rt = "RevenueFromContractWithCustomerExcludingAssessedTax" if kind == "microsoft" else "Revenues"
            facts.append(f'<us-gaap:{rt} contextRef="R{i}_{yr}" unitRef="usd" decimals="-6">'
                         f'{size * share:.0f}</us-gaap:{rt}>')
    return ('<?xml version="1.0"?><xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" '
            'xmlns:xbrldi="http://xbrl.org/2006/xbrldi" xmlns:us-gaap="http://fasb.org/us-gaap/2025" '
            'xmlns:srt="http://fasb.org/srt/2025" xmlns:country="http://xbrl.sec.gov/country/2025" '
            'xmlns:x="http://example.com/x">' + "".join(ctx) + "".join(facts) + "</xbrli:xbrl>").encode()


def lab_xml(kind: str) -> bytes:
    """Labels for the made-up members (the real lab file gives the names shown)."""
    rows = []
    names = [n for n, _ in LINES[kind]] + ([n for n, _, _ in SPLIT_SEGMENTS] if kind == "split" else [])
    for name in names:
        mem = "x_" + name.replace(",", "").replace(" ", "") + "Member"
        rows.append(f'<link:loc xlink:type="locator" xlink:href="x.xsd#{mem}" xlink:label="loc_{mem}"/>'
                    f'<link:label xlink:type="resource" xlink:label="lab_{mem}" '
                    f'xlink:role="http://www.xbrl.org/2003/role/terseLabel">{LABELS.get(name, name)} [Member]</link:label>'
                    f'<link:labelArc xlink:type="arc" xlink:from="loc_{mem}" xlink:to="lab_{mem}"/>')
    return ('<?xml version="1.0"?><link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink"><link:labelLink>' + "".join(rows)
            + "</link:labelLink></link:linkbase>").encode()


def docs_for(t: str, cik: str, kind: str | None, asof: dt.date) -> list[dict]:
    """Fake filing text, newest first, in the shape stock_sections.documents returns."""
    def url(acc, name):
        return ss.ARCHIVE.format(cik=int(cik), acc=acc, name=name)

    names = [n for n, _ in LINES.get(kind, [])]
    body = "\n".join([COMPANY_LINE] + NOISE + [TEXT[n] for n in names if n in TEXT])
    last = "\n".join([COMPANY_LINE] + [LAST_YEAR_TEXT[n] for n in names if n in LAST_YEAR_TEXT])
    q3 = qend(asof.year, 3) + dt.timedelta(days=30)
    k = dt.date(asof.year, 2, 10)
    return [
        {"kind": "release", "filed": (q3 - dt.timedelta(days=2)).isoformat(),
         "url": url("000000000026000101", "ex99-1.htm"), "text": "\n".join(NOISE)},
        {"kind": "10-Q", "filed": q3.isoformat(), "url": url("000000000026000102", f"{t.lower()}-10q.htm"),
         "text": body},
        {"kind": "10-K", "filed": k.isoformat(), "url": url("000000000026000011", f"{t.lower()}-10k.htm"),
         "text": body},
        {"kind": "10-K last year", "filed": k.replace(year=k.year - 1).isoformat(),
         "url": url("000000000025000011", f"{t.lower()}-10k.htm"), "text": last},
    ]


def one(t: str, asof: dt.date) -> dict:
    cik = CIKS[t]
    res = {"ticker": t, "cik": cik, "errors": []}
    if t in NO_DATA:
        res["errors"].append("financials: no SEC numbers yet")
        return res
    facts = build_facts(t, asof)
    res["financials"] = ss.financials(facts, asof)
    res["outlook"] = ss.outlook(facts, res["financials"], asof)
    kind = SHAPES[t][5].get("lines")
    seg = {}
    if kind:
        y = asof.year
        total = sum(v for v in [1.0]) * 3.9e11 if t == "AAPL" else 1e11
        seg = ss.segment_tables(instance_xml(kind, total, dt.date(y, 1, 1), qend(y, 3)),
                                ss.member_labels(lab_xml(kind)))
        seg.update({"form": "10-Q", "filed": (qend(y, 3) + dt.timedelta(days=30)).isoformat(),
                    "url": ss.ARCHIVE.format(cik=int(cik), acc="000000000026000102", name=f"{t.lower()}-10q.htm")})
    res["segments"] = seg
    real_documents = ss.documents
    ss.documents = lambda _cik, _fl, _today: docs_for(t, cik, kind, asof)
    try:
        res["strategy"] = ss.strategy(cik, [], (seg.get("lines") or {}).get("rows", []), asof)
    finally:
        ss.documents = real_documents
    # The stock page rethink: the chief executive's latest revenue forecast
    # from the earnings release, and who signed the latest certification.
    if t == "NVDA":
        res["strategy"]["guidance"] = {
            "low": 104e9, "high": 108e9, "filed": (qend(asof.year, 3) + dt.timedelta(days=28)).isoformat(),
            "url": ss.ARCHIVE.format(cik=int(cik), acc="000104581026000099", name="q3fy27pr.htm"),
            "sentence": "Revenue is expected to be $106.0 billion, plus or minus 2%."}
    checks = {"MSFT": "Satya Nadella", "CRM": "Brian Millham", "NVDA": "Jensen Huang"}
    if t in checks:
        res["ceo_check"] = {"form": "10-Q", "filed": (qend(asof.year, 3) + dt.timedelta(days=30)).isoformat(),
                            "name": checks[t], "officer_change_after": "",
                            "url": ss.ARCHIVE.format(cik=int(cik), acc="000000000026000102", name="ex31-1.htm")}
    return res


def check(by: dict, asof: dt.date) -> list[str]:
    """Arithmetic the sample was built to catch. Returns what failed."""
    bad = []

    def want(ok, msg):
        if not ok:
            bad.append(msg)

    a = by["AAPL"]["financials"]
    first, rev0, g, m, *_ = SHAPES["AAPL"]
    fy25 = next(y for y in a["years"] if y["fy"] == 2025)
    exp = sum(rev0 * 1e9 / 4 * (1 + g) ** (2025 - first + (q - 1) / 4) for q in (1, 2, 3, 4))
    want(abs(fy25["revenue"] / exp - 1) < 1e-9, "AAPL FY2025 revenue")
    want([y["fy"] for y in a["years"]][0] == 2011 and len(a["years"]) == 15, "AAPL has FY2011 to FY2025")
    want(len(a["quarters"]) == 8, f"AAPL 8 quarters, got {len(a['quarters'])}")
    q4 = next(q for q in a["quarters"] if q["end"] == "2025-12-31")
    exp_q4 = rev0 * 1e9 / 4 * (1 + g) ** (2025 - first + 0.75)
    want(abs(q4["revenue"] / exp_q4 - 1) < 1e-9, "AAPL Q4 2025 = year minus nine months")
    exp_fcf = exp_q4 * (m + 0.06) - exp_q4 * 0.04
    want(q4["fcf"] is not None and abs(q4["fcf"] / exp_fcf - 1) < 1e-9, "AAPL Q4 free cash flow from year to date")
    q2 = next(q for q in a["quarters"] if q["end"] == "2026-06-30")
    exp_q2 = rev0 * 1e9 / 4 * (1 + g) ** (2026 - first + 0.25)
    want(abs(q2["fcf"] / (exp_q2 * (m + 0.02)) - 1) < 1e-9, "AAPL Q2 2026 free cash flow = six months minus three")
    want(a["ttm"] and a["ttm"]["end"] == "2026-09-30", "AAPL 12-month figure ends with the latest quarter")
    want(abs(sum(q["revenue"] for q in a["quarters"][-4:]) - a["ttm"]["revenue"]) < 1, "AAPL 12 months = 4 quarters")
    for y in a["years"][-3:]:                           # quarters add up to the year within 1%
        qs = [q for q in a["quarters"] if q["end"][:4] == str(y["fy"])]
        if len(qs) == 4:
            want(abs(sum(q["revenue"] for q in qs) / y["revenue"] - 1) < 0.01, f"AAPL FY{y['fy']} quarters add up")
    want(a["net_cash"] and a["net_cash"][-1]["net_cash"] > 0, "AAPL holds net cash")
    want(by["WMT"]["financials"]["net_cash"][-1]["net_cash"] < 0, "WMT holds net debt")

    n = by["NVDA"]["financials"]["shares"]
    ratio = n[0]["shares"] / n[-1]["shares"]
    want(1.0 < ratio < 1.2, f"NVDA shares adjusted for the 10-for-1 split (first/last {ratio:.2f})")

    c = by["CRWV"]["financials"]
    want([y["fy"] for y in c["years"]] == [2023, 2024, 2025], "CRWV has FY2023 to FY2025 only")
    want(by["CRWV"]["outlook"]["momentum"] is not None, "CRWV has enough quarters for a momentum reading")

    want(not by["ALAB"].get("financials") and by["ALAB"]["errors"], "ALAB has no numbers and says why")

    seg = by["AAPL"]["segments"]
    names = [r["name"] for r in (seg.get("lines") or {}).get("rows", [])]
    want(names[:2] == ["iPhone", "Services"], f"AAPL lines named from labels, biggest first: {names}")
    want(abs(sum(r["share"] for r in seg["lines"]["rows"]) - 100) < 0.5, "AAPL lines add to 100")
    regions = [r["name"] for r in (seg.get("regions") or {}).get("rows", [])]
    want("United States" in regions and "China" in regions, f"AAPL regions named: {regions}")
    want("Products" not in names, "AAPL subtotal member Products dropped")
    want(not (by["CRM"]["segments"] or {}).get("lines"), "CRM lines that add to 85% are left out")
    wseg = by["WMT"]["segments"]
    want(wseg.get("regions") and not any(ss.GEO.search(r["name"]) for r in (wseg.get("lines") or {}).get("rows", [])),
         "WMT segments that are places count as regions, not lines")

    cb = by["CRM"]["outlook"]["booked"]
    want(cb and cb.get("review") and by["CRM"]["outlook"]["held"], "CRM booked jump over 30 points is held")
    want(by["MSFT"]["outlook"]["booked"] and not by["MSFT"]["outlook"]["booked"].get("review"),
         "MSFT booked sales count")
    want(by["AAPL"]["outlook"]["inventory"] is not None, "AAPL inventory read when no booked sales")

    st = by["AAPL"]["strategy"]
    tags = {x["name"]: x["tag"] for x in st["lines"]}
    want(tags.get("iPhone") == "New products", f"AAPL iPhone tagged New products: {tags}")
    want(tags.get("Services") == "New customers or markets", "AAPL Services tagged New customers or markets")
    want(tags.get("Mac") == "Same course", "AAPL Mac tagged Same course")
    want(st["company"] and st["company"]["quote"] == COMPANY_LINE, "AAPL company-wide quote from the 10-K")
    srv = next(x for x in st["lines"] if x["name"] == "Services")
    want(srv["change"] == "Shifted since last year" and srv["before"], "AAPL Services shifted since last year")
    iph = next(x for x in st["lines"] if x["name"] == "iPhone")
    want(iph["change"] == "Same direction as last year", "AAPL iPhone same direction as last year")
    for x in st["lines"]:
        want(not any(ch.isdigit() for ch in x["quote"].replace(x["name"], "")) and "$" not in x["quote"],
             f"AAPL {x['name']} quote has no numbers")
    want(st["push"] and st["push"]["tag"] != "Same course", "AAPL main push has a direction")
    for t, c in by.items():
        p = ((c.get("strategy") or {}).get("push") or {}).get("name")
        sh = next((x.get("share") or 0 for x in (c.get("strategy") or {}).get("lines", []) if x["name"] == p), None)
        want(p is None or sh >= 10, f"{t} main push is a line with at least 10% of sales")
    want(not any("recognized" in x["quote"] for x in st["lines"]), "AAPL accounting sentences aren't quoted")
    cw = by["CRWV"]["segments"]
    cl = {r["name"]: r for r in (cw.get("lines") or {}).get("rows", [])}
    want(set(cl) == {"Cloud Platform", "Managed Hosting"} and abs(cl["Cloud Platform"]["share"] - 70) < 0.5
         and abs(cl["Cloud Platform"]["margin"] - 18) < 0.5 and (cw.get("lines_split") or {}).get("rows"),
         f"CRWV: a Service / Product and other split gives way to the reporting segments, with margins: {list(cl)}")
    nm = {r["name"]: r.get("margin") for r in (by["NVDA"]["segments"].get("lines") or {}).get("rows", [])}
    want(nm.get("Data Center") is not None and abs(nm["Data Center"] - 62) < 0.5
         and nm.get("Automotive") is not None and nm["Automotive"] < 0,
         f"NVDA segment margins come from operating income by segment: {nm}")
    want(all(r.get("margin") is None for r in (by["AAPL"]["segments"].get("lines") or {}).get("rows", [])),
         "AAPL files no operating income by line, so no margins")
    nv = by["NVDA"]["segments"].get("lines") or {}
    want([r["name"] for r in nv.get("rows", [])][:1] == ["Data Center"],
         "NVDA segment lines read when tagged with the operating-segment axis too")
    wl = by["WMT"]["segments"].get("lines") or {}
    want([r["name"] for r in wl.get("rows", [])] == ["Grocery", "General Merchandise"],
         f"WMT lines from the company's own product axis: {wl.get('rows')}")
    for raw, nice in [("United States (2)", "United States"), ("Mission Critical Networks (MCN)",
                      "Mission Critical Networks"), ("Europe, the Middle East, and Africa (“EMEA”)",
                      "Europe, the Middle East, and Africa"), ("Microsoft Three Six Five Cloud", "Microsoft 365 Cloud"),
                      ("UNITED STATES", "United States"), ("KOREA, REPUBLIC OF", "South Korea"), ("XBOX", "XBOX"),
                      ("Non Us", "Outside the US")]:
        want(ss.clean_name(raw) == nice, f"name {raw!r} shown as {nice!r}, got {ss.clean_name(raw)!r}")
    # Three levels on one axis: the most detailed members that add up.
    v = {"a1": 10, "a2": 20, "A": 30, "a3": 30, "AA": 60, "b1": 15, "b2": 25, "B": 40}
    want(set(ss.adds_up(v, 100) or {}) == {"a1", "a2", "a3", "b1", "b2"}, "nested subtotals dropped")
    qs = [x["quote"] for x in st["lines"]]
    want(len(qs) == len(set(qs)), "AAPL no two lines share a quote")
    want(not any(q.startswith(("Today,", "The Company designs")) for q in qs),
         "AAPL list sentences and the business description aren't quoted for a line")
    want(not by["WMT"]["strategy"]["lines"], "WMT has no business lines, so no product cards")
    want(not any(q.startswith("•") or "hedged" in q or "commissions" in q or "reporting purposes" in q or "counted as" in q
                   or "Gemini" in q for q in qs),
         "AAPL list items, product definitions and hedging notes aren't quoted")
    mr = [r["name"] for r in (by["MSFT"]["segments"].get("regions") or {}).get("rows", [])]
    want("United States" in mr, f"MSFT regions read when filed under another revenue tag than the total: {mr}")
    am = ss.segment_tables(instance_xml("amat", 30e9, dt.date(2025, 1, 1), dt.date(2025, 12, 31)),
                           ss.member_labels(lab_xml("amat")))
    an = [r["name"] for r in (am.get("lines") or {}).get("rows", [])]
    want(an == ["Semiconductor Systems", "Applied Global Services", "Other"],
         f"Two segments covering 96% show with the rest as Other, and a member labeled Total is dropped: {an}")
    oth = next((r for r in am["lines"]["rows"] if r["name"] == "Other"), {}) if an else {}
    want(abs(oth.get("share", 0) - 4) < 0.5, f"Other is the remainder: {oth}")
    # Quote picking on real 10-K wording (Dec 30 review): never a cost or
    # definition sentence; a sentence saying what the line offers wins,
    # even with a list after it.
    # Item 1 often opens by pointing at Item 1A; the section runs to the
    # Risk Factors heading, not to that first mention.
    k = ("Item 1.\nBusiness\n3\nItem 1A.\nRisk Factors\n6\nItem 1.\nBusiness\nThis report has forward-looking "
         "statements. See Item 1A of Part I, Risk Factors.\nWe offer cloud services to businesses of every size.\n"
         "Item 1A.\nRisk Factors\nConsider these risks.")
    want("cloud services" in ss.section(k, ss.ITEM1_START, ss.ITEM1_END),
         "Item 1 runs past a mention of Item 1A to the Risk Factors heading")
    emp = "Our employees are critical to our mission of being the most customer focused company anywhere."
    aim = "We seek to be the most customer focused company in every market we serve."
    want(ss.company_line({"text": emp + "\n" + aim}) == aim, "the company's own line is never about its staff")
    both = ("Our Global Business Solutions and Consumer segments operate primarily in the United States "
            "and sell primarily to customers there.")
    mood = "These results were impacted by higher interest rates and a shift in consumer behavior."
    gbs, con = ss.name_patterns("Global Business Solutions"), ss.name_patterns("Consumer")
    want(ss.pick_quote({"text": both}, gbs, "Global Business Solutions", con[:1]) is None,
         "a sentence that names two lines is never one line's quote")
    want(ss.pick_quote({"text": mood}, con, "Consumer", gbs[:1]) is None,
         "a one-word line name counts only capitalised (Consumer, not consumer behavior)")
    for acct in ("Global Business Solutions segment revenue includes both Online Ecosystem and Desktop Ecosystem revenue.",
                 "Our Global Business Solutions segment also operates primarily in the United States and abroad today."):
        want(ss.pick_quote({"text": acct}, gbs, "Global Business Solutions", []) is None,
             f"what a segment's revenue includes or where it operates is never its quote: {acct[:40]}")
    pats = ss.name_patterns("AWS")
    others = [ss.name_patterns(n)[0] for n in ("Online stores", "Third-party seller services", "Advertising services")]
    cost = ("Sales and marketing costs include advertising and payroll and related expenses for personnel "
            "engaged in marketing and selling activities, including sales commissions related to AWS.")
    defn = "Customers are considered active on AWS when they have used the service in the last month."
    offer = ("We serve developers and enterprises of all sizes, including start-ups, government agencies, and "
             "academic institutions, through AWS, which offers a broad set of on-demand technology services, "
             "including compute, storage, database, analytics, artificial intelligence and machine learning, "
             "and other services.")   # Amazon's 10-K, 305 characters
    ads = ("We provide advertising services to sellers, vendors, publishers, authors, and others, "
           "through programs such as sponsored ads, display, and video advertising.")
    want(ss.pick_quote({"text": ads}, ss.name_patterns("Advertising services"), "Advertising services",
                       [ss.name_patterns("AWS")[0]]) == ads, "a sentence saying the company provides the line is picked")
    want(ss.pick_quote({"text": cost + " " + defn}, pats, "AWS", others) is None,
         "a cost sentence or a definition is never a line's quote")
    want(ss.pick_quote({"text": cost + " " + defn + " " + offer}, pats, "AWS", others) == offer,
         "the sentence saying what AWS offers is picked")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--asof", default="2026-11-28")
    a = ap.parse_args()
    asof = dt.date.fromisoformat(a.asof)
    by = {t: one(t, asof) for t in list(SHAPES) + sorted(NO_DATA)}
    texts = a.out / "text"
    texts.mkdir(parents=True, exist_ok=True)
    for r in by.values():
        for url, text in (r.get("strategy") or {}).pop("_texts", {}).items():
            (texts / (hashlib.sha1(url.encode()).hexdigest() + ".txt")).write_text(text, encoding="utf-8")
    path = a.out / f"sections_{asof.isoformat()}.json"
    path.write_text(json.dumps({"asof": asof.isoformat(), "companies": by}, indent=1, default=str),
                    encoding="utf-8")
    bad = check(by, asof)
    print(f"Wrote {path} ({len(by)} companies)")
    if bad:
        print("Sample arithmetic failed:\n  " + "\n  ".join(bad))
        return 1
    print("Sample arithmetic: all checks pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
