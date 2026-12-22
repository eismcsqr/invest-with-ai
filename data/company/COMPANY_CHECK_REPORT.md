# Company data check report

Run: 2026-12-22. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 688,558 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,463 of 17,942 companies with fundamentals are delisted; 14,836 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.20% of quarters missing between each company's first and last quarter (7,570 of 629,756), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-21 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,942 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,104, fundamentals 17,942, holdings_investor 13,368, insiders 12,316, funds 10,242.
- **Fundamentals:** 17,127 companies with as-first-reported quarterly rows (688,558 rows). Rows by dimension: ARQ 688,558, ART 695,377, ARY 187,514, MRQ 726,222, MRT 745,916, MRY 204,386.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,813,532 rows, 21,104 tickers, 1997-12-31 to 2026-12-21. Rows by decade: 1990s 4,060,221, 2000s 16,407,567, 2010s 13,922,716, 2020s 11,423,028.
- **8-K events:** 2,558,860 rows, 1993-11-08 to 2026-12-21. Most common codes: 91 (1,116,149), 81 (839,154), 34 (541,295), 22 (380,949), 71 (295,310), 52 (238,456). Code meanings are on Sharadar's events page.
- **Corporate actions:** 734,694 rows, 1997-12-31 to 2026-12-23. By type: dividend 572,865, listed 22,944, delisted 18,591, split 13,488, tickerchangeto 13,343, tickerchangefrom 13,343, initiated 8,424, acquisitionof 8,161.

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
- holdings: downloaded as 'holdings' (whole table), 718 MB in 2s

## Not committed

- Raw tables stay on the runner and are not committed (size and licence).
