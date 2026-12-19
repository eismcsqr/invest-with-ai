# Company data check report

Run: 2026-12-19. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 688,371 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,457 of 17,936 companies with fundamentals are delisted; 14,828 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.20% of quarters missing between each company's first and last quarter (7,568 of 629,584), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-18 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,936 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,098, fundamentals 17,936, holdings_investor 13,368, insiders 12,311, funds 10,235.
- **Fundamentals:** 17,121 companies with as-first-reported quarterly rows (688,371 rows). Rows by dimension: ARQ 688,371, ART 695,189, ARY 187,468, MRQ 726,032, MRT 745,717, MRY 204,335.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,801,878 rows, 21,098 tickers, 1997-12-31 to 2026-12-18. Rows by decade: 1990s 4,059,211, 2000s 16,403,285, 2010s 13,922,716, 2020s 11,416,666.
- **8-K events:** 2,558,333 rows, 1993-11-08 to 2026-12-18. Most common codes: 91 (1,115,919), 81 (838,949), 34 (541,244), 22 (380,915), 71 (295,235), 52 (238,408). Code meanings are on Sharadar's events page.
- **Corporate actions:** 734,050 rows, 1997-12-31 to 2026-12-22. By type: dividend 572,269, listed 22,933, delisted 18,582, split 13,483, tickerchangeto 13,340, tickerchangefrom 13,340, initiated 8,422, acquisitionof 8,159.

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
- holdings: downloaded as 'holdings' (whole table), 718 MB in 4s

## Not committed

- Raw tables stay on the runner and are not committed (size and licence).
