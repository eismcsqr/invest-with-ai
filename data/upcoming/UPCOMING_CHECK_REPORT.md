# Upcoming dates check report

Run: 2026-12-02. Written by scripts/upcoming_dates.py in 1s (1 SEC requests).

## Checks

| Check | Result | Detail |
|---|---|---|
| Fed decision: at least one date ahead | pass | next 2026-12-09, 9 in the next 400 days |
| CPI release: at least one date ahead | pass | next 2026-12-10, 1 in the next 400 days |
| Jobs report: at least one date ahead | pass | next 2026-12-04, 1 in the next 400 days |
| Most stocks matched to an SEC number | FAIL | 0 of 6 |
| Most matched stocks get a results date | FAIL | 0 of 0 |
| Estimates within a week for most past releases | FAIL | 0 of 0 releases in the past year |
| No results date before the run date | pass | 0 found |

## Stocks

- **Stocks:** 6 (first 0 companies in SEC's ticker list, plus the six spot-check companies).
- **SEC numbers from:** nowhere (see notes).
- **Results date basis:** no SEC number 6.
- **Per-stock file:** raw/upcoming/ on the runner (the stock list comes from the licensed company data).

## Measured check of the results date estimate

Each 8-K item 2.02 filed in the past year, estimated 21 days before it from the filings before then. Negative errors mean the estimate was early.

| Basis | Releases | Exact | Within 1 day | Within 3 days | Within 7 days | Off by over 14 days | Median days off |
|---|---|---|---|---|---|---|---|
| all | 0 |  |  |  |  |  |  |
| same quarter last year | 0 |  |  |  |  |  |  |
| usual gap | 0 |  |  |  |  |  |  |

## Spot check

| Stock | Last results filing | Expected next | Basis | Same quarter last year |
|---|---|---|---|---|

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
