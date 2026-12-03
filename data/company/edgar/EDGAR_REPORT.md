# Company scores on EDGAR alone

Run: 2026-12-03. Fundamentals from SEC's XBRL company facts, swapped in for Sharadar's; the company list, industry groups, prices, 8-K results days, insider trades and institutional holdings still come from the Sharadar tables on the runner (they stand in for whatever replaces them). Write-up: docs/edgar-scores.md. Code: scripts/edgar_compare.py, scripts/edgar_fundamentals.py.

EDGAR facts read from bulk file (companyfacts.zip).

## Today (2026-12-02)

| | Sharadar | EDGAR |
|---|---|---|
| Listed common stocks | 5,502 | 5,502 |
| With a filing in the last 200 days | 5,329 | 4,398 |
| Peer-set companies (above the size floor) | 4,188 | 3,232 |
| Score from the four fundamentals factors | 5,063 | 4,103 |
| Company score (all six factors) | 5,258 | 4,396 |
| Growth reading | 4,234 | 3,216 |
| Profitability reading | 4,698 | 3,814 |
| Balance sheet reading | 4,766 | 3,853 |
| Capital use reading | 5,054 | 3,946 |
| Earnings surprise reading | 4,974 | 4,136 |
| Owner signals reading | 5,502 | 4,584 |
| Confidence High / Medium / Low | 715 / 3,086 / 1,457 | 604 / 1,981 / 1,811 |

Both have a fresh filing for 4,397 companies; Sharadar only 932; EDGAR only 1.

**Why Sharadar has a company EDGAR doesn't:**

- latest EDGAR filing older than 200 days: 449
- files in IFRS, not US GAAP: 303
- facts found but no 10-K or 10-Q period could be read: 120
- reports in another currency: 42
- no XBRL facts at SEC for that CIK: 16
- no SEC number (CIK) in Sharadar's company list: 2

By Sharadar category: ADR Common Stock 594, Canadian Common Stock 147, ADR Common Stock Primary Class 125, Domestic Common Stock Primary Class 31, Domestic Common Stock 25, Canadian Common Stock Primary Class 10.

**Finding companies without Sharadar:** 5,498 of 5,502 listed tickers are in SEC's own ticker list (company_tickers.json), 5,488 with the same SEC number Sharadar links. SEC's list has current tickers only, so history needs another link (see the write-up).

### How close the readings are (companies scored by both)

| | Companies | Same band | Within one band step | Correlation |
|---|---|---|---|---|
| Growth | 3,188 | 81% | 97% | 0.91 |
| Profitability | 3,744 | 79% | 99% | 0.94 |
| Balance sheet | 3,762 | 71% | 95% | 0.81 |
| Capital use | 3,930 | 73% | 98% | 0.91 |
| Earnings surprise | 4,135 | 85% | 99% | 0.97 |
| Owner signals | 4,584 | 93% | 100% | 0.98 |

| Score | Companies | Same sign | Within 0.5 | Correlation | Mean gap | Top-fifth overlap |
|---|---|---|---|---|---|---|
| Fundamentals only | 4,087 | 89% | 76% | 0.87 | 0.37 | 75% |
| All six factors | 4,395 | 88% | 75% | 0.84 | 0.38 | 74% |

### Measures

| Measure | Factor | Applies to | Sharadar has | EDGAR has | Rank correlation | Mean percentile gap |
|---|---|---|---|---|---|---|
| Revenue growth | Growth | 5,502 | 77% | 58% | 0.91 | 5.4 |
| Change in revenue growth | Growth | 5,502 | 73% | 54% | 0.88 | 6.2 |
| Earnings change ÷ market value | Growth | 4,901 | 83% | 66% | 0.97 | 2.9 |
| Deferred revenue growth | Growth | 821 | 62% | 57% | 0.91 | 4.4 |
| Deposit growth | Growth | 466 | 71% | 61% | 0.99 | 1.0 |
| Tangible book per share growth | Growth | 601 | 87% | 75% | 0.95 | 4.1 |
| Return on equity | Profitability | 5,502 | 81% | 65% | 0.99 | 2.4 |
| Operating margin | Profitability | 4,901 | 79% | 54% | 0.98 | 4.1 |
| Return on invested capital | Profitability | 4,901 | 84% | 68% | 0.93 | 8.8 |
| Operating margin swings (3 years) | Profitability | 4,901 | 71% | 55% | 0.98 | 4.0 |
| Gross margin | Profitability | 1,584 | 93% | 62% | 0.92 | 5.1 |
| Incremental margin | Profitability | 393 | 81% | 62% | 0.90 | 7.0 |
| EBITDA margin | Profitability | 91 | 79% | 65% | 0.95 | 5.8 |
| Return on assets | Profitability | 466 | 92% | 80% | 1.00 | 1.7 |
| Efficiency ratio (costs ÷ revenue) | Profitability | 466 | 90% | 75% | 0.80 | 7.9 |
| Net debt ÷ EBITDA | Balance sheet | 4,901 | 68% | 56% | 0.92 | 6.6 |
| Interest cover | Balance sheet | 4,901 | 72% | 46% | 0.92 | 5.6 |
| Share of debt due within a year | Balance sheet | 4,901 | 90% | 73% | 0.62 | 13.7 |
| Inventory turns | Balance sheet | 1,477 | 67% | 47% | 0.99 | 3.2 |
| Cash runway (years of cash burn) | Balance sheet | 964 | 93% | 81% | 0.99 | 2.2 |
| Tangible equity ÷ tangible assets | Balance sheet | 601 | 95% | 85% | 1.00 | 1.7 |
| Debt ÷ equity | Balance sheet | 135 | 99% | 91% | 0.74 | 11.0 |
| Total payout yield (dividends + buybacks) | Capital use | 5,502 | 96% | 74% | 0.81 | 13.2 |
| Change in share count | Capital use | 5,502 | 91% | 70% | 0.95 | 3.8 |
| Free cash flow yield | Capital use | 4,901 | 88% | 70% | 0.91 | 5.9 |
| Share-based pay ÷ revenue | Capital use | 821 | 84% | 67% | 0.93 | 4.5 |
| Capex ÷ depreciation | Capital use | 393 | 90% | 72% | 0.86 | 8.1 |
| Capex ÷ revenue | Capital use | 91 | 84% | 56% | 0.87 | 6.3 |
| R&D ÷ revenue (not scored) | Profitability | 1,785 | 79% | 50% | 0.95 | 6.1 |
| Reinvestment rate (capex ÷ operating cash) (not scored) | Capital use | 146 | 80% | 40% | 0.86 | 8.3 |
| Dividend payout ratio (not scored) | Capital use | 130 | 68% | 52% | 0.69 | 10.6 |

### Which lines count as debt and EBIT

Each version was tried on the latest filing both have; the one closest to Sharadar is used everywhere below: **debt:all leases**, **ebit:net income**.

| Version | Debt within 1% | Debt within 10% | Due within a year, within 1% | EBIT within 1% |
|---|---|---|---|---|
| debt:core | 32% | 43% | 43% |  |
| debt:banks | 32% | 44% | 43% |  |
| debt:finance leases | 32% | 45% | 42% |  |
| debt:all leases | 51% | 63% | 61% |  |
| ebit:pretax |  |  |  | 55% |
| ebit:net income |  |  |  | 66% |

### Numbers on the same filing

Latest period both have, companies with a fresh filing in both. Gaps here are mostly definitions (which lines count as debt, how revenue is taken for banks) rather than wrong numbers.

| Field | Both have | Within 1% | Within 10% | Only one has |
|---|---|---|---|---|
| revenue | 3,538 | 82% | 89% | 567 |
| netinc | 3,994 | 95% | 97% | 131 |
| equity | 4,319 | 98% | 99% | 39 |
| assets | 4,351 | 99% | 99% | 7 |
| debt | 4,352 | 53% | 68% | 6 |
| cashneq | 4,338 | 78% | 87% | 20 |
| ebit | 4,004 | 68% | 82% | 121 |
| opinc | 3,224 | 85% | 93% | 894 |
| gp | 2,118 | 88% | 91% | 1,983 |
| ncfo | 3,970 | 98% | 99% | 140 |
| capex | 3,002 | 60% | 74% | 1,095 |
| depamor | 3,566 | 55% | 64% | 532 |
| ncfdiv | 3,958 | 95% | 96% | 152 |
| ncfcommon | 3,977 | 44% | 54% | 134 |
| sbcomp | 3,402 | 92% | 95% | 695 |
| rnd | 1,596 | 93% | 94% | 2,504 |
| inventory | 1,921 | 94% | 95% | 2,436 |
| deferredrev | 2,120 | 53% | 57% | 2,238 |
| deposits | 353 | 87% | 88% | 4,004 |
| intangibles | 2,958 | 87% | 90% | 1,399 |
| sharesbas | 4,053 | 90% | 95% | 305 |
| marketcap | 4,045 | 91% | 95% | 309 |

### By broad group (fundamentals score)

| Broad group | Listed | Sharadar | EDGAR |
|---|---|---|---|
| Consumer nondurables | 196 | 92% | 74% |
| Consumer durables | 117 | 95% | 73% |
| Manufacturing | 393 | 93% | 79% |
| Energy | 146 | 92% | 79% |
| Chemicals | 107 | 95% | 81% |
| Business equipment | 822 | 95% | 76% |
| Telecom | 91 | 88% | 68% |
| Utilities | 130 | 91% | 66% |
| Shops | 343 | 96% | 82% |
| Healthcare | 964 | 94% | 81% |
| Money | 1,350 | 88% | 74% |
| Other | 843 | 90% | 62% |

## Measured check, 2011-12-31 to 2026-06-30 (59 quarter ends)

Top fifth minus bottom fifth inside each detailed group, next-quarter return relative to the group's median, percent per quarter, as in docs/company-check.md. Same quarters, same prices and returns; only the fundamentals differ. Range: 95% bootstrap. The last column is how closely the two quarterly spread series move together.

| Item | Sharadar | Range | EDGAR | Range | Sharadar 2012-19 / 2020 on | EDGAR 2012-19 / 2020 on | Same-quarter correlation |
|---|---|---|---|---|---|---|---|
| Growth | +0.45 | -0.30 to +1.17 | +0.23 | -0.45 to +0.85 | +0.51 / +0.45 | +0.01 / +0.34 | 0.89 |
| Profitability | +1.42 | -0.20 to +2.97 | +1.18 | -0.36 to +2.69 | +1.64 / +1.34 | +1.45 / +1.03 | 0.99 |
| Balance sheet | +1.20 | +0.08 to +2.27 | +0.31 | -0.80 to +1.37 | +0.96 / +1.65 | +0.51 / +0.25 | 0.95 |
| Capital use | +1.67 | +0.32 to +2.98 | +1.58 | +0.09 to +2.99 | +1.13 / +2.49 | +1.06 / +2.40 | 0.98 |
| Earnings surprise | +0.72 | +0.31 to +1.16 | +0.69 | +0.24 to +1.15 | +0.78 / +0.64 | +0.67 / +0.70 | 0.93 |
| Owner signals | -0.58 | -1.02 to -0.13 | -0.99 | -1.43 to -0.57 | -0.38 / -0.93 | -0.64 / -1.52 | 0.89 |
| Score from fundamentals only | +1.78 | +0.38 to +3.11 | +1.32 | -0.08 to +2.68 | +1.55 / +2.23 | +1.22 / +1.65 | 0.97 |
| Company score (six factors) | +1.83 | +0.56 to +3.00 | +1.51 | +0.30 to +2.70 | +1.68 / +2.16 | +1.33 / +1.84 | 0.97 |

### Every measure

| Measure | Scored | Sharadar | Range | EDGAR | Range | Correlation |
|---|---|---|---|---|---|---|
| Revenue growth | yes | +0.34 | -0.66 to +1.30 | +0.30 | -0.60 to +1.19 | 0.94 |
| Change in revenue growth | yes | +0.08 | -0.46 to +0.61 | +0.03 | -0.52 to +0.56 | 0.74 |
| Earnings change ÷ market value | yes | +0.69 | +0.06 to +1.29 | +0.51 | -0.14 to +1.13 | 0.90 |
| Deferred revenue growth | yes | +1.78 | +0.54 to +3.09 | +1.46 | +0.36 to +2.49 | 0.63 |
| Deposit growth | yes | +0.26 | -0.71 to +1.19 | +0.24 | -0.68 to +1.12 | 0.80 |
| Tangible book per share growth | yes | +0.77 | -0.15 to +1.82 | +0.71 | -0.13 to +1.61 | 0.80 |
| Return on equity | yes | +1.02 | -0.25 to +2.25 | +0.93 | -0.39 to +2.25 | 0.99 |
| Operating margin | yes | +1.10 | -0.40 to +2.53 | +0.93 | -0.75 to +2.47 | 0.97 |
| Return on invested capital | yes | +1.26 | -0.18 to +2.67 | +1.31 | -0.13 to +2.81 | 0.96 |
| Operating margin swings (3 years) | yes | +1.25 | -0.38 to +2.75 | +1.19 | -0.42 to +2.72 | 0.98 |
| Gross margin | yes | +0.38 | -0.61 to +1.31 | +0.12 | -0.91 to +1.09 | 0.87 |
| Incremental margin | yes | +0.01 | -1.38 to +1.47 | +0.08 | -1.64 to +1.97 | 0.75 |
| EBITDA margin | yes | -0.51 | -2.91 to +1.94 | +0.33 | -2.46 to +3.44 | 0.64 |
| Return on assets | yes | -0.83 | -1.76 to +0.09 | -0.60 | -1.62 to +0.45 | 0.84 |
| Efficiency ratio (costs ÷ revenue) | yes | -0.57 | -1.60 to +0.45 | +0.09 | -0.81 to +1.04 | 0.61 |
| Net debt ÷ EBITDA | yes | +1.03 | -0.35 to +2.34 | +0.44 | -0.84 to +1.64 | 0.96 |
| Interest cover | yes | +1.07 | -0.36 to +2.44 | +0.27 | -1.01 to +1.56 | 0.94 |
| Share of debt due within a year | yes | +0.88 | +0.21 to +1.57 | -0.03 | -0.64 to +0.59 | 0.73 |
| Inventory turns | yes | +0.90 | -0.30 to +2.03 | +0.49 | -0.65 to +1.60 | 0.87 |
| Cash runway (years of cash burn) | yes | +2.57 | -0.10 to +5.11 | +2.75 | +0.05 to +5.48 | 0.98 |
| Tangible equity ÷ tangible assets | yes | -0.39 | -1.17 to +0.42 | -1.17 | -2.05 to -0.22 | 0.83 |
| Debt ÷ equity | yes | -0.51 | -1.99 to +1.00 | -0.73 | -2.32 to +0.72 | 0.76 |
| Total payout yield (dividends + buybacks) | yes | +0.80 | -0.23 to +1.78 | +0.45 | -0.66 to +1.50 | 0.95 |
| Change in share count | yes | +2.01 | +0.71 to +3.26 | +1.72 | +0.45 to +2.93 | 0.98 |
| Free cash flow yield | yes | +1.64 | +0.49 to +2.69 | +1.39 | +0.15 to +2.59 | 0.97 |
| Share-based pay ÷ revenue | yes | +0.06 | -1.77 to +1.89 | -0.50 | -2.23 to +1.20 | 0.90 |
| Capex ÷ depreciation | yes | +1.12 | -0.18 to +2.41 | +1.20 | -0.36 to +2.75 | 0.72 |
| Capex ÷ revenue | yes | +1.26 | -1.09 to +3.62 | +0.33 | -2.64 to +3.46 | 0.54 |
| R&D ÷ revenue | no | +0.19 | -1.39 to +1.83 | -0.09 | -1.60 to +1.52 | 0.90 |
| Reinvestment rate (capex ÷ operating cash) | no | -0.19 | -2.22 to +1.75 | +2.05 | -0.76 to +4.57 | 0.68 |
| Dividend payout ratio | no | -0.91 | -3.08 to +1.22 | +0.22 | -1.69 to +1.90 | -0.15 |
| Results-day move beyond peers | yes | +0.72 | +0.31 to +1.16 | +0.69 | +0.24 to +1.15 | 0.93 |
| Net insider buying, 6 months | yes | -0.86 | -1.59 to -0.15 | -1.09 | -1.80 to -0.35 | 0.81 |
| Change in institutional ownership | yes | -1.10 | -1.86 to -0.39 | -0.90 | -1.68 to -0.15 | 0.95 |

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
| 2019-12-31 | 5,057 | 95% | 81% | 1,733 | 93% | 82% |
| 2020-12-31 | 5,355 | 96% | 80% | 1,719 | 95% | 79% |
| 2021-12-31 | 6,230 | 97% | 80% | 2,068 | 97% | 82% |
| 2022-12-31 | 6,043 | 98% | 82% | 1,726 | 98% | 86% |
| 2023-12-31 | 5,646 | 98% | 81% | 1,156 | 98% | 86% |
| 2024-12-31 | 5,440 | 97% | 80% | 691 | 97% | 85% |
| 2025-12-31 | 5,464 | 98% | 80% | 305 | 95% | 82% |
| 2026-06-30 | 5,532 | 99% | 86% | 128 | 96% | 89% |

## Notes

- Market value for EDGAR rows: shares on the filing's cover page times the Sharadar `closeunadj` price on the filing date. Any price source can replace it.
- Per-company results are not saved: the repository is public and the Sharadar licence doesn't allow redistributing its data.
- The tags each field uses and how many of today's companies report them: tag_usage.csv (104 tags).
