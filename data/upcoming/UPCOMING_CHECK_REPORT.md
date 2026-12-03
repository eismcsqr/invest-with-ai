# Upcoming dates check report

Run: 2026-12-03. Written by scripts/upcoming_dates.py in 1,678s (5,290 SEC requests).

## Checks

| Check | Result | Detail |
|---|---|---|
| Fed decision: at least one date ahead | pass | next 2026-12-09, 9 in the next 400 days |
| CPI release: at least one date ahead | pass | next 2026-12-10, 13 in the next 400 days |
| Jobs report: at least one date ahead | pass | next 2026-12-04, 13 in the next 400 days |
| CPI release: BLS and FRED agree | pass | 1 dates match; only BLS: none; only FRED: none |
| Jobs report: BLS and FRED agree | pass | 1 dates match; only BLS: none; only FRED: none |
| Most stocks matched to an SEC number | pass | 5,253 of 5,254 |
| Most stocks that file results with SEC get a date | pass | 3,616 of 4,308 with a date, plus 611 hidden as too rough; 945 more file no results with SEC |
| Estimates within a week for most past releases | pass | 12,780 of 16,456 releases in the past year |
| No results date before the run date | pass | 0 found |

## Stocks

- **Stocks:** 5,254 (scored stocks in company_scores_2026-12-03.csv, plus the six spot-check companies).
- **SEC numbers from:** SEC ticker list.
- **Results date basis:** same quarter last year 3,244, no results filings 945, same quarter last year, from 10-Q/10-K 372, usual gap (hidden: too rough) 338, usual gap, from 10-Q/10-K (hidden: too rough) 273, late (last year's date has passed) 65, no results filing in 200 days 10, late (last year's date has passed), from 10-Q/10-K 6, no SEC number 1.
- **Per-stock file:** raw/upcoming/ on the runner (the stock list comes from the licensed company data).

## Measured check of the results date estimate

Each 8-K item 2.02 filed in the past year, estimated 21 days before it from the filings before then. Negative errors mean the estimate was early.

| Basis | Releases | Exact | Within 1 day | Within 3 days | Within 7 days | Off by over 14 days | Median days off |
|---|---|---|---|---|---|---|---|
| all | 16456 | 36% | 51% | 59% | 78% | 16% | 1 |
| same quarter last year | 13061 | 43% | 58% | 66% | 86% | 9% | 1 |
| same quarter last year, from 10-Q/10-K | 1245 | 18% | 37% | 54% | 74% | 17% | 3 |
| usual gap | 1262 | 8% | 14% | 20% | 30% | 61% | 24 |
| usual gap, from 10-Q/10-K | 888 | 6% | 13% | 20% | 29% | 64% | 32 |

5,117 estimates were early and 5,374 late.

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
| 2026-12-04 | Jobs report | 8:30 AM ET | BLS release calendar |
| 2026-12-09 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |
| 2026-12-10 | CPI release | 8:30 AM ET | BLS release calendar |
| 2027-01-08 | Jobs report | 8:30 AM ET | BLS release calendar |
| 2027-01-13 | CPI release | 8:30 AM ET | BLS release calendar |
| 2027-01-27 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |
| 2027-02-05 | Jobs report | 8:30 AM ET | BLS release calendar |
| 2027-02-11 | CPI release | 8:30 AM ET | BLS release calendar |
| 2027-03-05 | Jobs report | 8:30 AM ET | BLS release calendar |
| 2027-03-10 | CPI release | 8:30 AM ET | BLS release calendar |
| 2027-03-17 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |
| 2027-04-28 | Fed decision | 2:00 PM ET | federalreserve.gov FOMC calendar |
