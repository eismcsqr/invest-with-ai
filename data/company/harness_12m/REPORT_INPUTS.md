# 12-month stock score test, round two: valuation and Business outlook

Run: 2026-12-17. Code: scripts/score_inputs.py. Question: do valuation and Business outlook, added as sub-scores, make the 0 to 100 score line up better with later 12-month returns than round one's three sub-scores?

Development: 47 quarter ends, 2011-12-31 to 2023-06-30. Same outcome, universes, ranges and walk-forward rules as round one (REPORT_12M.md). MVP list: 82 tickers (today's list, so survivor bias).

## Coverage of the new sub-scores (tech groups, development average)

| Sub-score | Share of tech companies with it |
|---|---|
| Valuation | 97% |
| Business outlook | 72% |
| Booked sales ahead reported | 11% |
| Days of inventory used instead | 38% |

## Development quarters

### All US filers

| Method | Rank correlation | Range | Top fifth minus bottom | Stability |
|---|---|---|---|---|
| Today's Basic score | +0.063 | +0.026 to +0.095 | +1.8% | +0.787 |
| Round one: three sub-scores, equal weight | +0.067 | +0.029 to +0.100 | +2.1% | +0.829 |
| Five sub-scores, equal weight | +0.068 | +0.034 to +0.102 | +3.4% | +0.774 |
| Ridge on the five sub-scores | -0.002 | -0.040 to +0.023 | -5.0% | +0.786 |
| Valuation alone (diagnostic) | +0.054 | +0.003 to +0.099 | +4.2% | +0.888 |
| Business outlook alone (diagnostic) | +0.010 | -0.003 to +0.023 | +1.2% | +0.478 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +2.3% | +4.3% | +5.0% | +4.6% | +4.1% |
| Round one: three sub-scores, equal weight | +2.3% | +4.3% | +4.8% | +4.8% | +4.4% |
| Five sub-scores, equal weight | +1.5% | +4.2% | +4.8% | +5.2% | +4.9% |
| Ridge on the five sub-scores | +7.6% | +6.9% | +5.0% | +4.1% | +2.6% |
| Valuation alone (diagnostic) | +1.4% | +3.5% | +4.5% | +5.3% | +5.6% |
| Business outlook alone (diagnostic) | +3.1% | +4.9% | +4.5% | +5.4% | +4.3% |

### Tech groups

| Method | Rank correlation | Range | Top fifth minus bottom | Stability |
|---|---|---|---|---|
| Today's Basic score | +0.062 | +0.016 to +0.099 | +1.3% | +0.810 |
| Round one: three sub-scores, equal weight | +0.070 | +0.019 to +0.113 | +2.3% | +0.873 |
| Five sub-scores, equal weight | +0.062 | +0.010 to +0.113 | +2.6% | +0.829 |
| Ridge on the five sub-scores | -0.044 | -0.093 to +0.002 | -10.3% | +0.828 |
| Valuation alone (diagnostic) | +0.036 | -0.035 to +0.110 | +1.6% | +0.925 |
| Business outlook alone (diagnostic) | +0.013 | -0.008 to +0.028 | +2.7% | +0.537 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +3.4% | +4.9% | +6.3% | +5.9% | +4.7% |
| Round one: three sub-scores, equal weight | +2.7% | +6.5% | +6.0% | +5.7% | +5.0% |
| Five sub-scores, equal weight | +2.6% | +6.3% | +5.3% | +6.2% | +5.2% |
| Ridge on the five sub-scores | +10.5% | +9.0% | +5.7% | +5.4% | +0.1% |
| Valuation alone (diagnostic) | +2.7% | +5.7% | +6.3% | +5.7% | +4.3% |
| Business outlook alone (diagnostic) | +3.1% | +6.8% | +5.4% | +6.0% | +5.8% |

### MVP list (81)

| Method | Rank correlation | Range | Top fifth minus bottom | Stability |
|---|---|---|---|---|
| Today's Basic score | -0.062 | -0.133 to +0.011 | -9.3% | +0.741 |
| Round one: three sub-scores, equal weight | -0.070 | -0.139 to +0.002 | -10.9% | +0.836 |
| Five sub-scores, equal weight | -0.090 | -0.159 to -0.006 | -14.1% | +0.765 |
| Ridge on the five sub-scores | -0.135 | -0.236 to -0.031 | -13.3% | +0.827 |
| Valuation alone (diagnostic) | -0.106 | -0.196 to -0.025 | -12.8% | +0.925 |
| Business outlook alone (diagnostic) | -0.022 | -0.072 to +0.030 | -2.9% | +0.544 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +21.7% | +14.8% | +14.2% | +13.1% | +12.3% |
| Round one: three sub-scores, equal weight | +22.8% | +15.0% | +14.0% | +12.5% | +11.9% |
| Five sub-scores, equal weight | +22.8% | +13.5% | +15.3% | +15.0% | +8.7% |
| Ridge on the five sub-scores | +25.7% | +19.1% | +17.1% | +13.0% | +12.4% |
| Valuation alone (diagnostic) | +22.6% | +15.8% | +14.6% | +11.9% | +9.7% |
| Business outlook alone (diagnostic) | +17.4% | +12.6% | +12.5% | +13.1% | +14.6% |

### S&P 500 members

| Method | Rank correlation | Range | Top fifth minus bottom | Stability |
|---|---|---|---|---|
| Today's Basic score | +0.023 | -0.016 to +0.061 | +0.5% | +0.760 |
| Round one: three sub-scores, equal weight | +0.027 | -0.014 to +0.065 | +0.9% | +0.821 |
| Five sub-scores, equal weight | +0.022 | -0.009 to +0.054 | +0.3% | +0.738 |
| Ridge on the five sub-scores | -0.025 | -0.084 to +0.012 | -3.1% | +0.803 |
| Valuation alone (diagnostic) | +0.027 | -0.049 to +0.090 | +2.5% | +0.904 |
| Business outlook alone (diagnostic) | -0.007 | -0.040 to +0.023 | -0.8% | +0.488 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +4.4% | +4.7% | +4.5% | +5.6% | +4.9% |
| Round one: three sub-scores, equal weight | +4.5% | +4.8% | +4.4% | +5.3% | +5.4% |
| Five sub-scores, equal weight | +4.5% | +4.4% | +5.0% | +5.5% | +4.8% |
| Ridge on the five sub-scores | +6.9% | +5.4% | +6.4% | +7.0% | +3.7% |
| Valuation alone (diagnostic) | +3.1% | +4.8% | +5.5% | +5.1% | +5.6% |
| Business outlook alone (diagnostic) | +5.3% | +5.4% | +4.5% | +4.7% | +4.5% |

## Gains (development)

Rank correlation gain each quarter, same companies. False-discovery check: Benjamini-Hochberg at 10% across both candidates and every universe.

| Method | Universe | Gain over round one | Range | Passes | Gain over today's score | Passes |
|---|---|---|---|---|---|---|
| Five sub-scores, equal weight | All US filers | +0.001 | -0.016 to +0.017 | No | +0.005 | No |
| Five sub-scores, equal weight | Tech groups | -0.008 | -0.030 to +0.017 | No | -0.000 | No |
| Five sub-scores, equal weight | MVP list (81) | -0.019 | -0.051 to +0.018 | No | -0.028 | No |
| Five sub-scores, equal weight | S&P 500 members | -0.005 | -0.039 to +0.024 | No | -0.001 | No |
| Ridge on the five sub-scores | All US filers | -0.086 | -0.118 to -0.047 | No | -0.081 | No |
| Ridge on the five sub-scores | Tech groups | -0.125 | -0.172 to -0.064 | No | -0.114 | No |
| Ridge on the five sub-scores | MVP list (81) | -0.113 | -0.176 to -0.046 | No | -0.134 | No |
| Ridge on the five sub-scores | S&P 500 members | -0.095 | -0.155 to -0.041 | No | -0.092 | No |

## Locked quarters

Finalist, fixed in advance as the round-two candidate with the better development tech rank correlation: **Five sub-scores, equal weight**.

Opened once: 9 quarter ends, 2023-09-30 to 2025-09-30.

| Method | Universe | Rank correlation | Range | Top fifth minus bottom |
|---|---|---|---|---|
| Today's Basic score | All US filers | +0.115 | +0.059 to +0.172 | +8.3% |
| Today's Basic score | Tech groups | +0.107 | +0.049 to +0.170 | +13.4% |
| Today's Basic score | MVP list (81) | +0.057 | +0.016 to +0.152 | +8.1% |
| Today's Basic score | S&P 500 members | +0.057 | -0.016 to +0.137 | +2.9% |
| Round one: three sub-scores, equal weight | All US filers | +0.112 | +0.053 to +0.172 | +7.9% |
| Round one: three sub-scores, equal weight | Tech groups | +0.103 | +0.033 to +0.174 | +10.3% |
| Round one: three sub-scores, equal weight | MVP list (81) | +0.021 | -0.058 to +0.155 | -7.5% |
| Round one: three sub-scores, equal weight | S&P 500 members | +0.041 | -0.047 to +0.135 | +1.7% |
| Five sub-scores, equal weight | All US filers | +0.115 | +0.067 to +0.159 | +7.2% |
| Five sub-scores, equal weight | Tech groups | +0.092 | +0.027 to +0.152 | +5.7% |
| Five sub-scores, equal weight | MVP list (81) | -0.004 | -0.021 to +0.082 | -5.3% |
| Five sub-scores, equal weight | S&P 500 members | +0.048 | -0.001 to +0.091 | +2.5% |

Locked gain over round one in tech: -0.012 (-0.040 to -0.001).

Pass rule (locked tech rank correlation above zero across its range, and a development gain over round one in tech that passes the false-discovery check): **does not pass**.

## Notes

- Valuation uses market value on the scoring date (shares from the latest filing times the runner's licensed price); EDGAR supplies earnings, cash flow, sales, debt and cash.
- Business outlook follows the stock page's definition. Days of inventory use trailing 12-month cost of sales, where the page uses the latest quarter.
- Diagnostics are reported for reading only; they can't be the finalist and don't count as tries.
- Candidate tries used so far, both rounds: 5 of 10.
- Per-company values stay on the runner; only these summaries are committed.
