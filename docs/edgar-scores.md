# Company scores on EDGAR alone

Can the company pillar run on free SEC data (EDGAR) instead of Sharadar? This
note maps every input to an EDGAR source, says how much of today's list EDGAR
covers, compares the measured check on both, and ends with a plan.

Numbers: `data/company/edgar/EDGAR_REPORT.md` (rebuilt on every run of
`.github/workflows/edgar-compare.yml`). Code: `scripts/edgar_fundamentals.py`
builds Sharadar-shaped rows from EDGAR; `scripts/edgar_compare.py` swaps them
in and reruns today's scores and the measured check on both sources. Only
totals are committed; per-company results stay on the runner.

## Short answer

EDGAR alone is good enough for Basic, for US filers.

- **Coverage:** EDGAR scores 4,122 of the 5,074 companies Sharadar scores on fundamentals today (81%), and 4,889 of 5,501 on the full company score. Almost everything missing is an ADR or a Canadian listing.
- **Measured check:** the company score still picks winners on EDGAR: top fifth beats bottom fifth by +1.24% a quarter since 2011 (range +0.03 to +2.41), against +1.65% on Sharadar. Balance sheet is the one factor that doesn't hold up.
- **What it costs:** about 1,000 foreign filers, history before 2011, and a
  few definition gaps in debt. Prices still come from somewhere else.
- **What it gains:** free, and public domain, so scores and figures can be
  shown and even committed to the public repo. Values are as first reported,
  dated by filing, so the check can't peek ahead.

## Where each input comes from

| Input | Used for | EDGAR source | Status |
|---|---|---|---|
| Revenue, net income, operating income, gross profit, cost of revenue | growth, margins, returns | companyfacts (us-gaap tags, several per field, first one found) | built; within 1% of Sharadar on 72–95% of filings |
| Equity, assets, liabilities, cash | returns, balance sheet | companyfacts | built; 95–99% within 1% |
| Debt and the part due within a year | net debt ÷ EBITDA, interest cover, debt due soon, ROIC | companyfacts: debt lines, banks' borrowings, lease liabilities; several definitions tried, closest to Sharadar used | built; see "Debt" below |
| EBIT, EBITDA, interest expense, D&A | ROIC, interest cover, EBITDA margin | companyfacts | built; EBIT is the weakest income line |
| Cash from operations, capex, dividends, buybacks, share issues | FCF yield, payout yield | companyfacts | built; buybacks net of issues match Sharadar on fewer filings |
| Share-based pay, R&D, deferred revenue, deposits, inventory, intangibles | sector measures | companyfacts | built |
| Shares outstanding | per-share figures, market value | cover page of each filing (dei), else balance sheet | built |
| Market value | earnings change ÷ market value, payout yield, FCF yield, share count change, size floor for peers | shares × **price on the filing day** | needs a price source |
| Two-day move on results day | earnings surprise | results days: 8-K item 2.02 in the submissions API; **move needs prices** | days not built yet; prices needed |
| Next-quarter return | measured check only | **prices** | needs a price source |
| Industry group | peers | SIC code in the submissions API, mapped to the 48 groups | not built yet |
| Company list and ticker | which stocks exist | SEC's ticker list (current only); exchange from submissions | not built yet; history of tickers needs the price source |
| Insider buying, institutional change | owner signals | Form 4 and 13F data sets | not needed for Basic (owner signals are out of the Basic score) |

Everything in bold needs prices. The price source is open and handled
separately; any daily close that isn't split-adjusted works for market value,
and the results-day move and the check need split-adjusted closes.

## Coverage today

| | Sharadar | EDGAR |
|---|---|---|
| Listed common stocks | 5,501 | 5,501 |
| Filed in the last 200 days | 5,340 | 4,418 |
| Score from the four fundamentals factors | 5,074 | 4,122 |
| Company score (all six factors) | 5,501 | 4,889 |
| Peer-set companies (above the size floor) | 4,197 | 3,248 |
| Confidence High / Medium / Low | 711 / 3,062 / 1,728 | 601 / 1,994 / 2,294 |

Where both score a company, the readings mostly agree:

| | Correlation | Same band |
|---|---|---|
| Growth | 0.90 | 80% |
| Profitability | 0.94 | 79% |
| Balance sheet | 0.81 | 70% |
| Capital use | 0.91 | 72% |
| Fundamentals score | 0.87 (same sign 89%, top fifth overlap 76%) | |
| Company score | 0.77 (same sign 86%, top fifth overlap 67%) | |

Why EDGAR misses a company Sharadar scores: 433 last filed more than 200 days
ago (mostly foreign filers on 20-F or 40-F), 307 file in IFRS, 123 have facts
but no 10-K or 10-Q period could be read, 41 report in another currency, 16
have no XBRL. By type that is almost all ADRs (708) and Canadian listings
(157); only about 57 are domestic.

Over history EDGAR has a fresh filing for 80–86% of listed companies each
year, against Sharadar's 90–99%. Companies that later left the market are
covered at the same rate (81–89%), so EDGAR doesn't add a survivor bias. It
starts in 2011, not 2001.

## Measured check on both

Top fifth minus bottom fifth of each industry group, next-quarter return
relative to the group, average per quarter, with the 90% range.
Same quarters, same prices; only the fundamentals differ.

| Item | Sharadar | EDGAR |
|---|---|---|
| Company score (six factors) | +1.65 (+0.46 to +2.76) | +1.24 (+0.03 to +2.41) |
| Fundamentals score | +1.76 (+0.34 to +3.08) | +1.34 (−0.10 to +2.71) |
| Capital use | +1.67 | +1.60 |
| Profitability | +1.42 | +1.19 |
| Growth | +0.45 | +0.28 |
| Balance sheet | +1.20 (+0.08 to +2.27) | +0.32 (−0.77 to +1.38) |
| Earnings surprise | +0.72 | +0.68 |
| Owner signals | −0.58 | −0.98 |

With debt counted without leases (the first run) the company score was +1.37
and balance sheet +0.17; leases help today's match but not the history,
because lease lines only exist from 2019.

The two quarterly series for the company score move together (correlation
0.96), so EDGAR changes which companies are ranked, not what the score
picks up.

## Debt

Debt is the one field that doesn't line up. Sharadar's total debt includes
lease liabilities; counting them lifts the share of filings within 1% of
Sharadar from 32% to 51% (61% for the part due within a year), and EBIT
built from net income + tax + interest matches 65% against 55% from pretax
income. Both are now the defaults.

That fixed today's balance sheet readings (correlation 0.61 to 0.81) but not
the history. On EDGAR, share of debt due within a year (+0.88 on Sharadar,
−0.03 on EDGAR), interest cover (+1.07 vs +0.29) and net debt ÷ EBITDA
(+1.03 vs +0.42) all lose most of their edge. The likely cause is how
Sharadar splits current and long-term debt for companies that tag only a
total; finding it needs a hand check of a sample of filings, about 1–2 days.

## What's lost

- **Foreign filers.** ADRs and Canadian listings drop out unless IFRS and
  non-dollar filings are read too.
- **History before 2011.** XBRL starts then. The check gets 59 quarters
  instead of about 100; enough for its ranges, but the 2008 crash is gone.
- **Sharadar's cleanup.** Sharadar fixes odd tags and restates; EDGAR here is
  as first filed. That's better for point in time and worse for a few oddly
  tagged companies.
- **Delisted tickers.** EDGAR keeps every filer by CIK, but links to a ticker
  only for today's listings. Old tickers come with the price source.

## Plan

| Step | Effort | Notes |
|---|---|---|
| Fundamentals from EDGAR | done in this branch; about 1 day to harden | tests on a few hand-checked companies, debt definitions |
| Named SEC contact | minutes | a repo secret `SEC_USER_AGENT` with a name and email; SEC asks for one, and without it the bulk file is refused, so each company is fetched one by one (about 25 minutes) |
| Industry groups from SIC | about half a day | submissions API, same 48-group map |
| Results days from 8-K item 2.02 | about half a day | submissions API |
| Company list and tickers | about half a day | SEC ticker list plus exchange; history from the price source |
| Daily refresh | about half a day | fetch only companies with a new filing (SEC's daily index) |
| Prices | open | separate decision |
| IFRS and non-dollar filers | about 2 days | future release; Basic stays US filers |
| Owner signals from Form 4 and 13F | about 2–3 days | future release, only if they come back into the score |

About 3 days of work for Basic once a price source is chosen.

## Recommendation

Go with EDGAR for Basic's fundamentals, US filers only.

- Score the four fundamentals factors and earnings surprise from EDGAR, with
  prices from whichever source wins.
- Until the debt split is fixed, leave balance sheet out of the Basic score
  (still shown as a reading) or accept a weaker factor; on EDGAR it adds
  little to the score.
- Add the `SEC_USER_AGENT` secret, then build industry groups, results days,
  the company list and the daily refresh (about 3 days).
- Foreign filers and owner signals go to a future release.
