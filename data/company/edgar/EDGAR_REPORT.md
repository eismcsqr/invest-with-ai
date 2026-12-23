# Company scores on EDGAR alone

Run: 2026-12-23. Fundamentals from SEC's XBRL company facts, swapped in for Sharadar's; the company list, industry groups, prices, 8-K results days, insider trades and institutional holdings still come from the Sharadar tables on the runner (they stand in for whatever replaces them). Write-up: docs/edgar-scores.md. Code: scripts/edgar_compare.py, scripts/edgar_fundamentals.py.

EDGAR facts read from bulk file (companyfacts.zip).

## Today (2026-12-22)

| | Sharadar | EDGAR |
|---|---|---|
| Listed common stocks | 5,485 | 5,485 |
| With a filing in the last 200 days | 5,328 | 4,376 |
| Peer-set companies (above the size floor) | 4,177 | 3,211 |
| Score from the four fundamentals factors | 5,056 | 4,079 |
| Company score (all six factors) | 5,249 | 4,368 |
| Growth reading | 4,232 | 3,195 |
| Profitability reading | 4,693 | 3,793 |
| Balance sheet reading | 4,756 | 3,830 |
| Capital use reading | 5,046 | 3,921 |
| Earnings surprise reading | 4,983 | 4,122 |
| Owner signals reading | 5,484 | 4,566 |
| Confidence High / Medium / Low | 715 / 3,069 / 1,465 | 602 / 1,997 / 1,769 |

Both have a fresh filing for 4,374 companies; Sharadar only 954; EDGAR only 2.

**Why Sharadar has a company EDGAR doesn't:**

- latest EDGAR filing older than 200 days: 471
- files in IFRS, not US GAAP: 301
- facts found but no 10-K or 10-Q period could be read: 125
- reports in another currency: 42
- no XBRL facts at SEC for that CIK: 13
- no SEC number (CIK) in Sharadar's company list: 2

By Sharadar category: ADR Common Stock 610, Canadian Common Stock 147, ADR Common Stock Primary Class 130, Domestic Common Stock Primary Class 31, Domestic Common Stock 26, Canadian Common Stock Primary Class 10.

**Finding companies without Sharadar:** 5,480 of 5,485 listed tickers are in SEC's own ticker list (company_tickers.json), 5,468 with the same SEC number Sharadar links. SEC's list has current tickers only, so history needs another link (see the write-up).

### How close the readings are (companies scored by both)

| | Companies | Same band | Within one band step | Correlation |
|---|---|---|---|---|
| Growth | 3,169 | 81% | 97% | 0.90 |
| Profitability | 3,721 | 79% | 99% | 0.94 |
| Balance sheet | 3,738 | 71% | 95% | 0.81 |
| Capital use | 3,905 | 72% | 98% | 0.91 |
| Earnings surprise | 4,121 | 85% | 99% | 0.97 |
| Owner signals | 4,565 | 93% | 100% | 0.98 |

| Score | Companies | Same sign | Within 0.5 | Correlation | Mean gap | Top-fifth overlap |
|---|---|---|---|---|---|---|
| Fundamentals only | 4,062 | 88% | 76% | 0.87 | 0.37 | 75% |
| All six factors | 4,364 | 87% | 75% | 0.84 | 0.38 | 74% |

### Measures

| Measure | Factor | Applies to | Sharadar has | EDGAR has | Rank correlation | Mean percentile gap |
|---|---|---|---|---|---|---|
| Revenue growth | Growth | 5,485 | 77% | 58% | 0.91 | 5.5 |
| Change in revenue growth | Growth | 5,485 | 73% | 54% | 0.88 | 6.2 |
| Earnings change ÷ market value | Growth | 4,886 | 83% | 65% | 0.97 | 3.0 |
| Deferred revenue growth | Growth | 815 | 62% | 57% | 0.92 | 3.9 |
| Deposit growth | Growth | 466 | 71% | 61% | 0.99 | 1.0 |
| Tangible book per share growth | Growth | 599 | 87% | 75% | 0.95 | 3.6 |
| Return on equity | Profitability | 5,485 | 81% | 65% | 0.99 | 2.4 |
| Operating margin | Profitability | 4,886 | 80% | 54% | 0.98 | 4.1 |
| Return on invested capital | Profitability | 4,886 | 84% | 67% | 0.93 | 8.9 |
| Operating margin swings (3 years) | Profitability | 4,886 | 71% | 55% | 0.98 | 3.9 |
| Gross margin | Profitability | 1,577 | 93% | 62% | 0.93 | 5.0 |
| Incremental margin | Profitability | 394 | 82% | 62% | 0.90 | 6.9 |
| EBITDA margin | Profitability | 91 | 79% | 65% | 0.95 | 5.9 |
| Return on assets | Profitability | 466 | 92% | 80% | 1.00 | 1.7 |
| Efficiency ratio (costs ÷ revenue) | Profitability | 466 | 90% | 75% | 0.80 | 7.9 |
| Net debt ÷ EBITDA | Balance sheet | 4,886 | 68% | 56% | 0.92 | 6.7 |
| Interest cover | Balance sheet | 4,886 | 72% | 46% | 0.92 | 5.8 |
| Share of debt due within a year | Balance sheet | 4,886 | 90% | 73% | 0.62 | 13.6 |
| Inventory turns | Balance sheet | 1,470 | 67% | 47% | 0.99 | 3.3 |
| Cash runway (years of cash burn) | Balance sheet | 962 | 93% | 81% | 0.99 | 2.1 |
| Tangible equity ÷ tangible assets | Balance sheet | 599 | 95% | 85% | 1.00 | 1.7 |
| Debt ÷ equity | Balance sheet | 133 | 98% | 92% | 0.74 | 11.0 |
| Total payout yield (dividends + buybacks) | Capital use | 5,485 | 97% | 74% | 0.81 | 13.3 |
| Change in share count | Capital use | 5,485 | 92% | 70% | 0.95 | 3.7 |
| Free cash flow yield | Capital use | 4,886 | 88% | 69% | 0.92 | 6.0 |
| Share-based pay ÷ revenue | Capital use | 815 | 84% | 67% | 0.93 | 4.6 |
| Capex ÷ depreciation | Capital use | 394 | 90% | 71% | 0.85 | 8.0 |
| Capex ÷ revenue | Capital use | 91 | 84% | 56% | 0.87 | 6.9 |
| R&D ÷ revenue (not scored) | Profitability | 1,777 | 79% | 50% | 0.96 | 6.1 |
| Reinvestment rate (capex ÷ operating cash) (not scored) | Capital use | 145 | 80% | 40% | 0.85 | 8.7 |
| Dividend payout ratio (not scored) | Capital use | 130 | 67% | 52% | 0.69 | 10.5 |

### Which lines count as debt and EBIT

Each version was tried on the latest filing both have; the one closest to Sharadar is used everywhere below: **debt:all leases**, **ebit:net income**.

| Version | Debt within 1% | Debt within 10% | Due within a year, within 1% | EBIT within 1% |
|---|---|---|---|---|
| debt:core | 32% | 43% | 43% |  |
| debt:banks | 32% | 44% | 43% |  |
| debt:finance leases | 32% | 45% | 42% |  |
| debt:all leases | 51% | 63% | 60% |  |
| ebit:pretax |  |  |  | 56% |
| ebit:net income |  |  |  | 66% |

### Numbers on the same filing

Latest period both have, companies with a fresh filing in both. Gaps here are mostly definitions (which lines count as debt, how revenue is taken for banks) rather than wrong numbers.

| Field | Both have | Within 1% | Within 10% | Only one has |
|---|---|---|---|---|
| revenue | 3,504 | 82% | 89% | 560 |
| netinc | 3,957 | 95% | 97% | 128 |
| equity | 4,284 | 98% | 99% | 38 |
| assets | 4,314 | 99% | 99% | 8 |
| debt | 4,316 | 53% | 68% | 6 |
| cashneq | 4,302 | 78% | 87% | 20 |
| ebit | 3,966 | 68% | 82% | 119 |
| opinc | 3,190 | 85% | 93% | 887 |
| gp | 2,092 | 88% | 91% | 1,968 |
| ncfo | 3,937 | 98% | 99% | 134 |
| capex | 2,971 | 60% | 74% | 1,087 |
| depamor | 3,536 | 55% | 64% | 522 |
| ncfdiv | 3,925 | 95% | 96% | 146 |
| ncfcommon | 3,943 | 44% | 54% | 129 |
| sbcomp | 3,377 | 93% | 95% | 680 |
| rnd | 1,584 | 93% | 94% | 2,476 |
| inventory | 1,896 | 94% | 95% | 2,425 |
| deferredrev | 2,101 | 53% | 57% | 2,221 |
| deposits | 357 | 87% | 87% | 3,964 |
| intangibles | 2,933 | 87% | 90% | 1,388 |
| sharesbas | 4,019 | 90% | 94% | 303 |
| marketcap | 4,010 | 91% | 96% | 306 |

### By broad group (fundamentals score)

| Broad group | Listed | Sharadar | EDGAR |
|---|---|---|---|
| Consumer nondurables | 196 | 92% | 74% |
| Consumer durables | 118 | 94% | 72% |
| Manufacturing | 394 | 93% | 79% |
| Energy | 145 | 92% | 79% |
| Chemicals | 107 | 95% | 80% |
| Business equipment | 816 | 96% | 75% |
| Telecom | 91 | 88% | 68% |
| Utilities | 130 | 89% | 66% |
| Shops | 341 | 97% | 82% |
| Healthcare | 962 | 94% | 81% |
| Money | 1,344 | 88% | 74% |
| Other | 841 | 90% | 62% |

## Measured check, 2011-12-31 to 2026-06-30 (59 quarter ends)

Top fifth minus bottom fifth inside each detailed group, next-quarter return relative to the group's median, percent per quarter, as in docs/company-check.md. Same quarters, same prices and returns; only the fundamentals differ. Range: 95% bootstrap. The last column is how closely the two quarterly spread series move together.

| Item | Sharadar | Range | EDGAR | Range | Sharadar 2012-19 / 2020 on | EDGAR 2012-19 / 2020 on | Same-quarter correlation |
|---|---|---|---|---|---|---|---|
| Growth | +0.45 | -0.31 to +1.17 | +0.24 | -0.44 to +0.86 | +0.50 / +0.44 | +0.02 / +0.35 | 0.89 |
| Profitability | +1.40 | -0.21 to +2.95 | +1.17 | -0.36 to +2.70 | +1.63 / +1.31 | +1.45 / +1.02 | 0.99 |
| Balance sheet | +1.21 | +0.09 to +2.28 | +0.32 | -0.78 to +1.37 | +0.96 / +1.67 | +0.52 / +0.25 | 0.95 |
| Capital use | +1.67 | +0.32 to +2.98 | +1.57 | +0.09 to +2.99 | +1.13 / +2.49 | +1.05 / +2.38 | 0.98 |
| Earnings surprise | +0.73 | +0.31 to +1.16 | +0.69 | +0.24 to +1.15 | +0.79 / +0.64 | +0.67 / +0.70 | 0.93 |
| Owner signals | -0.59 | -1.05 to -0.15 | -0.99 | -1.43 to -0.57 | -0.37 / -0.97 | -0.63 / -1.52 | 0.89 |
| Score from fundamentals only | +1.79 | +0.39 to +3.12 | +1.30 | -0.10 to +2.67 | +1.55 / +2.25 | +1.22 / +1.62 | 0.97 |
| Company score (six factors) | +1.83 | +0.55 to +2.99 | +1.51 | +0.30 to +2.70 | +1.67 / +2.16 | +1.33 / +1.84 | 0.97 |

### Every measure

| Measure | Scored | Sharadar | Range | EDGAR | Range | Correlation |
|---|---|---|---|---|---|---|
| Revenue growth | yes | +0.35 | -0.63 to +1.31 | +0.30 | -0.61 to +1.19 | 0.94 |
| Change in revenue growth | yes | +0.07 | -0.49 to +0.61 | +0.02 | -0.53 to +0.56 | 0.74 |
| Earnings change ÷ market value | yes | +0.69 | +0.06 to +1.29 | +0.51 | -0.12 to +1.13 | 0.90 |
| Deferred revenue growth | yes | +1.81 | +0.57 to +3.12 | +1.50 | +0.40 to +2.54 | 0.63 |
| Deposit growth | yes | +0.26 | -0.72 to +1.18 | +0.25 | -0.67 to +1.13 | 0.80 |
| Tangible book per share growth | yes | +0.79 | -0.12 to +1.83 | +0.70 | -0.14 to +1.59 | 0.80 |
| Return on equity | yes | +1.02 | -0.25 to +2.25 | +0.91 | -0.40 to +2.24 | 0.99 |
| Operating margin | yes | +1.10 | -0.41 to +2.53 | +0.93 | -0.75 to +2.47 | 0.97 |
| Return on invested capital | yes | +1.26 | -0.19 to +2.67 | +1.31 | -0.14 to +2.80 | 0.96 |
| Operating margin swings (3 years) | yes | +1.24 | -0.39 to +2.75 | +1.18 | -0.44 to +2.70 | 0.98 |
| Gross margin | yes | +0.39 | -0.59 to +1.31 | +0.11 | -0.94 to +1.08 | 0.87 |
| Incremental margin | yes | +0.02 | -1.37 to +1.45 | +0.09 | -1.63 to +1.99 | 0.75 |
| EBITDA margin | yes | -0.54 | -2.93 to +1.92 | +0.33 | -2.47 to +3.45 | 0.63 |
| Return on assets | yes | -0.86 | -1.81 to +0.06 | -0.63 | -1.69 to +0.44 | 0.84 |
| Efficiency ratio (costs ÷ revenue) | yes | -0.60 | -1.63 to +0.42 | +0.08 | -0.82 to +1.03 | 0.61 |
| Net debt ÷ EBITDA | yes | +1.04 | -0.34 to +2.35 | +0.42 | -0.86 to +1.63 | 0.95 |
| Interest cover | yes | +1.08 | -0.34 to +2.45 | +0.28 | -0.99 to +1.57 | 0.94 |
| Share of debt due within a year | yes | +0.88 | +0.21 to +1.56 | -0.02 | -0.63 to +0.59 | 0.72 |
| Inventory turns | yes | +0.93 | -0.26 to +2.07 | +0.51 | -0.61 to +1.62 | 0.86 |
| Cash runway (years of cash burn) | yes | +2.62 | -0.05 to +5.15 | +2.77 | +0.07 to +5.47 | 0.98 |
| Tangible equity ÷ tangible assets | yes | -0.41 | -1.19 to +0.41 | -1.17 | -2.05 to -0.25 | 0.84 |
| Debt ÷ equity | yes | -0.51 | -1.98 to +1.00 | -0.83 | -2.42 to +0.60 | 0.79 |
| Total payout yield (dividends + buybacks) | yes | +0.80 | -0.22 to +1.79 | +0.45 | -0.66 to +1.50 | 0.95 |
| Change in share count | yes | +2.01 | +0.71 to +3.25 | +1.71 | +0.44 to +2.92 | 0.98 |
| Free cash flow yield | yes | +1.62 | +0.47 to +2.66 | +1.40 | +0.15 to +2.60 | 0.96 |
| Share-based pay ÷ revenue | yes | +0.12 | -1.73 to +1.95 | -0.49 | -2.22 to +1.23 | 0.90 |
| Capex ÷ depreciation | yes | +1.11 | -0.20 to +2.39 | +1.20 | -0.36 to +2.75 | 0.72 |
| Capex ÷ revenue | yes | +1.21 | -1.13 to +3.60 | +0.24 | -2.74 to +3.34 | 0.54 |
| R&D ÷ revenue | no | +0.18 | -1.40 to +1.81 | -0.12 | -1.64 to +1.46 | 0.89 |
| Reinvestment rate (capex ÷ operating cash) | no | -0.22 | -2.27 to +1.72 | +2.05 | -0.76 to +4.57 | 0.68 |
| Dividend payout ratio | no | -0.92 | -3.08 to +1.22 | +0.22 | -1.69 to +1.90 | -0.15 |
| Results-day move beyond peers | yes | +0.73 | +0.31 to +1.16 | +0.69 | +0.24 to +1.15 | 0.93 |
| Net insider buying, 6 months | yes | -0.85 | -1.58 to -0.14 | -1.09 | -1.80 to -0.34 | 0.81 |
| Change in institutional ownership | yes | -1.12 | -1.88 to -0.40 | -0.89 | -1.68 to -0.15 | 0.95 |

### Companies with fundamentals, by quarter

Listed companies with a filing in the last 200 days. 'Later left' counts companies that no longer trade today: the survivorship check.

| Quarter end | Listed | Sharadar | EDGAR | Later left: listed | Sharadar | EDGAR |
|---|---|---|---|---|---|---|
| 2011-12-31 | 5,213 | 92% | 81% | 3,033 | 90% | 81% |
| 2012-12-31 | 5,112 | 90% | 82% | 2,850 | 88% | 82% |
| 2013-12-31 | 5,108 | 91% | 82% | 2,733 | 89% | 82% |
| 2014-12-31 | 5,247 | 92% | 82% | 2,718 | 90% | 82% |
| 2015-12-31 | 5,206 | 93% | 83% | 2,539 | 90% | 83% |
| 2016-12-31 | 5,035 | 94% | 83% | 2,264 | 91% | 83% |
| 2017-12-31 | 5,009 | 94% | 82% | 2,079 | 92% | 83% |
| 2018-12-31 | 5,055 | 95% | 82% | 1,927 | 93% | 82% |
| 2019-12-31 | 5,059 | 95% | 81% | 1,748 | 93% | 82% |
| 2020-12-31 | 5,358 | 96% | 80% | 1,736 | 95% | 79% |
| 2021-12-31 | 6,233 | 97% | 80% | 2,091 | 97% | 82% |
| 2022-12-31 | 6,046 | 97% | 82% | 1,749 | 98% | 86% |
| 2023-12-31 | 5,649 | 98% | 81% | 1,179 | 98% | 86% |
| 2024-12-31 | 5,443 | 97% | 80% | 715 | 97% | 85% |
| 2025-12-31 | 5,467 | 98% | 80% | 332 | 96% | 82% |
| 2026-06-30 | 5,535 | 99% | 86% | 156 | 97% | 88% |

## Notes

- Market value for EDGAR rows: shares on the filing's cover page times the Sharadar `closeunadj` price on the filing date. Any price source can replace it.
- Per-company results are not saved: the repository is public and the Sharadar licence doesn't allow redistributing its data.
- The tags each field uses and how many of today's companies report them: tag_usage.csv (104 tags).
