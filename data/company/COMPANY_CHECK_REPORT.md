# Company data check report

Run: 2026-11-28. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 687,011 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,394 of 17,894 companies with fundamentals are delisted; 14,749 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.21% of quarters missing between each company's first and last quarter (7,576 of 628,430), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-11-27 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,894 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,052, fundamentals 17,894, holdings_investor 13,357, insiders 12,287, funds 10,132.
- **Fundamentals:** 17,090 companies with as-first-reported quarterly rows (687,011 rows). Rows by dimension: ARQ 687,011, ART 693,757, ARY 187,060, MRQ 724,616, MRT 744,118, MRY 203,880.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,635,326 rows, 21,052 tickers, 1997-12-31 to 2026-11-27. Rows by decade: 1990s 4,048,246, 2000s 16,356,608, 2010s 13,914,847, 2020s 11,315,625.
- **8-K events:** 2,550,882 rows, 1993-11-08 to 2026-11-27. Most common codes: 91 (1,113,347), 81 (834,905), 34 (540,585), 22 (380,501), 71 (294,399), 52 (237,675). Code meanings are on Sharadar's events page.
- **Corporate actions:** 723,969 rows, 1997-12-31 to 2026-11-30. By type: dividend 563,256, listed 22,800, delisted 18,443, tickerchangeto 13,264, tickerchangefrom 13,264, split 13,232, initiated 8,406, acquisitionby 8,134.

## Fields named in the company factors doc

39 of 39 present in fundamentals. Full list in field_check.csv; every column of every table in fields.csv.

## Largest gaps in quarterly data

- CYRNQ: 57 quarters missing
- APLD: 49 quarters missing
- TEVA: 45 quarters missing
- BHC: 42 quarters missing
- AVDL: 39 quarters missing

## Owner-signal tables (optional)

- insiders: downloaded as 'insiders' (whole table), 248 MB in 2s
- holdings: downloaded as 'holdings' (whole table), 717 MB in 4s

## Not committed

- Raw tables stay on the runner and are not committed (size and licence).
