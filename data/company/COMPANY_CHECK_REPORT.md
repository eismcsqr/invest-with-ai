# Company data check report

Run: 2026-12-17. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 688,315 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,449 of 17,935 companies with fundamentals are delisted; 14,817 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.20% of quarters missing between each company's first and last quarter (7,567 of 629,545), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-16 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,935 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,097, fundamentals 17,935, holdings_investor 13,364, insiders 12,303, funds 10,217.
- **Fundamentals:** 17,120 companies with as-first-reported quarterly rows (688,315 rows). Rows by dimension: ARQ 688,315, ART 695,132, ARY 187,442, MRQ 725,974, MRT 745,652, MRY 204,311.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,789,087 rows, 21,097 tickers, 1997-12-31 to 2026-12-16. Rows by decade: 1990s 4,059,211, 2000s 16,403,285, 2010s 13,922,716, 2020s 11,403,875.
- **8-K events:** 2,557,528 rows, 1993-11-08 to 2026-12-16. Most common codes: 91 (1,115,556), 81 (838,588), 34 (541,210), 22 (380,887), 71 (295,116), 52 (238,257). Code meanings are on Sharadar's events page.
- **Corporate actions:** 733,193 rows, 1997-12-31 to 2026-12-18. By type: dividend 571,525, listed 22,914, delisted 18,537, split 13,466, tickerchangeto 13,335, tickerchangefrom 13,335, initiated 8,422, acquisitionby 8,156.

## Fields named in the company factors doc

39 of 39 present in fundamentals. Full list in field_check.csv; every column of every table in fields.csv.

## Largest gaps in quarterly data

- CYRNQ: 57 quarters missing
- APLD: 49 quarters missing
- TEVA: 45 quarters missing
- BHC: 42 quarters missing
- AVDL: 39 quarters missing

## Owner-signal tables (optional)

- insiders: downloaded as 'insiders' (whole table), 249 MB in 2s
- holdings: downloaded as 'holdings' (whole table), 717 MB in 4s

## Not committed

- Raw tables stay on the runner and are not committed (size and licence).
