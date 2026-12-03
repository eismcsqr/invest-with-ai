# Basic company score without prices

Run: 2026-12-03. 59 quarter ends, 2011-12-31 to 2026-06-30. Code: scripts/basic_score_check.py.

**Basic score:** EDGAR fundamentals; growth, profitability and capital use only; no market value, earnings surprise, owner signals or balance sheet; free cash flow ÷ revenue in place of free cash flow yield; peers sized by revenue. **Full score:** today's score on Sharadar with every input.

S&P 500 members: Sharadar's S&P 500 table (members on each date). Debt and EBIT versions on EDGAR: debt:all leases, ebit:net income.

Spread: top fifth minus bottom fifth, next-quarter return relative to the company's detailed group median, percent per quarter, 95% bootstrap range, and the share of quarters it was positive. All US: fifths inside each detailed group. S&P 500: fifths of the members by score (ranked against all US peers).

Latest quarter tested (2026-06-30): 503 S&P 500 members; Basic score for 496 of them and 4,435 companies in all; full score for 498 and 5,342.

## All US filers

| | Spread | Range | Quarters positive | 2012-19 / 2020 on |
|---|---|---|---|---|
| Full score (Sharadar, all inputs) | +1.83 | +0.56 to +3.00 | 78% | +1.68 / +2.16 |
| Basic score on Sharadar fundamentals | +2.02 | +0.69 to +3.30 | 75% | +2.02 / +2.24 |
| Basic score on EDGAR (what Basic would ship) | +1.37 | +0.14 to +2.58 | 66% | +1.25 / +1.63 |

Same-quarter correlation of full and Basic (EDGAR) score spreads: 0.91.

Basic factors and measures on EDGAR:

| Item | Spread | Range | Quarters positive |
|---|---|---|---|
| Growth | +0.38 | -0.37 to +1.08 | 64% |
| Profitability | +0.91 | -0.60 to +2.42 | 61% |
| Capital use | +1.71 | +0.39 to +2.96 | 66% |
| Revenue growth | +0.45 | -0.48 to +1.31 | 59% |
| Change in revenue growth | +0.45 | -0.13 to +1.06 | 60% |
| Deferred revenue growth | +0.93 | -0.26 to +2.16 | 61% |
| Deposit growth | +0.09 | -0.93 to +0.99 | 54% |
| Tangible book per share growth | +0.77 | -0.09 to +1.67 | 53% |
| Return on equity | +0.54 | -0.78 to +1.88 | 61% |
| Operating margin | +0.92 | -0.72 to +2.51 | 61% |
| Return on invested capital | +0.93 | -0.63 to +2.42 | 63% |
| Operating margin swings (3 years) | +0.89 | -0.69 to +2.44 | 61% |
| Gross margin | +0.33 | -0.74 to +1.34 | 64% |
| Incremental margin | +1.28 | -0.61 to +3.18 | 54% |
| EBITDA margin | -1.67 | -4.86 to +1.37 | 46% |
| Return on assets | -1.03 | -2.13 to +0.04 | 44% |
| Efficiency ratio (costs ÷ revenue) | +0.09 | -0.82 to +1.05 | 47% |
| Change in share count | +1.64 | +0.42 to +2.71 | 66% |
| Share-based pay ÷ revenue | -0.62 | -2.23 to +1.02 | 44% |
| Capex ÷ depreciation | +1.88 | +0.42 to +3.47 | 64% |
| Capex ÷ revenue | -0.48 | -3.55 to +2.79 | 48% |
| Free cash flow ÷ revenue | +1.46 | +0.22 to +2.62 | 64% |

## S&P 500

| | Spread | Range | Quarters positive | 2012-19 / 2020 on |
|---|---|---|---|---|
| Full score (Sharadar, all inputs) | +0.52 | -0.42 to +1.46 | 61% | +0.58 / +0.51 |
| Basic score on Sharadar fundamentals | +0.29 | -0.71 to +1.24 | 63% | +0.38 / +0.15 |
| Basic score on EDGAR (what Basic would ship) | +0.12 | -0.67 to +0.91 | 56% | +0.10 / +0.14 |

Same-quarter correlation of full and Basic (EDGAR) score spreads: 0.79.

Basic factors and measures on EDGAR:

| Item | Spread | Range | Quarters positive |
|---|---|---|---|
| Growth | +0.03 | -0.81 to +0.93 | 53% |
| Profitability | +0.21 | -0.85 to +1.18 | 59% |
| Capital use | +0.17 | -0.68 to +0.93 | 53% |
| Revenue growth | -0.12 | -1.17 to +0.97 | 44% |
| Change in revenue growth | -0.10 | -0.74 to +0.52 | 53% |
| Return on equity | +0.25 | -0.61 to +1.07 | 56% |
| Operating margin | -0.37 | -1.24 to +0.50 | 42% |
| Return on invested capital | +0.13 | -0.62 to +0.91 | 49% |
| Operating margin swings (3 years) | +0.01 | -1.15 to +1.07 | 53% |
| Gross margin | +2.25 | +0.97 to +4.11 | 100% |
| Change in share count | +0.70 | -0.16 to +1.48 | 64% |
| Free cash flow ÷ revenue | +0.46 | -0.34 to +1.20 | 61% |

## Notes

- The S&P 500 view uses about 100 companies per fifth, so its ranges are wider.
- Prices are used here only to measure next-quarter returns; Basic itself needs no price to compute the score.
- EDGAR facts: bulk file (companyfacts.zip).
