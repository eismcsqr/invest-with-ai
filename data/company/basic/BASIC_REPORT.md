# Basic company score without prices

Run: 2026-12-23. 59 quarter ends, 2011-12-31 to 2026-06-30. Code: scripts/basic_score_check.py.

**Basic score:** EDGAR fundamentals; growth, profitability and capital use only; no market value, earnings surprise, owner signals or balance sheet; free cash flow ÷ revenue in place of free cash flow yield; peers sized by revenue. **Full score:** today's score on Sharadar with every input.

S&P 500 members: Sharadar's S&P 500 table (members on each date). Debt and EBIT versions on EDGAR: debt:all leases, ebit:net income.

Spread: top fifth minus bottom fifth, next-quarter return relative to the company's detailed group median, percent per quarter, 95% bootstrap range, and the share of quarters it was positive. All US: fifths inside each detailed group. S&P 500: fifths of the members by score (ranked against all US peers).

Latest quarter tested (2026-06-30): 503 S&P 500 members; Basic score for 496 of them and 4,438 companies in all; full score for 498 and 5,344.

## All US filers

| | Spread | Range | Quarters positive | 2012-19 / 2020 on |
|---|---|---|---|---|
| Full score (Sharadar, all inputs) | +1.83 | +0.55 to +2.99 | 76% | +1.67 / +2.16 |
| Basic score on Sharadar fundamentals | +2.00 | +0.66 to +3.27 | 75% | +2.00 / +2.21 |
| Basic score on EDGAR (what Basic would ship) | +1.36 | +0.10 to +2.61 | 64% | +1.27 / +1.56 |

Same-quarter correlation of full and Basic (EDGAR) score spreads: 0.92.

Basic factors and measures on EDGAR:

| Item | Spread | Range | Quarters positive |
|---|---|---|---|
| Growth | +0.35 | -0.41 to +1.06 | 61% |
| Profitability | +0.95 | -0.57 to +2.46 | 58% |
| Capital use | +1.75 | +0.42 to +3.00 | 66% |
| Revenue growth | +0.50 | -0.44 to +1.37 | 61% |
| Change in revenue growth | +0.36 | -0.22 to +0.98 | 60% |
| Deferred revenue growth | +1.07 | -0.11 to +2.29 | 66% |
| Deposit growth | +0.10 | -0.92 to +1.00 | 53% |
| Tangible book per share growth | +0.77 | -0.08 to +1.68 | 49% |
| Return on equity | +0.58 | -0.72 to +1.92 | 59% |
| Operating margin | +0.98 | -0.66 to +2.57 | 61% |
| Return on invested capital | +1.03 | -0.49 to +2.51 | 63% |
| Operating margin swings (3 years) | +0.91 | -0.67 to +2.44 | 61% |
| Gross margin | +0.35 | -0.69 to +1.34 | 63% |
| Incremental margin | +1.18 | -0.65 to +3.00 | 52% |
| EBITDA margin | -1.84 | -4.75 to +1.27 | 40% |
| Return on assets | -1.03 | -2.14 to +0.05 | 44% |
| Efficiency ratio (costs ÷ revenue) | +0.11 | -0.77 to +1.05 | 44% |
| Change in share count | +1.63 | +0.38 to +2.74 | 66% |
| Share-based pay ÷ revenue | -0.57 | -2.09 to +1.00 | 37% |
| Capex ÷ depreciation | +1.37 | +0.02 to +2.74 | 58% |
| Capex ÷ revenue | +0.26 | -3.01 to +3.51 | 53% |
| Free cash flow ÷ revenue | +1.40 | +0.14 to +2.56 | 64% |

## S&P 500

| | Spread | Range | Quarters positive | 2012-19 / 2020 on |
|---|---|---|---|---|
| Full score (Sharadar, all inputs) | +0.52 | -0.42 to +1.46 | 61% | +0.57 / +0.51 |
| Basic score on Sharadar fundamentals | +0.30 | -0.69 to +1.25 | 63% | +0.39 / +0.16 |
| Basic score on EDGAR (what Basic would ship) | +0.04 | -0.78 to +0.82 | 56% | +0.06 / +0.01 |

Same-quarter correlation of full and Basic (EDGAR) score spreads: 0.81.

Basic factors and measures on EDGAR:

| Item | Spread | Range | Quarters positive |
|---|---|---|---|
| Growth | -0.26 | -1.14 to +0.62 | 51% |
| Profitability | +0.23 | -0.84 to +1.19 | 61% |
| Capital use | +0.19 | -0.70 to +0.95 | 51% |
| Revenue growth | -0.32 | -1.37 to +0.75 | 42% |
| Change in revenue growth | -0.40 | -1.16 to +0.31 | 52% |
| Return on equity | +0.33 | -0.51 to +1.16 | 59% |
| Operating margin | -0.27 | -1.13 to +0.56 | 46% |
| Return on invested capital | +0.05 | -0.72 to +0.82 | 51% |
| Operating margin swings (3 years) | +0.06 | -1.13 to +1.18 | 54% |
| Gross margin | +0.19 | -4.54 to +3.61 | 57% |
| Change in share count | +0.75 | -0.09 to +1.53 | 61% |
| Free cash flow ÷ revenue | +0.29 | -0.47 to +0.99 | 53% |

## Notes

- The S&P 500 view uses about 100 companies per fifth, so its ranges are wider.
- Prices are used here only to measure next-quarter returns; Basic itself needs no price to compute the score.
- EDGAR facts: bulk file (companyfacts.zip).
