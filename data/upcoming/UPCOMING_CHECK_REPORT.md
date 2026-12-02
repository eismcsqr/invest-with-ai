# Upcoming dates check report

Run: 2026-12-02. Written by scripts/upcoming_dates.py in 742s (5,294 SEC requests).

## Checks

| Check | Result | Detail |
|---|---|---|
| Fed decision: at least one date ahead | pass | next 2026-12-09, 9 in the next 400 days |
| CPI release: at least one date ahead | pass | next 2026-12-10, 1 in the next 400 days |
| Jobs report: at least one date ahead | pass | next 2026-12-04, 1 in the next 400 days |
| Most stocks matched to an SEC number | pass | 5,257 of 5,257 |
| Most stocks that file results with SEC get a date | pass | 3,622 of 4,313 with a date, plus 615 hidden as too rough; 944 more file no results with SEC |
| Estimates within a week for most past releases | pass | 12,774 of 16,470 releases in the past year |
| No results date before the run date | pass | 0 found |

## Stocks

- **Stocks:** 5,257 (scored stocks in company_scores_2026-12-02.csv, plus the six spot-check companies).
- **SEC numbers from:** Sharadar tickers table.
- **Results date basis:** same quarter last year 3,249, no results filings 944, same quarter last year, from 10-Q/10-K 373, usual gap (hidden: too rough) 340, usual gap, from 10-Q/10-K (hidden: too rough) 275, late (last year's date has passed) 59, no results filing in 200 days 11, late (last year's date has passed), from 10-Q/10-K 6.
- **Per-stock file:** raw/upcoming/ on the runner (the stock list comes from the licensed company data).

## Measured check of the results date estimate

Each 8-K item 2.02 filed in the past year, estimated 21 days before it from the filings before then. Negative errors mean the estimate was early.

| Basis | Releases | Exact | Within 1 day | Within 3 days | Within 7 days | Off by over 14 days | Median days off |
|---|---|---|---|---|---|---|---|
| all | 16470 | 36% | 51% | 59% | 78% | 16% | 1 |
| same quarter last year | 13060 | 43% | 58% | 66% | 86% | 9% | 1 |
| same quarter last year, from 10-Q/10-K | 1253 | 18% | 37% | 54% | 74% | 17% | 3 |
| usual gap | 1264 | 8% | 14% | 20% | 30% | 61% | 25 |
| usual gap, from 10-Q/10-K | 893 | 6% | 13% | 20% | 29% | 63% | 32 |

5,121 estimates were early and 5,393 late.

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
