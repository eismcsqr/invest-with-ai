# Company data check report

Run: 2026-12-09. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 687,891 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,443 of 17,931 companies with fundamentals are delisted; 14,809 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.20% of quarters missing between each company's first and last quarter (7,563 of 629,173), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-08 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,931 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,091, fundamentals 17,931, holdings_investor 13,363, insiders 12,306, funds 10,168.
- **Fundamentals:** 17,117 companies with as-first-reported quarterly rows (687,891 rows). Rows by dimension: ARQ 687,891, ART 694,698, ARY 187,332, MRQ 725,543, MRT 745,167, MRY 204,196.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,744,051 rows, 21,091 tickers, 1997-12-31 to 2026-12-08. Rows by decade: 1990s 4,058,594, 2000s 16,399,564, 2010s 13,921,316, 2020s 11,364,577.
- **8-K events:** 2,555,419 rows, 1993-11-08 to 2026-12-08. Most common codes: 91 (1,114,704), 81 (837,473), 34 (541,104), 22 (380,798), 71 (294,786), 52 (238,016). Code meanings are on Sharadar's events page.
- **Corporate actions:** 726,265 rows, 1997-12-31 to 2026-12-10. By type: dividend 565,019, listed 22,867, delisted 18,512, split 13,307, tickerchangeto 13,300, tickerchangefrom 13,300, initiated 8,414, acquisitionof 8,155.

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
