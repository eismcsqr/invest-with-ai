# Company data check report

Run: 2026-12-05. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 687,188 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,401 of 17,896 companies with fundamentals are delisted; 14,757 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.20% of quarters missing between each company's first and last quarter (7,559 of 628,541), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-04 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,896 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,054, fundamentals 17,896, holdings_investor 13,362, insiders 12,287, funds 10,153.
- **Fundamentals:** 17,092 companies with as-first-reported quarterly rows (687,188 rows). Rows by dimension: ARQ 687,188, ART 693,934, ARY 187,085, MRQ 724,791, MRT 744,313, MRY 203,909.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,667,586 rows, 21,054 tickers, 1997-12-31 to 2026-12-04. Rows by decade: 1990s 4,048,752, 2000s 16,353,000, 2010s 13,915,319, 2020s 11,350,515.
- **8-K events:** 2,552,194 rows, 1993-11-08 to 2026-12-04. Most common codes: 91 (1,113,851), 81 (835,566), 34 (540,664), 22 (380,611), 71 (294,603), 52 (237,840). Code meanings are on Sharadar's events page.
- **Corporate actions:** 725,615 rows, 1997-12-31 to 2026-12-08. By type: dividend 564,653, listed 22,822, delisted 18,457, split 13,279, tickerchangeto 13,275, tickerchangefrom 13,275, initiated 8,407, acquisitionof 8,154.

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
