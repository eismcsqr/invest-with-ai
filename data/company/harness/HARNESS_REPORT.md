# Company score test harness

Run: 2026-12-03. Code: scripts/score_harness.py. Plan: the Claude Doc "Company score: method test plan" (Dec 3).

Every method is scored on the same Basic panel: EDGAR fundamentals; growth, profitability and capital use; peers sized by revenue (as scripts/basic_score_check.py). Returns: next quarter, relative to the company's detailed group median. S&P 500 members: Sharadar's S&P 500 table (members on each date).

Quarter ends: 59 (2011-12-31 to 2026-06-30). Development: 47. Locked: 12 (2023-09-30 to 2026-06-30), not opened.

## Reproduction of today's result

Top fifth minus bottom fifth, percent per quarter, all quarter ends. The harness has to match the published Basic check before any method is compared.

| Universe | Published | Harness | Quarters | Reproduced |
|---|---|---|---|---|
| All US filers | +1.37 | +1.37 | 59 | Yes |
| S&P 500 | +0.12 | +0.12 | 59 | Yes |

Point in time: 0 filing dates after a scoring date across all quarters (must be 0).

## Development quarters (2011-12-31 to 2023-06-30)

Rank correlation: Spearman of score with relative return, each quarter, averaged. Spread: top fifth minus bottom fifth (inside each detailed group for all filers; of members for the S&P 500), percent per quarter. Ranges are 95% bootstrap over quarters.

### All US filers

| Method | Rank correlation | Range | 2012-19 / 2020 on | Spread | Quarters |
|---|---|---|---|---|---|
| Today's Basic score | +0.045 | +0.023 to +0.067 | +0.044 / +0.051 | +1.01 | 47 |
| Capital use alone | +0.050 | +0.032 to +0.071 | +0.041 / +0.077 | +1.65 | 47 |
| No signal (random scores) | -0.002 | -0.007 to +0.004 | +0.000 / -0.003 | -0.22 | 47 |

Bands, lowest to highest fifth (average relative return, percent per quarter):

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +0.11 | +0.99 | +1.04 | +1.36 | +1.11 |
| Capital use alone | -0.14 | +1.06 | +0.87 | +1.34 | +1.50 |
| No signal (random scores) | +1.11 | +0.90 | +0.81 | +0.87 | +0.89 |

### S&P 500

| Method | Rank correlation | Range | 2012-19 / 2020 on | Spread | Quarters |
|---|---|---|---|---|---|
| Today's Basic score | +0.010 | -0.018 to +0.037 | +0.014 / -0.001 | +0.03 | 47 |
| Capital use alone | +0.024 | +0.003 to +0.045 | +0.006 / +0.068 | +0.55 | 47 |
| No signal (random scores) | +0.002 | -0.014 to +0.018 | -0.000 / +0.010 | +0.06 | 47 |

Bands, lowest to highest fifth (average relative return, percent per quarter):

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +1.46 | +1.08 | +1.18 | +1.21 | +1.50 |
| Capital use alone | +1.04 | +0.94 | +1.57 | +1.36 | +1.59 |
| No signal (random scores) | +1.26 | +1.23 | +1.64 | +1.07 | +1.32 |

### Stability, coverage and agreement

| Method | Score vs a quarter earlier | Changing band per quarter | S&P 500 tested and scored | Agreement with today's score | Same band |
|---|---|---|---|---|---|
| Today's Basic score | +0.780 | 46% | 83% | +1.000 | 100% |
| Capital use alone | +0.845 | 36% | 82% | +0.603 | 36% |
| No signal (random scores) | -0.001 | 80% | 83% | -0.004 | 20% |

### Paired with today's score

Each quarter, method minus today's score on the same companies and returns. False-discovery check: Benjamini-Hochberg at 10% across every method and universe tried.

| Method | Universe | Rank correlation gain | Range | Spread gain | Passes check |
|---|---|---|---|---|---|
| Capital use alone | All US filers | +0.006 | -0.009 to +0.021 | +0.64 | No |
| Capital use alone | S&P 500 | +0.014 | -0.018 to +0.045 | +0.52 | No |
| No signal (random scores) | All US filers | -0.046 | -0.068 to -0.024 | -1.23 | No |
| No signal (random scores) | S&P 500 | -0.008 | -0.041 to +0.024 | +0.03 | No |

### Delisting stress

Every company that stopped trading during the quarter gets -30% in place of the return to its last close. The order of methods should not change.

| Method | Rank correlation (all) | Stressed | Spread (all) | Stressed |
|---|---|---|---|---|
| Today's Basic score | +0.045 | +0.050 | +1.01 | +1.24 |
| Capital use alone | +0.050 | +0.053 | +1.65 | +1.78 |
| No signal (random scores) | -0.002 | -0.003 | -0.22 | -0.29 |

Order unchanged under stress: yes.

## Test budget

Candidate configurations tried in development: 0 of 10. Baselines don't count. Every run is in test_log.csv.

## Notes

- Walk-forward: a method scoring a quarter sees that quarter's ranks, never its returns, and returns only from quarters 2 or more back. Fitted methods are not scored in the first 20 quarters.
- Companies that stop trading keep the return to their last close (the stress run above tests that choice). Industry groups are today's, not as they were.
- Per-company scores and returns stay on the runner; only these summaries are committed.
- EDGAR facts: bulk file (companyfacts.zip). Debt and EBIT versions: debt:all leases, ebit:net income.
