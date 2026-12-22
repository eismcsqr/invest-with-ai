# 12-month stock score test, round three: the full design with fitted weights (try 8)

Run: 2026-12-22. Code: scripts/score_signals.py (stage full). Question: does the full design with fitted weights, added to the Product and strategy half, make the two-half score line up better with later 12-month returns?

Development: 47 quarter ends, 2011-12-31 to 2023-06-30. Measures ranked within the eight tech peer groups. Outcome: 12-month return minus the median of all tech filers on the same date. The 81 as they were: S&P 500 members on each date in the eight groups (Sharadar's S&P 500 table (members on each date); Nasdaq-100-only members left out).

## Coverage (eight tech groups, development average)

| Sub-score | Share of tech filers with it |
|---|---|
| Valuation | 97% |
| Business outlook | 72% |
| R&D | 78% |
| New products | 0% |

## Development quarters

### Eight tech groups

| Method | Rank correlation | Range | Top fifth minus bottom |
|---|---|---|---|
| Today's Basic score | +0.058 | +0.006 to +0.097 | +1.4% |
| Round one: three sub-scores | +0.065 | +0.009 to +0.113 | +1.0% |
| Round two: five sub-scores | +0.064 | +0.008 to +0.119 | +2.2% |
| Two halves, Business outlook only | +0.043 | -0.003 to +0.088 | +1.7% |
| Two halves with R&D | +0.061 | +0.019 to +0.104 | +3.6% |
| Two halves, Financials weight fitted by the test | +0.067 | +0.015 to +0.117 | +2.8% |

Returns by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +3.6% | +5.3% | +6.8% | +6.0% | +4.9% |
| Round one: three sub-scores | +4.3% | +5.7% | +6.1% | +5.9% | +5.3% |
| Round two: five sub-scores | +3.5% | +5.8% | +5.6% | +6.2% | +5.7% |
| Two halves, Business outlook only | +3.9% | +6.1% | +5.5% | +5.5% | +5.6% |
| Two halves with R&D | +3.1% | +5.0% | +5.2% | +6.6% | +6.7% |
| Two halves, Financials weight fitted by the test | +3.6% | +4.5% | +5.8% | +6.2% | +6.4% |

### The 81 as they were

| Method | Rank correlation | Range | Top fifth minus bottom |
|---|---|---|---|
| Today's Basic score | -0.002 | -0.053 to +0.054 | -3.7% |
| Round one: three sub-scores | -0.007 | -0.068 to +0.058 | -2.8% |
| Round two: five sub-scores | -0.009 | -0.060 to +0.052 | -2.7% |
| Two halves, Business outlook only | -0.009 | -0.051 to +0.043 | -1.9% |
| Two halves with R&D | +0.020 | -0.022 to +0.069 | +0.2% |
| Two halves, Financials weight fitted by the test | +0.021 | -0.023 to +0.071 | -0.6% |

Returns by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +9.7% | +6.3% | +6.0% | +7.8% | +6.0% |
| Round one: three sub-scores | +9.7% | +7.2% | +6.8% | +6.2% | +6.9% |
| Round two: five sub-scores | +9.8% | +6.3% | +7.4% | +6.0% | +7.1% |
| Two halves, Business outlook only | +8.8% | +6.4% | +9.1% | +5.2% | +6.8% |
| Two halves with R&D | +7.8% | +7.3% | +6.1% | +7.2% | +8.0% |
| Two halves, Financials weight fitted by the test | +8.2% | +7.2% | +5.3% | +8.1% | +7.6% |

### Today's MVP list

| Method | Rank correlation | Range | Top fifth minus bottom |
|---|---|---|---|
| Today's Basic score | -0.053 | -0.113 to +0.006 | -9.4% |
| Round one: three sub-scores | -0.072 | -0.142 to -0.000 | -10.1% |
| Round two: five sub-scores | -0.065 | -0.123 to +0.011 | -10.6% |
| Two halves, Business outlook only | -0.042 | -0.098 to +0.025 | -8.5% |
| Two halves with R&D | -0.002 | -0.058 to +0.057 | -3.1% |
| Two halves, Financials weight fitted by the test | -0.020 | -0.080 to +0.045 | -5.7% |

Returns by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +21.8% | +14.9% | +10.9% | +12.6% | +12.5% |
| Round one: three sub-scores | +22.4% | +14.6% | +12.3% | +10.8% | +12.2% |
| Round two: five sub-scores | +21.7% | +13.1% | +12.9% | +12.5% | +11.1% |
| Two halves, Business outlook only | +20.7% | +13.4% | +13.0% | +13.5% | +12.1% |
| Two halves with R&D | +19.0% | +14.8% | +11.0% | +11.9% | +15.9% |
| Two halves, Financials weight fitted by the test | +20.1% | +14.5% | +10.8% | +12.7% | +14.4% |

### Against the eight-group median instead

| Method | Eight tech groups | The 81 as they were |
|---|---|---|
| Today's Basic score | +0.058 | -0.013 |
| Round one: three sub-scores | +0.065 | -0.011 |
| Round two: five sub-scores | +0.064 | -0.018 |
| Two halves, Business outlook only | +0.044 | -0.023 |
| Two halves with R&D | +0.061 | +0.011 |
| Two halves, Financials weight fitted by the test | +0.068 | +0.011 |

## Gains (development)

Rank correlation gain each quarter on the same companies.

| Gain | Universe | Mean | Range | Passes false-discovery check |
|---|---|---|---|---|
| Over round one | Eight tech groups | +0.003 | -0.018 to +0.026 | No |
| Over round one | The 81 as they were | +0.029 | -0.024 to +0.085 | No |
| Over the same design at 50/50 | Eight tech groups | +0.006 | -0.007 to +0.016 | – |
| Over the same design at 50/50 | The 81 as they were | +0.001 | -0.015 to +0.016 | – |

Financials weight fitted each quarter from earlier quarters: 0.42 to 0.66 in development, last 0.64; 0.64 to 0.64 in the locked quarters. The Product and strategy half gets the rest.

## Locked quarters

Opened once: 9 quarter ends, 2023-09-30 to 2025-09-30.

| Method | Universe | Rank correlation | Range | Top fifth minus bottom |
|---|---|---|---|---|
| Today's Basic score | Eight tech groups | +0.086 | +0.047 to +0.128 | +7.3% |
| Today's Basic score | The 81 as they were | +0.038 | +0.010 to +0.089 | +12.1% |
| Today's Basic score | Today's MVP list | -0.026 | -0.049 to +0.061 | -10.8% |
| Round one: three sub-scores | Eight tech groups | +0.091 | +0.042 to +0.142 | +7.3% |
| Round one: three sub-scores | The 81 as they were | +0.031 | -0.046 to +0.116 | +10.3% |
| Round one: three sub-scores | Today's MVP list | -0.072 | -0.111 to +0.025 | -22.7% |
| Two halves with R&D | Eight tech groups | +0.054 | +0.008 to +0.072 | +6.8% |
| Two halves with R&D | The 81 as they were | -0.013 | -0.031 to +0.006 | +3.3% |
| Two halves with R&D | Today's MVP list | -0.103 | -0.133 to -0.047 | -20.3% |
| Two halves, Financials weight fitted by the test | Eight tech groups | +0.071 | +0.020 to +0.105 | +5.9% |
| Two halves, Financials weight fitted by the test | The 81 as they were | -0.002 | -0.036 to +0.038 | +0.4% |
| Two halves, Financials weight fitted by the test | Today's MVP list | -0.123 | -0.137 to -0.071 | -21.1% |

Pass rule (locked rank correlation above zero across its range for the eight tech groups and for the 81 as they were, and a development gain over round one for the eight tech groups that passes the false-discovery check): **does not pass**.

## Notes

- Diagnostics and baselines don't count as tries; only the candidate does.
- Candidate tries used so far, all rounds: 8 of 10.
- Per-company values stay on the runner; only these summaries are committed.
