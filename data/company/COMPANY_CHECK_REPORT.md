# Company data check report

Run: 2026-12-02. Source: Sharadar (direct API, bulk download of each table).

## The six checks

| Check | Result | Detail |
|---|---|---|
| Matches EDGAR within 1% | pass | 79 of 80 numbers within 1% (98.75%) across 6 companies; see edgar_check.csv |
| No number dated before its filing | pass | 0 of 687,037 as-first-reported quarterly rows have a filing date before the period end |
| Splits handled | pass | AAPL 4-for-1 on 2020-08-31: adjusted close moved 1.034x, unadjusted 0.258x (ok); AAPL 7-for-1 on 2014-06-09: adjusted close moved 1.016x, unadjusted 0.145x (ok); NVDA 10-for-1 on 2024-06-10: adjusted close moved 1.007x, unadjusted 0.101x (ok) |
| Delisted names present | pass | 12,398 of 17,894 companies with fundamentals are delisted; 14,753 delisted tickers have daily prices |
| Under 2% missing quarters | pass | 1.21% of quarters missing between each company's first and last quarter (7,576 of 628,443), domestic common stocks with at least 4 quarters |
| New filings within 5 days | pass | newest filing date in the data is 2026-12-01 (1 days before this run). A recent date means filings are arriving; the delay for each new filing shows up week to week. |

## Tables

- **Tickers:** 17,894 companies with fundamentals, 49 French industry groups (famaindustry). Rows by table: stocks 21,052, fundamentals 17,894, holdings_investor 13,358, insiders 12,288, funds 10,132.
- **Fundamentals:** 17,090 companies with as-first-reported quarterly rows (687,037 rows). Rows by dimension: ARQ 687,037, ART 693,783, ARY 187,066, MRQ 724,638, MRT 744,145, MRY 203,886.
- **Filing lag:** median 44 days from period end to filing, 90th percentile 89.
- **Daily prices:** 45,647,945 rows, 21,052 tickers, 1997-12-31 to 2026-12-01. Rows by decade: 1990s 4,048,246, 2000s 16,356,608, 2010s 13,914,847, 2020s 11,328,244.
- **8-K events:** 2,551,527 rows, 1993-11-08 to 2026-12-01. Most common codes: 91 (1,113,613), 81 (835,276), 34 (540,609), 22 (380,526), 71 (294,526), 52 (237,749). Code meanings are on Sharadar's events page.
- **Corporate actions:** 724,978 rows, 1997-12-31 to 2026-12-03. By type: dividend 564,219, listed 22,800, delisted 18,448, tickerchangeto 13,269, tickerchangefrom 13,269, split 13,244, initiated 8,406, acquisitionby 8,138.

## Fields named in the company factors doc

39 of 39 present in fundamentals. Full list in field_check.csv; every column of every table in fields.csv.

## Largest gaps in quarterly data

- CYRNQ: 57 quarters missing
- APLD: 49 quarters missing
- TEVA: 45 quarters missing
- BHC: 42 quarters missing
- AVDL: 39 quarters missing

## Owner-signal tables (optional)

- insiders: downloaded as 'insiders' (whole table), 248 MB in 3s
- holdings: downloaded as 'holdings' (whole table), 717 MB in 4s

## Not committed

- Raw tables stay on the runner and are not committed (size and licence).
