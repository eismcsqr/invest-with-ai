# Upcoming dates check report

Run: 2026-12-02. Written by scripts/upcoming_dates.py in 1,089s (5,535 SEC requests).

## Checks

| Check | Result | Detail |
|---|---|---|
| Fed decision: at least one date ahead | pass | next 2026-12-09, 9 in the next 400 days |
| CPI release: at least one date ahead | pass | next 2026-12-10, 1 in the next 400 days |
| Jobs report: at least one date ahead | pass | next 2026-12-04, 1 in the next 400 days |
| Most stocks matched to an SEC number | pass | 5,497 of 5,499 |
| Most matched stocks get a results date | FAIL | 3,619 of 5,497 |
| Estimates within a week for most past releases | pass | 12,776 of 16,488 releases in the past year |
| No results date before the run date | pass | 0 found |

## Stocks

- **Stocks:** 5,499 (scored stocks in company_scores_2026-12-02.csv, plus the six spot-check companies).
- **SEC numbers from:** Sharadar tickers table.
- **Results date basis:** same quarter last year 3,245, no results filings 1,131, same quarter last year, from 10-Q/10-K 374, usual gap (hidden: too rough) 364, usual gap, from 10-Q/10-K (hidden: too rough) 295, late (last year's date has passed) 63, no results filing in 200 days 19, late (last year's date has passed), from 10-Q/10-K 6, no SEC number 2.
- **Per-stock file:** raw/upcoming/ on the runner (the stock list comes from the licensed company data).

## Measured check of the results date estimate

Each 8-K item 2.02 filed in the past year, estimated 21 days before it from the filings before then. Negative errors mean the estimate was early.

| Basis | Releases | Exact | Within 1 day | Within 3 days | Within 7 days | Off by over 14 days | Median days off |
|---|---|---|---|---|---|---|---|
| all | 16488 | 36% | 51% | 59% | 77% | 16% | 1 |
| same quarter last year | 13061 | 43% | 58% | 66% | 86% | 9% | 1 |
| same quarter last year, from 10-Q/10-K | 1253 | 18% | 37% | 54% | 74% | 17% | 3 |
| usual gap | 1271 | 8% | 14% | 20% | 30% | 61% | 25 |
| usual gap, from 10-Q/10-K | 903 | 6% | 13% | 20% | 29% | 64% | 32 |

5,124 estimates were early and 5,407 late.

## Spot check

| Stock | Last results filing | Expected next | Basis | Same quarter last year |
|---|---|---|---|---|
| AAPL | 2026-11-02 | 2027-01-28 | same quarter last year | 2026-01-29 |
| HD | 2026-11-17 | 2027-02-23 | same quarter last year | 2026-02-24 |
| JNJ | 2026-10-13 | 2027-01-20 | same quarter last year | 2026-01-21 |
| JPM | 2026-10-13 | 2027-01-12 | same quarter last year | 2026-01-13 |
| WMT | 2026-11-19 | 2027-02-18 | same quarter last year | 2026-02-19 |
| XOM | 2026-10-30 |  | usual gap (hidden: too rough) |  |

## Next market dates

| Date | Event | Time | Source |
|---|---|---|---|
| 2026-12-04 | Jobs report | 8:30 AM ET | FRED release calendar (BLS dates) |
| 2026-12-09 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |
| 2026-12-10 | CPI release | 8:30 AM ET | FRED release calendar (BLS dates) |
| 2027-01-27 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |
| 2027-03-17 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |
| 2027-04-28 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |

## Notes

- BLS calendar: BLS release calendar: HTTP 403.
- SEC ticker list: SEC ticker list: HTTP 403. Set the SEC_USER_AGENT secret (a name and contact) if SEC refuses the generic one.
