"""Company fundamentals from free SEC EDGAR data, shaped like Sharadar's rows.

Reads SEC's bulk XBRL file (companyfacts.zip: every company's reported
facts, one JSON per company) and builds, for each 10-K / 10-Q (and 20-F /
40-F filed in US GAAP and dollars), the fields scripts/company_measures.py
uses, as they were first reported and dated by the filing:

  * ART rows: trailing twelve months for flows (revenue, earnings, cash
    flow), period-end values for balances, keyed by calendar quarter.
  * ARQ rows: the quarter on its own (revenue and operating income), for the
    margin-swings measure.

How a trailing twelve months is built from a 10-Q: year to date this year,
plus last fiscal year, minus the same year-to-date stretch last year (all
three filed on or before the 10-Q). From a 10-K it is the year itself.
Without the year-to-date pieces, the four latest single quarters are added
up (a fourth quarter is the year minus the first nine months). The
year-to-date stretch is the longest one the 10-Q gives (3 to 9 months, or
12 to 40 weeks for 52-53 week years). When a company moves a line to a new
tag, last fiscal year can come from the old tag if both agree on last
year's year-to-date figure.

Each field takes the first US GAAP tag in its list that has a value for the
period (revenue takes the largest of its tags, since companies report total
revenue under different tags). TAGS below is the full map; docs/edgar-scores.md
explains it field by field.

Market value needs a share price, which EDGAR doesn't have: it is shares
outstanding from the filing's cover page times a price the caller supplies
(any source: Sharadar today, a free source later).

Standard library only. Point in time: every number used for a filing was
filed on or before that filing's date.
"""
from __future__ import annotations

import datetime as dt
import gzip
import io
import json
import threading
import os
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from pathlib import Path

FACTS_ZIP = "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip"
FACTS_API = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
TICKERS_JSON = "https://www.sec.gov/files/company_tickers.json"
USER_AGENT = "invest-with-ai-data-pull"

ANNUAL_FORMS = {"10-K", "10-K405", "10-KT", "10-KSB", "20-F", "40-F"}
QUARTER_FORMS = {"10-Q", "10-QT", "10-QSB"}
PERIODIC = ANNUAL_FORMS | QUARTER_FORMS
# Year-to-date stretches in a 10-Q: 3 to 9 months, including 12, 16, 24, 28,
# 36 and 40 week quarters (52-53 week years such as PepsiCo's and Kroger's).
YTD_DAYS = (80, 290)

# Field -> US GAAP tags, in order of preference. A list inside the list is
# added up (each part optional, at least one needed).
TAGS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax",
                "SalesRevenueNet", "SalesRevenueGoodsNet", "SalesRevenueServicesNet",
                "RegulatedAndUnregulatedOperatingRevenue", "RealEstateRevenueNet",
                "OperatingLeasesIncomeStatementLeaseRevenue", "OilAndGasRevenue",
                "HealthCareOrganizationRevenue", "FinancialServicesRevenue",
                "ElectricUtilityRevenue", "RevenueMineralSales"],
    # Banks: revenue net of interest expense.
    "bank_revenue": ["RevenuesNetOfInterestExpense",
                     ["InterestIncomeExpenseNet", "NoninterestIncome"]],
    "netinc": ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic",
               "ProfitLoss"],
    "equity": ["StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "assets": ["Assets"],
    "liabilities": ["Liabilities"],
    "goodwill": ["Goodwill"],
    "intang": ["IntangibleAssetsNetExcludingGoodwill",
               ["FiniteLivedIntangibleAssetsNet",
                "IndefiniteLivedIntangibleAssetsExcludingGoodwill"]],
    "intang_incl_gw": ["IntangibleAssetsNetIncludingGoodwill"],
    "debtc": ["DebtCurrent",
              ["LongTermDebtCurrent", "ShortTermBorrowings", "CommercialPaper"],
              ["LongTermDebtAndCapitalLeaseObligationsCurrent", "ShortTermBorrowings",
               "CommercialPaper"]],
    "debtnc": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations",
               "LongTermNotesPayable", "SeniorLongTermNotes"],
    # Current part of long-term debt alone, to split a reported total.
    "ltdebt_c": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"],
    # Banks' borrowings outside the usual debt lines.
    "bank_borrow": [["AdvancesFromFederalHomeLoanBanks", "OtherBorrowings"]],
    # Lease liabilities (on the balance sheet since 2019).
    "oplease_c": ["OperatingLeaseLiabilityCurrent"],
    "oplease_nc": ["OperatingLeaseLiabilityNoncurrent"],
    "oplease": ["OperatingLeaseLiability"],
    "finlease_c": ["FinanceLeaseLiabilityCurrent"],
    "finlease_nc": ["FinanceLeaseLiabilityNoncurrent"],
    "finlease": ["FinanceLeaseLiability"],
    "debt_total": ["LongTermDebt", "DebtAndCapitalLeaseObligations",
                   "DebtInstrumentCarryingAmount"],
    "cashneq": ["CashAndCashEquivalentsAtCarryingValue",
                "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
                "Cash", "CashAndDueFromBanks"],
    "pretax": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "intexp": ["InterestExpense", "InterestExpenseDebt", "InterestAndDebtExpense",
               "InterestExpenseNonoperating", "InterestExpenseBorrowings"],
    "opinc": ["OperatingIncomeLoss"],
    "gp": ["GrossProfit"],
    "cor": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold",
            "CostOfServices",
            "CostOfGoodsAndServicesSoldExcludingDepreciationDepletionAndAmortization",
            "CostOfGoodsSoldExcludingDepreciationDepletionAndAmortization"],
    "inventory": ["InventoryNet", "InventoryGross"],
    "ncfo": ["NetCashProvidedByUsedInOperatingActivities",
             "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex_paid": ["PaymentsToAcquirePropertyPlantAndEquipment",
                   "PaymentsToAcquireProductiveAssets",
                   "PaymentsToAcquireOilAndGasPropertyAndEquipment",
                   "PaymentsForCapitalImprovements"],
    "depamor": ["DepreciationDepletionAndAmortization",
                "DepreciationAmortizationAndAccretionNet", "DepreciationAndAmortization",
                ["Depreciation", "AmortizationOfIntangibleAssets"]],
    "div_paid": ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock",
                 "PaymentsOfOrdinaryDividends"],
    "issued": ["ProceedsFromIssuanceOfCommonStock", "ProceedsFromStockOptionsExercised"],
    "repurchased": ["PaymentsForRepurchaseOfCommonStock"],
    "sbcomp": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "rnd": ["ResearchAndDevelopmentExpense",
            "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"],
    "deferredrev": ["ContractWithCustomerLiability", "DeferredRevenue",
                    ["ContractWithCustomerLiabilityCurrent",
                     "ContractWithCustomerLiabilityNoncurrent"],
                    ["DeferredRevenueCurrent", "DeferredRevenueNoncurrent"]],
    "deposits": ["Deposits"],
    "opex": ["NoninterestExpense", "OperatingExpenses", "CostsAndExpenses"],
    "shares_bs": ["CommonStockSharesOutstanding"],
    "shares_wa": ["WeightedAverageNumberOfSharesOutstandingBasic"],
}
# Defaults; the comparison replaces them with the closest match to Sharadar.
DEBT_RULE = "debt:core"
EBIT_RULE = "ebit:pretax"
FLOWS = {"revenue", "bank_revenue", "netinc", "pretax", "tax", "intexp", "opinc",
         "gp", "cor", "ncfo", "capex_paid", "depamor", "div_paid", "issued",
         "repurchased", "sbcomp", "rnd", "opex", "shares_wa"}
SHARE_UNITS = {"shares_bs", "shares_wa"}
DEI_SHARES = "EntityCommonStockSharesOutstanding"
# Tags used to find a filing's own period end.
PERIOD_TAGS = ["Assets", "NetIncomeLoss", "ProfitLoss", "Revenues",
               "StockholdersEquity", "NetCashProvidedByUsedInOperatingActivities"]


def all_tags() -> set:
    out = set(PERIOD_TAGS)
    for opts in TAGS.values():
        for o in opts:
            out.update(o if isinstance(o, list) else [o])
    return out


NEEDED = all_tags()


# ----------------------------------------------------------------- download --

def download(url: str, dest: Path, ua: str | None = None) -> Path:
    ua = ua or os.environ.get("SEC_USER_AGENT", "").strip() or USER_AGENT
    dest.parent.mkdir(parents=True, exist_ok=True)
    last = ""
    for attempt in range(4):
        req = urllib.request.Request(url, headers={"User-Agent": ua,
                                                   "Accept-Encoding": "identity"})
        try:
            with urllib.request.urlopen(req, timeout=900) as resp, \
                    dest.open("wb") as out:
                while True:
                    b = resp.read(1 << 20)
                    if not b:
                        break
                    out.write(b)
            return dest
        except Exception as e:      # noqa: BLE001 - retried, then reported
            last = f"{type(e).__name__}: {e}"
            time.sleep(5 * 2 ** attempt)
    raise RuntimeError(f"SEC download failed for {url}: {last}")


# ------------------------------------------------------------------- dates --

def d(s: str) -> int:
    return dt.date.fromisoformat(s[:10]).toordinal()


def calendar_quarter(end: int) -> int:
    """The calendar quarter end nearest a fiscal period end."""
    e = dt.date.fromordinal(end)
    best = None
    for y in (e.year - 1, e.year, e.year + 1):
        for m in (3, 6, 9, 12):
            q = (dt.date(y, m + 1, 1) if m < 12 else dt.date(y + 1, 1, 1)) \
                - dt.timedelta(days=1)
            diff = abs(q.toordinal() - end)
            if best is None or diff < best[0]:
                best = (diff, q.toordinal())
    return best[1]


# ------------------------------------------------------------- one company --

class Facts:
    """One company's facts for the tags we use: tag -> end -> [(start, val,
    filed)], first-filed value per (start, end)."""

    def __init__(self, raw: dict):
        self.tags = {}
        self.non_usd = False
        self.ifrs = "ifrs-full" in raw and "us-gaap" not in raw
        gaap = raw.get("us-gaap", {})
        for tag in NEEDED:
            units = gaap.get(tag, {}).get("units", {})
            unit = "shares" if tag in ("CommonStockSharesOutstanding",
                                       "WeightedAverageNumberOfSharesOutstandingBasic") \
                else "USD"
            rows = units.get(unit)
            if not rows:
                if units and unit == "USD":
                    self.non_usd = True
                continue
            best = {}
            for f in rows:
                form = str(f.get("form", ""))
                if form.replace("/A", "") not in PERIODIC:
                    continue
                try:
                    end, filed, val = d(f["end"]), d(f["filed"]), float(f["val"])
                except (KeyError, ValueError, TypeError):
                    continue
                start = d(f["start"]) if f.get("start") else None
                k = (start, end)
                if k not in best or filed < best[k][2]:
                    best[k] = (start, val, filed)
            by_end = defaultdict(list)
            for (start, end), row in best.items():
                by_end[end].append(row)
            self.tags[tag] = (sorted(by_end), dict(by_end))
        # Shares outstanding from the cover page, per filing.
        self.cover = defaultdict(list)     # accn -> [(end, val)]
        dei = raw.get("dei", {}).get(DEI_SHARES, {}).get("units", {}).get("shares", [])
        for f in dei:
            try:
                self.cover[f["accn"]].append((d(f["end"]), float(f["val"]),
                                              d(f["filed"])))
            except (KeyError, ValueError, TypeError):
                continue
        # Filings: accession -> (form, filed, period end).
        filings = {}
        for tag in PERIOD_TAGS:
            for f in gaap.get(tag, {}).get("units", {}).get("USD", []):
                form = str(f.get("form", ""))
                if form.replace("/A", "") not in PERIODIC or not f.get("accn"):
                    continue
                try:
                    end, filed = d(f["end"]), d(f["filed"])
                except (KeyError, ValueError, TypeError):
                    continue
                if end > filed:
                    continue
                a = f["accn"]
                if a not in filings or end > filings[a][2]:
                    filings[a] = (form, filed, end)
        self.filings = filings

    # -- lookups, everything filed on or before `asof` --
    def _at(self, tag, end, asof, lo=None, hi=None, tol=3):
        got = self.tags.get(tag)
        if not got:
            return []
        ends, by_end = got
        out = []
        i = bisect_left(ends, end - tol)
        while i < len(ends) and ends[i] <= end + tol:
            e = ends[i]
            i += 1
            for start, val, filed in by_end[e]:
                if filed > asof:
                    continue
                dur = None if start is None else e - start
                if lo is None and dur is not None:
                    continue
                if lo is not None and (dur is None or not lo <= dur <= hi):
                    continue
                out.append((start, val, filed, e))
        return out

    def instant(self, tag, end, asof):
        rows = self._at(tag, end, asof)
        return min(rows, key=lambda r: (abs(r[3] - end), r[2]))[1] if rows else None

    def duration(self, tag, end, asof, lo, hi, start=None, tol=3):
        rows = self._at(tag, end, asof, lo, hi, tol)
        if start is not None:
            rows = [r for r in rows if abs(r[0] - start) <= 5]
        return min(rows, key=lambda r: (abs(r[3] - end), r[2])) if rows else None

    def quarter(self, tag, end, asof):
        """The quarter ending `end` on its own."""
        q = self.duration(tag, end, asof, 80, 100)
        if q:
            return q[1]
        for lo, hi in ((170, 190), (260, 285), (350, 380)):
            ytd = self.duration(tag, end, asof, lo, hi)
            if not ytd:
                continue
            # the year-to-date stretch one quarter shorter, same start
            short = self.duration(tag, end - 91, asof, lo - 100, hi - 85,
                                  start=ytd[0], tol=5)
            if short:
                return ytd[1] - short[1]
        return None

    def ytd(self, tag, end, asof):
        """The longest stretch from the fiscal year's start to `end`: 9, 6 or
        3 months, or 36, 24 or 12 weeks (or 40 and 28) for 52-53 week years."""
        rows = self._at(tag, end, asof, YTD_DAYS[0], YTD_DAYS[1])
        if not rows:
            return None
        return min(rows, key=lambda r: (abs(r[3] - end), -(r[3] - r[0]), r[2]))

    def ttm(self, tag, end, asof, annual, alts=()):
        """Trailing twelve months ending `end`, as known on `asof`.

        `alts` are other tags for the same field. When a company moves a line
        to a new tag (Alphabet's revenue in 2025), the new tag's year-to-date
        figures come restated a year back, but last year's full-year figure
        stays under the old tag until the next 10-K. The old tag's full year
        is used then, but only when both tags give the same figure (within
        0.5%) for last year's year-to-date stretch."""
        fy = self.duration(tag, end, asof, 330, 380)
        if fy:
            return fy[1]
        if annual:
            return None
        ytd = self.ytd(tag, end, asof)
        if ytd:
            start, val = ytd[0], ytd[1]
            dur = ytd[3] - start
            last_fy = self.duration(tag, start - 1, asof, 330, 380, tol=5)
            prior = self.duration(tag, end - 365, asof, dur - 12, dur + 12, tol=8)
            if prior and not last_fy:
                for alt in alts:
                    a_fy = self.duration(alt, start - 1, asof, 330, 380, tol=5)
                    a_prior = self.duration(alt, prior[3], asof, dur - 12, dur + 12,
                                            start=prior[0], tol=0)
                    if a_fy and a_prior and prior[1] and \
                            abs(a_prior[1] / prior[1] - 1) <= 0.005:
                        last_fy = a_fy
                        break
            if last_fy and prior:
                return val + last_fy[1] - prior[1]
        # Fallback: add up four single quarters.
        total, e = 0.0, end
        for _ in range(4):
            q = self.quarter(tag, e, asof)
            if q is None:
                return None
            total += q
            e -= 91
        return total


def pick(fx: Facts, field: str, end: int, asof: int, annual: bool, mode: str):
    """First available option for a field; revenue takes the largest."""
    vals = []
    for opt in TAGS[field]:
        parts = opt if isinstance(opt, list) else [opt]
        got = []
        for tag in parts:
            if mode == "flow":
                alts = [o for o in TAGS[field] if isinstance(o, str) and o != tag] \
                    if isinstance(opt, str) else []
                v = fx.ttm(tag, end, asof, annual, alts)
            elif mode == "quarter":
                v = fx.quarter(tag, end, asof)
            else:
                v = fx.instant(tag, end, asof)
            if v is not None:
                got.append(v)
        if got:
            v = sum(got)
            if field != "revenue":
                return v
            vals.append(v)
    return max(vals) if vals else None


def company_rows(raw: dict, price_fn=None):
    """ART and ARQ rows for one company: [(cal, filed, {field: value})] and
    [(cal, filed, quarter revenue, quarter operating income)], plus notes."""
    fx = Facts(raw)
    art, arq = {}, {}
    for accn, (form, filed, end) in sorted(fx.filings.items(), key=lambda x: x[1][1]):
        base = form.replace("/A", "")
        annual = base in ANNUAL_FORMS
        cal = calendar_quarter(end)
        if cal in art:
            continue          # first reported only (filings run oldest first)
        v = {}

        def flow(f):
            return pick(fx, f, end, filed, annual, "flow")

        def bal(f):
            return pick(fx, f, end, filed, annual, "instant")

        bank_rev = flow("bank_revenue")
        v["revenue"] = bank_rev if bank_rev is not None else flow("revenue")
        v["netinc"] = flow("netinc")
        v["equity"] = bal("equity")
        v["assets"] = bal("assets")
        v["liabilities"] = bal("liabilities")
        if v["liabilities"] is None and v["assets"] is not None and v["equity"] is not None:
            v["liabilities"] = v["assets"] - v["equity"]
        gw, it, both = bal("goodwill"), bal("intang"), bal("intang_incl_gw")
        v["intangibles"] = both if both is not None else (
            (gw or 0) + (it or 0) if gw is not None or it is not None else None)
        dc, dnc, dt_ = bal("debtc"), bal("debtnc"), bal("debt_total")
        if dnc is None and dt_ is not None and dc is not None:
            # A total of long-term debt with its current part shown apart.
            dnc = max(dt_ - (bal("ltdebt_c") or 0), 0.0)
        if dc is not None or dnc is not None:
            debt = (dc or 0) + (dnc or 0)
        elif dt_ is not None:
            debt = dt_
        elif v["assets"] is not None:
            debt = 0.0     # a balance sheet with no debt lines: no debt
        else:
            debt = None
        # Long-term debt reported with no current part: nothing due within a year.
        debtc = dc if dc is not None else (
            0.0 if debt == 0 or (debt is not None and dnc is not None) else None)
        # Which lines count as debt differs between data sets, so several
        # versions are kept; the comparison picks the one closest to Sharadar.
        v["variants"] = variants = {}
        variants["debt:core"] = (debt, debtc)
        bb = bal("bank_borrow")
        if bb and debt is not None:
            debt, debtc = debt + bb, debtc
        variants["debt:banks"] = (debt, debtc)

        def lease(kind):
            c, nc, tot = bal(kind + "_c"), bal(kind + "_nc"), bal(kind)
            if tot is None and (c is not None or nc is not None):
                tot = (c or 0) + (nc or 0)
            if c is None and tot is not None and nc is not None:
                c = max(tot - nc, 0.0)
            return tot or 0.0, c or 0.0
        ft, fc = lease("finlease")
        ot, oc = lease("oplease")
        add = (lambda d, x: None if d is None else d + x)
        variants["debt:finance leases"] = (add(debt, ft), add(debtc, fc))
        variants["debt:all leases"] = (add(debt, ft + ot), add(debtc, fc + oc))
        v["debt"], v["debtc"] = variants[DEBT_RULE]
        v["cashneq"] = bal("cashneq")
        pretax, tax, ie = flow("pretax"), flow("tax"), flow("intexp")
        v["intexp"] = ie
        e_pre = None if pretax is None else pretax + (ie or 0)
        e_ni = None if v["netinc"] is None else v["netinc"] + (tax or 0) + (ie or 0)
        variants["ebit:pretax"] = e_pre if e_pre is not None else e_ni
        variants["ebit:net income"] = e_ni if e_ni is not None else e_pre
        v["ebit"] = variants[EBIT_RULE]
        v["depamor"] = flow("depamor")
        v["ebitda"] = None if v["ebit"] is None else v["ebit"] + (v["depamor"] or 0)
        v["opinc"] = flow("opinc")
        v["cor"] = flow("cor")
        gp = flow("gp")
        if gp is None and v["revenue"] is not None and v["cor"] is not None:
            gp = v["revenue"] - v["cor"]
        v["gp"] = gp
        v["inventory"] = bal("inventory")
        v["invcap"] = (None if v["equity"] is None or v["debt"] is None
                       else v["debt"] + v["equity"])
        v["ncfo"] = flow("ncfo")
        cp = flow("capex_paid")
        v["capex"] = None if cp is None else -abs(cp)
        v["fcf"] = None if v["ncfo"] is None else v["ncfo"] + (v["capex"] or 0)
        has_cf = v["ncfo"] is not None
        dv = flow("div_paid")
        v["ncfdiv"] = -abs(dv) if dv is not None else (0.0 if has_cf else None)
        iss, rep = flow("issued"), flow("repurchased")
        v["ncfcommon"] = ((iss or 0) - abs(rep or 0)) if (iss is not None or rep is not None) \
            else (0.0 if has_cf else None)
        v["sbcomp"] = flow("sbcomp")
        v["rnd"] = flow("rnd")
        v["deferredrev"] = bal("deferredrev")
        v["deposits"] = bal("deposits")
        v["opex"] = flow("opex")
        # Shares: the cover page of this filing, all classes added up.
        cover = fx.cover.get(accn, [])
        shares = None
        if cover:
            last = max(e for e, _, _ in cover)
            shares = sum(val for e, val, _ in cover if e == last) or None
        if shares is None:
            shares = fx.instant("CommonStockSharesOutstanding", end, filed)
        if shares is None:
            q = fx.duration("WeightedAverageNumberOfSharesOutstandingBasic", end,
                            filed, 80, 380)
            shares = q[1] if q else None
        v["sharesbas"] = shares
        v["marketcap"] = None
        if shares and price_fn:
            p = price_fn(filed)
            if p:
                v["marketcap"] = shares * p
        v["payoutratio"] = None
        art[cal] = (cal, filed, v)
        arq[cal] = (cal, filed, pick(fx, "revenue", end, filed, annual, "quarter"),
                    pick(fx, "opinc", end, filed, annual, "quarter"))
    notes = {"ifrs_only": fx.ifrs, "non_usd": fx.non_usd and not art,
             "filings": len(fx.filings)}
    return (sorted(art.values(), key=lambda r: r[0]),
            sorted(arq.values(), key=lambda r: r[0]), notes)


def fetch_each(ciks: list, folder: Path, ua: str | None = None,
               per_second: float = 8.0, workers: int = 6) -> dict:
    """Each company's facts from SEC's API (data.sec.gov), saved gzipped to
    `folder`, at most `per_second` requests a second (SEC allows 10).
    Used when the bulk zip is refused. Returns counts by outcome."""
    ua = ua or os.environ.get("SEC_USER_AGENT", "").strip() or USER_AGENT
    folder.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    nxt = [time.time()]
    out = Counter()

    def one(cik):
        dest = folder / f"CIK{cik}.json.gz"
        if dest.exists():
            return "cached"
        for attempt in range(4):
            with lock:
                wait = nxt[0] - time.time()
                nxt[0] = max(nxt[0], time.time()) + 1 / per_second
            if wait > 0:
                time.sleep(wait)
            req = urllib.request.Request(FACTS_API.format(cik=cik),
                                         headers={"User-Agent": ua,
                                                  "Accept-Encoding": "gzip"})
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    body = resp.read()
                    if resp.headers.get("Content-Encoding") != "gzip":
                        body = gzip.compress(body)
                dest.write_bytes(body)
                return "ok"
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return "no facts"
                if e.code not in (429, 500, 502, 503, 504):
                    return f"HTTP {e.code}"
            except Exception:       # noqa: BLE001 - retried
                pass
            time.sleep(2 ** attempt)
        return "failed"

    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        for i, r in enumerate(ex.map(one, ciks), 1):
            out[r] += 1
            if i % 1000 == 0:
                print(f"  {i:,} of {len(ciks):,} fetched in {time.time() - t0:,.0f}s "
                      f"({dict(out)})", flush=True)
    return dict(out)


def iter_companies(zip_path: Path, ciks: set | None = None):
    """(cik, raw facts) for each company in companyfacts.zip, or in a folder
    of CIK*.json.gz files, optionally only the CIKs given (10-digit strings)."""
    if zip_path.is_dir():
        for p in sorted(zip_path.glob("CIK*.json.gz")):
            cik = p.name[3:13]
            if ciks is not None and cik not in ciks:
                continue
            try:
                raw = json.loads(gzip.decompress(p.read_bytes()))
            except (ValueError, OSError, UnicodeDecodeError):
                continue
            yield cik, raw.get("facts", {})
        return
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = info.filename
            if not name.startswith("CIK") or not name.endswith(".json"):
                continue
            cik = name[3:13]
            if ciks is not None and cik not in ciks:
                continue
            try:
                with zf.open(info) as f:
                    raw = json.load(io.TextIOWrapper(f, encoding="utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            yield cik, raw.get("facts", {})


def price_lookup(dates, closes):
    """A function giving the last close on or before a date ordinal."""
    def fn(day):
        i = bisect_right(dates, day) - 1
        if i < 0 or day - dates[i] > 7:
            return None
        return closes[i]
    return fn


def tag_usage(zip_path: Path, ciks: set) -> Counter:
    """How many companies report each tag (for the mapping write-up)."""
    c = Counter()
    for _, facts in iter_companies(zip_path, ciks):
        for tag in facts.get("us-gaap", {}):
            if tag in NEEDED:
                c[tag] += 1
    return c
