# Company score test harness

Run: 2026-12-22. Code: scripts/score_harness.py. Plan: the Claude Doc "Company score: method test plan" (Dec 3).

Every method is scored on the same Basic panel: EDGAR fundamentals; growth, profitability and capital use; peers sized by revenue (as scripts/basic_score_check.py). Returns: next quarter, relative to the company's detailed group median. S&P 500 members: Sharadar's S&P 500 table (members on each date).

Quarter ends: 59 (2011-12-31 to 2026-06-30). Development: 47. Locked: 12 (2023-09-30 to 2026-06-30), not opened.

## Reproduction of today's result

Top fifth minus bottom fifth, percent per quarter, all quarter ends. The harness has to match the published Basic check before any method is compared.

| Universe | Published | Harness | Quarters | Reproduced |
|---|---|---|---|---|
| All US filers | +1.37 | +1.36 | 59 | Yes |
| S&P 500 | +0.12 | +0.04 | 59 | **No** |

Point in time: 0 filing dates after a scoring date across all quarters (must be 0).

## Development quarters (2011-12-31 to 2023-06-30)

Rank correlation: Spearman of score with relative return, each quarter, averaged. Spread: top fifth minus bottom fifth (inside each detailed group for all filers; of members for the S&P 500), percent per quarter. Ranges are 95% bootstrap over quarters.

### All US filers

| Method | Rank correlation | Range | 2012-19 / 2020 on | Spread | Quarters |
|---|---|---|---|---|---|
| Today's Basic score | +0.045 | +0.022 to +0.067 | +0.044 / +0.049 | +1.01 | 47 |
| Capital use alone | +0.051 | +0.032 to +0.071 | +0.041 / +0.077 | +1.69 | 47 |
| No signal (random scores) | -0.001 | -0.007 to +0.004 | +0.001 / -0.005 | -0.21 | 47 |

Bands, lowest to highest fifth (average relative return, percent per quarter):

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +0.10 | +0.94 | +1.10 | +1.36 | +1.11 |
| Capital use alone | -0.17 | +1.01 | +0.92 | +1.33 | +1.52 |
| No signal (random scores) | +0.92 | +0.96 | +0.83 | +1.19 | +0.71 |

### S&P 500

| Method | Rank correlation | Range | 2012-19 / 2020 on | Spread | Quarters |
|---|---|---|---|---|---|
| Today's Basic score | +0.007 | -0.021 to +0.035 | +0.014 / -0.009 | -0.08 | 47 |
| Capital use alone | +0.024 | +0.004 to +0.045 | +0.007 / +0.067 | +0.56 | 47 |
| No signal (random scores) | -0.006 | -0.023 to +0.010 | -0.004 / -0.008 | -0.32 | 47 |

Bands, lowest to highest fifth (average relative return, percent per quarter):

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +1.52 | +1.19 | +1.26 | +1.10 | +1.44 |
| Capital use alone | +1.01 | +1.04 | +1.51 | +1.44 | +1.57 |
| No signal (random scores) | +1.40 | +1.31 | +1.30 | +1.50 | +1.08 |

### Stability, coverage and agreement

| Method | Score vs a quarter earlier | Changing band per quarter | S&P 500 tested and scored | Agreement with today's score | Same band |
|---|---|---|---|---|---|
| Today's Basic score | +0.787 | 45% | 85% | +1.000 | 100% |
| Capital use alone | +0.849 | 36% | 85% | +0.596 | 36% |
| No signal (random scores) | +0.003 | 80% | 85% | +0.006 | 20% |

### Paired with today's score

Each quarter, method minus today's score on the same companies and returns. False-discovery check: Benjamini-Hochberg at 10% across every method and universe tried.

| Method | Universe | Rank correlation gain | Range | Spread gain | Passes check |
|---|---|---|---|---|---|
| Capital use alone | All US filers | +0.006 | -0.008 to +0.022 | +0.68 | No |
| Capital use alone | S&P 500 | +0.017 | -0.015 to +0.048 | +0.65 | No |
| No signal (random scores) | All US filers | -0.046 | -0.070 to -0.023 | -1.23 | No |
| No signal (random scores) | S&P 500 | -0.014 | -0.048 to +0.021 | -0.24 | No |

### Delisting stress

Every company that stopped trading during the quarter gets -30% in place of the return to its last close. The order of methods should not change.

| Method | Rank correlation (all) | Stressed | Spread (all) | Stressed |
|---|---|---|---|---|
| Today's Basic score | +0.045 | +0.050 | +1.01 | +1.29 |
| Capital use alone | +0.051 | +0.053 | +1.69 | +1.82 |
| No signal (random scores) | -0.001 | -0.001 | -0.21 | -0.17 |

Order unchanged under stress: yes.

## Test budget

Candidate configurations tried in development: 0 of 10. Baselines don't count. Every run is in test_log.csv.

## Notes

- Walk-forward: a method scoring a quarter sees that quarter's ranks, never its returns, and returns only from quarters 2 or more back. Fitted methods are not scored in the first 20 quarters.
- Companies that stop trading keep the return to their last close (the stress run above tests that choice). Industry groups are today's, not as they were.
- Per-company scores and returns stay on the runner; only these summaries are committed.
- EDGAR facts: bulk file (companyfacts.zip). Debt and EBIT versions: debt:all leases, ebit:net income.
