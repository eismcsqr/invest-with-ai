# Upcoming dates check report

Run: 2026-12-03. Written by scripts/upcoming_dates.py in 139s (1,038 SEC requests).

## Checks

| Check | Result | Detail |
|---|---|---|
| Fed decision: at least one date ahead | pass | next 2026-12-09, 9 in the next 400 days |
| CPI release: at least one date ahead | pass | next 2026-12-10, 13 in the next 400 days |
| Jobs report: at least one date ahead | pass | next 2026-12-04, 13 in the next 400 days |
| CPI release: BLS and FRED agree | pass | 1 dates match; only BLS: none; only FRED: none |
| Jobs report: BLS and FRED agree | pass | 1 dates match; only BLS: none; only FRED: none |
| Most stocks matched to an SEC number | pass | 1,000 of 1,000 |
| Most stocks that file results with SEC get a date | pass | 736 of 760 with a date, plus 15 hidden as too rough; 240 more file no results with SEC |
| Estimates within a week for most past releases | pass | 2,731 of 3,072 releases in the past year |
| No results date before the run date | pass | 0 found |

## Stocks

- **Stocks:** 1,000 (first 1,000 companies in SEC's ticker list, plus the six spot-check companies).
- **SEC numbers from:** SEC ticker list.
- **Results date basis:** same quarter last year 730, no results filings 240, usual gap (hidden: too rough) 15, late (last year's date has passed) 9, same quarter last year, from 10-Q/10-K 6.
- **Per-stock file:** raw/upcoming/ on the runner (the stock list comes from the licensed company data).

## Measured check of the results date estimate

Each 8-K item 2.02 filed in the past year, estimated 21 days before it from the filings before then. Negative errors mean the estimate was early.

| Basis | Releases | Exact | Within 1 day | Within 3 days | Within 7 days | Off by over 14 days | Median days off |
|---|---|---|---|---|---|---|---|
| all | 3072 | 51% | 65% | 71% | 89% | 7% | 0 |
| same quarter last year | 2960 | 53% | 66% | 73% | 90% | 6% | 0 |
| same quarter last year, from 10-Q/10-K | 14 | 29% | 29% | 64% | 86% | 0% | 3 |
| usual gap | 94 | 18% | 27% | 32% | 53% | 36% | 7 |
| usual gap, from 10-Q/10-K | 4 | 0% | 0% | 0% | 25% | 50% | 18 |

865 estimates were early and 626 late.

## Spot check

| Stock | Last results filing | Expected next | Basis | Same quarter last year |
|---|---|---|---|---|
| AAPL | 2026-11-02 | 2027-01-28 | same quarter last year | 2026-01-29 |
| WMT | 2026-11-19 | 2027-02-18 | same quarter last year | 2026-02-19 |
| JPM | 2026-10-13 | 2027-01-12 | same quarter last year | 2026-01-13 |
| XOM | 2026-10-30 |  | usual gap (hidden: too rough) |  |
| JNJ | 2026-10-13 | 2027-01-20 | same quarter last year | 2026-01-21 |
| HD | 2026-11-17 | 2027-02-23 | same quarter last year | 2026-02-24 |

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
