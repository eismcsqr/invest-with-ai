# Company data check report

Run: 2026-12-26. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 688,598 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,466 of 17,942 companies with fundamentals are delisted; 14,840 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.20% of quarters missing between each company's first and last quarter (7,572 of 629,782), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-23 (3 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,942 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,107, fundamentals 17,942, holdings_investor 13,369, insiders 12,317, funds 10,251.
- **Fundamentals:** 17,127 companies with as-first-reported quarterly rows (688,598 rows). Rows by dimension: ARQ 688,598, ART 695,417, ARY 187,526, MRQ 726,258, MRT 745,958, MRY 204,396.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,832,360 rows, 21,107 tickers, 1997-12-31 to 2026-12-24. Rows by decade: 1990s 4,060,221, 2000s 16,407,567, 2010s 13,922,679, 2020s 11,441,893.
- **8-K events:** 2,559,431 rows, 1993-11-08 to 2026-12-23. Most common codes: 91 (1,116,382), 81 (839,416), 34 (541,328), 22 (380,957), 71 (295,404), 52 (238,542). Code meanings are on Sharadar's events page.
- **Corporate actions:** 736,040 rows, 1997-12-31 to 2026-12-29. By type: dividend 574,103, listed 22,957, delisted 18,606, split 13,520, tickerchangeto 13,352, tickerchangefrom 13,352, initiated 8,424, acquisitionof 8,161.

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
- holdings: downloaded as 'holdings' (whole table), 718 MB in 5s

## Not committed

- Raw tables stay on the runner and are not committed (size and licence).
