# Company data check report

Run: 2026-12-16. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 688,282 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,449 of 17,935 companies with fundamentals are delisted; 14,817 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.20% of quarters missing between each company's first and last quarter (7,567 of 629,521), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-15 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,935 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,097, fundamentals 17,935, holdings_investor 13,364, insiders 12,310, funds 10,203.
- **Fundamentals:** 17,120 companies with as-first-reported quarterly rows (688,282 rows). Rows by dimension: ARQ 688,282, ART 695,099, ARY 187,431, MRQ 725,942, MRT 745,617, MRY 204,302.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,782,881 rows, 21,097 tickers, 1997-12-31 to 2026-12-15. Rows by decade: 1990s 4,059,211, 2000s 16,403,284, 2010s 13,922,716, 2020s 11,397,670.
- **8-K events:** 2,557,373 rows, 1993-11-08 to 2026-12-15. Most common codes: 91 (1,115,498), 81 (838,490), 34 (541,207), 22 (380,884), 71 (295,085), 52 (238,246). Code meanings are on Sharadar's events page.
- **Corporate actions:** 733,018 rows, 1997-12-31 to 2026-12-17. By type: dividend 571,397, listed 22,900, delisted 18,536, split 13,457, tickerchangefrom 13,324, tickerchangeto 13,324, initiated 8,422, acquisitionby 8,156.

## Fields named in the company factors doc

39 of 39 present in fundamentals. Full list in field_check.csv; every column of every table in fields.csv.

## Largest gaps in quarterly data

- CYRNQ: 57 quarters missing
- APLD: 49 quarters missing
- TEVA: 45 quarters missing
- BHC: 42 quarters missing
- AVDL: 39 quarters missing

## Owner-signal tables (optional)

- insiders: downloaded as 'insiders' (whole table), 249 MB in 1s
- holdings: downloaded as 'holdings' (whole table), 717 MB in 4s

## Not committed

- Raw tables stay on the runner and are not committed (size and licence).
