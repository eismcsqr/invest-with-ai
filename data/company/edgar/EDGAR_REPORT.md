# Company scores on EDGAR alone

Run: 2026-12-02. Fundamentals from SEC's XBRL company facts, swapped in for Sharadar's; the company list, industry groups, prices, 8-K results days, insider trades and institutional holdings still come from the Sharadar tables on the runner (they stand in for whatever replaces them). Write-up: docs/edgar-scores.md. Code: scripts/edgar_compare.py, scripts/edgar_fundamentals.py.

EDGAR facts read from SEC's per-company API (10,756 companies).

## Today (2026-12-01)

| | Sharadar | EDGAR |
|---|---|---|
| Listed common stocks | 5,501 | 5,501 |
| With a filing in the last 200 days | 5,340 | 4,418 |
| Peer-set companies (above the size floor) | 4,197 | 3,248 |
| Score from the four fundamentals factors | 5,074 | 4,122 |
| Company score (all six factors) | 5,501 | 4,889 |
| Growth reading | 4,244 | 3,180 |
| Profitability reading | 4,705 | 3,815 |
| Balance sheet reading | 4,777 | 3,858 |
| Capital use reading | 5,065 | 3,965 |
| Earnings surprise reading | 4,978 | 4,159 |
| Owner signals reading | 5,501 | 4,582 |
| Confidence High / Medium / Low | 711 / 3,062 / 1,728 | 601 / 1,994 / 2,294 |

Both have a fresh filing for 4,418 companies; Sharadar only 922; EDGAR only 0.

**Why Sharadar has a company EDGAR doesn't:**

- latest EDGAR filing older than 200 days: 433
- files in IFRS, not US GAAP: 307
- facts found but no 10-K or 10-Q period could be read: 122
- reports in another currency: 42
- no XBRL facts at SEC for that CIK: 16
- no SEC number (CIK) in Sharadar's company list: 2

By Sharadar category: ADR Common Stock 584, Canadian Common Stock 147, ADR Common Stock Primary Class 124, Domestic Common Stock Primary Class 31, Domestic Common Stock 26, Canadian Common Stock Primary Class 10.

**Finding companies without Sharadar:** 0 of 5,501 listed tickers are in SEC's own ticker list (company_tickers.json), 0 with the same SEC number Sharadar links. SEC's list has current tickers only, so history needs another link (see the write-up).

### How close the readings are (companies scored by both)

| | Companies | Same band | Within one band step | Correlation |
|---|---|---|---|---|
| Growth | 3,153 | 80% | 97% | 0.90 |
| Profitability | 3,747 | 79% | 99% | 0.94 |
| Balance sheet | 3,770 | 70% | 95% | 0.81 |
| Capital use | 3,951 | 72% | 98% | 0.91 |
| Earnings surprise | 4,159 | 85% | 99% | 0.97 |
| Owner signals | 4,582 | 93% | 100% | 0.98 |

| Score | Companies | Same sign | Within 0.5 | Correlation | Mean gap | Top-fifth overlap |
|---|---|---|---|---|---|---|
| Fundamentals only | 4,108 | 89% | 76% | 0.87 | 0.38 | 76% |
| All six factors | 4,889 | 86% | 78% | 0.77 | 0.38 | 67% |

### Measures

| Measure | Factor | Applies to | Sharadar has | EDGAR has | Rank correlation | Mean percentile gap |
|---|---|---|---|---|---|---|
| Revenue growth | Growth | 5,501 | 77% | 57% | 0.91 | 5.3 |
| Change in revenue growth | Growth | 5,501 | 73% | 53% | 0.88 | 6.3 |
| Earnings change ÷ market value | Growth | 4,900 | 83% | 66% | 0.97 | 3.0 |
| Deferred revenue growth | Growth | 821 | 62% | 57% | 0.91 | 4.5 |
| Deposit growth | Growth | 466 | 71% | 61% | 0.99 | 1.0 |
| Tangible book per share growth | Growth | 601 | 87% | 75% | 0.94 | 4.3 |
| Return on equity | Profitability | 5,501 | 81% | 65% | 0.99 | 2.5 |
| Operating margin | Profitability | 4,900 | 80% | 54% | 0.98 | 4.2 |
| Return on invested capital | Profitability | 4,900 | 85% | 68% | 0.93 | 8.9 |
| Operating margin swings (3 years) | Profitability | 4,900 | 71% | 55% | 0.98 | 4.0 |
| Gross margin | Profitability | 1,584 | 94% | 62% | 0.92 | 5.3 |
| Incremental margin | Profitability | 393 | 81% | 61% | 0.90 | 7.0 |
| EBITDA margin | Profitability | 91 | 80% | 66% | 0.95 | 6.2 |
| Return on assets | Profitability | 466 | 92% | 80% | 1.00 | 1.8 |
| Efficiency ratio (costs ÷ revenue) | Profitability | 466 | 90% | 75% | 0.80 | 7.9 |
| Net debt ÷ EBITDA | Balance sheet | 4,900 | 68% | 56% | 0.92 | 6.6 |
| Interest cover | Balance sheet | 4,900 | 72% | 46% | 0.92 | 5.7 |
| Share of debt due within a year | Balance sheet | 4,900 | 90% | 73% | 0.62 | 13.7 |
| Inventory turns | Balance sheet | 1,477 | 67% | 47% | 0.99 | 3.2 |
| Cash runway (years of cash burn) | Balance sheet | 963 | 93% | 81% | 0.99 | 2.3 |
| Tangible equity ÷ tangible assets | Balance sheet | 601 | 95% | 85% | 1.00 | 1.8 |
| Debt ÷ equity | Balance sheet | 135 | 99% | 91% | 0.74 | 11.0 |
| Total payout yield (dividends + buybacks) | Capital use | 5,501 | 97% | 75% | 0.80 | 13.4 |
| Change in share count | Capital use | 5,501 | 92% | 70% | 0.95 | 3.8 |
| Free cash flow yield | Capital use | 4,900 | 88% | 69% | 0.91 | 6.0 |
| Share-based pay ÷ revenue | Capital use | 821 | 85% | 67% | 0.92 | 4.8 |
| R&D ÷ revenue (not scored) | Profitability | 1,784 | 79% | 50% | 0.95 | 6.3 |
| Capex ÷ depreciation (not scored) | Capital use | 393 | 90% | 72% | 0.86 | 8.3 |
| Reinvestment rate (capex ÷ operating cash) (not scored) | Capital use | 146 | 80% | 40% | 0.86 | 8.3 |
| Capex ÷ revenue (not scored) | Capital use | 91 | 85% | 56% | 0.87 | 6.5 |
| Dividend payout ratio (not scored) | Capital use | 130 | 68% | 52% | 0.69 | 10.8 |

### Which lines count as debt and EBIT

Each version was tried on the latest filing both have; the one closest to Sharadar is used everywhere below: **debt:all leases**, **ebit:net income**.

| Version | Debt within 1% | Debt within 10% | Due within a year, within 1% | EBIT within 1% |
|---|---|---|---|---|
| debt:core | 32% | 43% | 43% |  |
| debt:banks | 32% | 44% | 43% |  |
| debt:finance leases | 32% | 45% | 42% |  |
| debt:all leases | 51% | 63% | 61% |  |
| ebit:pretax |  |  |  | 55% |
| ebit:net income |  |  |  | 65% |

### Numbers on the same filing

Latest period both have, companies with a fresh filing in both. Gaps here are mostly definitions (which lines count as debt, how revenue is taken for banks) rather than wrong numbers.

| Field | Both have | Within 1% | Within 10% | Only one has |
|---|---|---|---|---|
| revenue | 3,511 | 82% | 89% | 598 |
| netinc | 3,994 | 95% | 97% | 135 |
| equity | 4,325 | 98% | 99% | 39 |
| assets | 4,357 | 99% | 99% | 7 |
| debt | 4,358 | 53% | 68% | 6 |
| cashneq | 4,344 | 78% | 87% | 20 |
| ebit | 4,005 | 68% | 82% | 124 |
| opinc | 3,226 | 85% | 92% | 896 |
| gp | 2,117 | 88% | 90% | 1,990 |
| ncfo | 3,951 | 98% | 99% | 163 |
| capex | 2,992 | 60% | 74% | 1,109 |
| depamor | 3,562 | 55% | 64% | 540 |
| ncfdiv | 3,951 | 95% | 95% | 163 |
| ncfcommon | 3,972 | 44% | 54% | 143 |
| sbcomp | 3,399 | 93% | 95% | 702 |
| rnd | 1,596 | 93% | 94% | 2,510 |
| inventory | 1,925 | 94% | 95% | 2,438 |
| deferredrev | 2,125 | 53% | 57% | 2,239 |
| deposits | 355 | 87% | 87% | 4,008 |
| intangibles | 2,962 | 87% | 90% | 1,401 |
| sharesbas | 4,059 | 90% | 95% | 305 |
| marketcap | 4,051 | 91% | 95% | 309 |

### By broad group (fundamentals score)

| Broad group | Listed | Sharadar | EDGAR |
|---|---|---|---|
| Consumer nondurables | 196 | 93% | 76% |
| Consumer durables | 117 | 95% | 74% |
| Manufacturing | 393 | 93% | 79% |
| Energy | 146 | 92% | 79% |
| Chemicals | 107 | 95% | 81% |
| Business equipment | 822 | 96% | 77% |
| Telecom | 91 | 89% | 69% |
| Utilities | 130 | 91% | 66% |
| Shops | 343 | 97% | 83% |
| Healthcare | 963 | 94% | 82% |
| Money | 1,350 | 88% | 74% |
| Other | 843 | 91% | 62% |

## Measured check, 2011-12-31 to 2026-06-30 (59 quarter ends)

Top fifth minus bottom fifth inside each detailed group, next-quarter return relative to the group's median, percent per quarter, as in docs/company-check.md. Same quarters, same prices and returns; only the fundamentals differ. Range: 95% bootstrap. The last column is how closely the two quarterly spread series move together.

| Item | Sharadar | Range | EDGAR | Range | Sharadar 2012-19 / 2020 on | EDGAR 2012-19 / 2020 on | Same-quarter correlation |
|---|---|---|---|---|---|---|---|
| Growth | +0.45 | -0.30 to +1.17 | +0.28 | -0.39 to +0.92 | +0.51 / +0.45 | +0.00 / +0.46 | 0.89 |
| Profitability | +1.42 | -0.20 to +2.97 | +1.19 | -0.33 to +2.70 | +1.64 / +1.34 | +1.42 / +1.08 | 0.99 |
| Balance sheet | +1.20 | +0.08 to +2.27 | +0.32 | -0.77 to +1.38 | +0.96 / +1.65 | +0.55 / +0.22 | 0.96 |
| Capital use | +1.67 | +0.30 to +2.99 | +1.60 | +0.13 to +3.01 | +1.14 / +2.48 | +1.17 / +2.34 | 0.98 |
| Earnings surprise | +0.72 | +0.31 to +1.16 | +0.68 | +0.24 to +1.15 | +0.78 / +0.64 | +0.67 / +0.70 | 0.93 |
| Owner signals | -0.58 | -1.03 to -0.14 | -0.98 | -1.42 to -0.56 | -0.38 / -0.94 | -0.64 / -1.51 | 0.89 |
| Score from fundamentals only | +1.76 | +0.34 to +3.08 | +1.34 | -0.10 to +2.71 | +1.54 / +2.22 | +1.30 / +1.59 | 0.97 |
| Company score (six factors) | +1.65 | +0.46 to +2.76 | +1.24 | +0.03 to +2.41 | +1.52 / +1.93 | +1.29 / +1.21 | 0.96 |

### Every measure

| Measure | Scored | Sharadar | Range | EDGAR | Range | Correlation |
|---|---|---|---|---|---|---|
| Revenue growth | yes | +0.34 | -0.66 to +1.30 | +0.32 | -0.56 to +1.21 | 0.94 |
| Change in revenue growth | yes | +0.08 | -0.46 to +0.61 | +0.18 | -0.37 to +0.73 | 0.62 |
| Earnings change ÷ market value | yes | +0.69 | +0.06 to +1.29 | +0.51 | -0.13 to +1.15 | 0.89 |
| Deferred revenue growth | yes | +1.78 | +0.54 to +3.09 | +1.46 | +0.36 to +2.49 | 0.63 |
| Deposit growth | yes | +0.26 | -0.71 to +1.19 | +0.24 | -0.68 to +1.12 | 0.80 |
| Tangible book per share growth | yes | +0.77 | -0.15 to +1.82 | +0.71 | -0.13 to +1.61 | 0.80 |
| Return on equity | yes | +1.02 | -0.25 to +2.25 | +0.90 | -0.42 to +2.22 | 0.99 |
| Operating margin | yes | +1.10 | -0.40 to +2.53 | +0.90 | -0.81 to +2.48 | 0.98 |
| Return on invested capital | yes | +1.26 | -0.18 to +2.67 | +1.30 | -0.14 to +2.78 | 0.96 |
| Operating margin swings (3 years) | yes | +1.25 | -0.38 to +2.75 | +1.19 | -0.42 to +2.71 | 0.98 |
| Gross margin | yes | +0.38 | -0.61 to +1.31 | +0.17 | -0.84 to +1.12 | 0.86 |
| Incremental margin | yes | +0.01 | -1.38 to +1.47 | -0.04 | -1.87 to +1.86 | 0.78 |
| EBITDA margin | yes | -0.51 | -2.91 to +1.94 | -0.20 | -2.91 to +2.56 | 0.56 |
| Return on assets | yes | -0.83 | -1.76 to +0.09 | -0.60 | -1.63 to +0.44 | 0.84 |
| Efficiency ratio (costs ÷ revenue) | yes | -0.56 | -1.59 to +0.46 | +0.06 | -0.83 to +1.00 | 0.61 |
| Net debt ÷ EBITDA | yes | +1.03 | -0.35 to +2.34 | +0.42 | -0.87 to +1.63 | 0.96 |
| Interest cover | yes | +1.07 | -0.36 to +2.44 | +0.29 | -0.99 to +1.59 | 0.94 |
| Share of debt due within a year | yes | +0.88 | +0.21 to +1.57 | -0.03 | -0.64 to +0.59 | 0.73 |
| Inventory turns | yes | +0.90 | -0.30 to +2.03 | +0.63 | -0.43 to +1.68 | 0.85 |
| Cash runway (years of cash burn) | yes | +2.58 | -0.08 to +5.12 | +2.80 | +0.08 to +5.46 | 0.98 |
| Tangible equity ÷ tangible assets | yes | -0.39 | -1.17 to +0.42 | -1.17 | -2.05 to -0.22 | 0.83 |
| Debt ÷ equity | yes | -0.51 | -1.99 to +1.00 | -0.73 | -2.32 to +0.72 | 0.76 |
| Total payout yield (dividends + buybacks) | yes | +0.80 | -0.23 to +1.78 | +0.44 | -0.67 to +1.49 | 0.94 |
| Change in share count | yes | +2.01 | +0.71 to +3.26 | +1.72 | +0.44 to +2.92 | 0.98 |
| Free cash flow yield | yes | +1.64 | +0.49 to +2.69 | +1.43 | +0.21 to +2.59 | 0.96 |
| Share-based pay ÷ revenue | yes | +0.06 | -1.76 to +1.88 | -0.28 | -2.12 to +1.52 | 0.90 |
| R&D ÷ revenue | no | +0.19 | -1.39 to +1.83 | -0.19 | -1.66 to +1.37 | 0.89 |
| Capex ÷ depreciation | no | -1.14 | -2.39 to +0.17 | -1.31 | -2.93 to +0.29 | 0.72 |
| Reinvestment rate (capex ÷ operating cash) | no | -0.19 | -2.22 to +1.75 | +2.74 | -0.06 to +5.30 | 0.67 |
| Capex ÷ revenue | no | -1.28 | -3.65 to +1.10 | -0.00 | -3.26 to +3.00 | 0.60 |
| Dividend payout ratio | no | -0.91 | -3.08 to +1.22 | +0.02 | -1.85 to +1.66 | -0.18 |
| Results-day move beyond peers | yes | +0.72 | +0.31 to +1.16 | +0.68 | +0.24 to +1.15 | 0.93 |
| Net insider buying, 6 months | yes | -0.85 | -1.58 to -0.14 | -1.10 | -1.80 to -0.35 | 0.81 |
| Change in institutional ownership | yes | -1.10 | -1.86 to -0.39 | -0.89 | -1.68 to -0.15 | 0.95 |

### Companies with fundamentals, by quarter

Listed companies with a filing in the last 200 days. 'Later left' counts companies that no longer trade today: the survivorship check.

| Quarter end | Listed | Sharadar | EDGAR | Later left: listed | Sharadar | EDGAR |
|---|---|---|---|---|---|---|
| 2011-12-31 | 5,207 | 92% | 81% | 3,022 | 90% | 81% |
| 2012-12-31 | 5,108 | 90% | 82% | 2,839 | 88% | 82% |
| 2013-12-31 | 5,105 | 91% | 82% | 2,722 | 89% | 82% |
| 2014-12-31 | 5,244 | 92% | 82% | 2,707 | 90% | 82% |
| 2015-12-31 | 5,205 | 93% | 82% | 2,530 | 90% | 83% |
| 2016-12-31 | 5,034 | 94% | 83% | 2,255 | 91% | 83% |
| 2017-12-31 | 5,008 | 94% | 82% | 2,068 | 92% | 83% |
| 2018-12-31 | 5,053 | 95% | 82% | 1,912 | 93% | 82% |
| 2019-12-31 | 5,056 | 95% | 81% | 1,732 | 93% | 82% |
| 2020-12-31 | 5,354 | 96% | 80% | 1,718 | 95% | 79% |
| 2021-12-31 | 6,229 | 97% | 80% | 2,067 | 97% | 82% |
| 2022-12-31 | 6,042 | 98% | 82% | 1,725 | 98% | 86% |
| 2023-12-31 | 5,645 | 98% | 81% | 1,155 | 98% | 86% |
| 2024-12-31 | 5,439 | 97% | 80% | 690 | 97% | 85% |
| 2025-12-31 | 5,463 | 98% | 80% | 304 | 96% | 82% |
| 2026-06-30 | 5,531 | 99% | 86% | 127 | 96% | 89% |

## Notes

- Market value for EDGAR rows: shares on the filing's cover page times the Sharadar `closeunadj` price on the filing date. Any price source can replace it.
- Per-company results are not saved: the repository is public and the Sharadar licence doesn't allow redistributing its data.
- The tags each field uses and how many of today's companies report them: tag_usage.csv (104 tags).
