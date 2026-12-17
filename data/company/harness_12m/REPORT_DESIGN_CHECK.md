# Stock score design check: peer groups and the 81 as they were

Run: 2026-12-17. Code: scripts/score_design_check.py. Development quarters only (47, 2011-12-31 to 2023-06-30); the locked quarters are not built or read, and no try is used.

Methods are unchanged from rounds one and two. What changes is the peer groups the measures are ranked in (French's 48 groups or the eight tech groups) and who is tested. The 81 as they were: S&P 500 members on each date that sit in the eight tech groups (Sharadar's S&P 500 table (members on each date); Nasdaq-100-only members left out).

## Group sizes (development average)

| Group | Tech filers tested | Of them, S&P 500 members then |
|---|---|---|
| Chips | 63 | 13.5 |
| Chip equipment | 18 | 3.4 |
| Software | 106 | 12.5 |
| Hardware and storage | 25 | 6.8 |
| Networking | 43 | 4.6 |
| Electronic parts | 114 | 23.4 |
| IT services | 97 | 10.8 |
| Internet platforms | 16 | 7.7 |

## Rank correlation, 12-month return against the company's French group

| Method | Peer groups | Eight tech groups | The 81 as they were | Today's MVP list |
|---|---|---|---|---|
| Today's Basic score | French 48 | +0.056 (+0.001 to +0.100) | -0.040 (-0.089 to +0.009) | -0.061 (-0.132 to +0.010) |
| Today's Basic score | Eight tech | +0.057 (+0.007 to +0.097) | -0.014 (-0.065 to +0.042) | -0.046 (-0.109 to +0.019) |
| Round one: three sub-scores | French 48 | +0.062 (+0.004 to +0.113) | -0.033 (-0.082 to +0.017) | -0.069 (-0.137 to +0.003) |
| Round one: three sub-scores | Eight tech | +0.065 (+0.009 to +0.113) | -0.015 (-0.076 to +0.050) | -0.062 (-0.131 to +0.018) |
| Five sub-scores | French 48 | +0.058 (-0.001 to +0.116) | -0.035 (-0.084 to +0.018) | -0.089 (-0.158 to -0.005) |
| Five sub-scores | Eight tech | +0.066 (+0.010 to +0.121) | +0.000 (-0.050 to +0.060) | -0.061 (-0.124 to +0.023) |

Returns by fifth of score, lowest to highest, eight tech groups:

| Method | Universe | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Today's Basic score | Eight tech groups | +4.2% | +6.1% | +7.8% | +6.7% | +5.8% |
| Today's Basic score | The 81 as they were | +11.4% | +7.4% | +6.4% | +8.4% | +6.8% |
| Today's Basic score | Today's MVP list | +22.2% | +15.8% | +11.2% | +13.7% | +13.4% |
| Round one: three sub-scores | Eight tech groups | +4.9% | +6.4% | +7.0% | +6.9% | +6.1% |
| Round one: three sub-scores | The 81 as they were | +11.4% | +7.8% | +7.3% | +6.7% | +7.8% |
| Round one: three sub-scores | Today's MVP list | +22.6% | +14.8% | +13.3% | +11.7% | +13.4% |
| Five sub-scores | Eight tech groups | +4.1% | +6.5% | +6.5% | +7.0% | +6.8% |
| Five sub-scores | The 81 as they were | +10.9% | +6.9% | +8.0% | +6.7% | +8.4% |
| Five sub-scores | Today's MVP list | +22.4% | +13.7% | +13.2% | +13.0% | +12.5% |

Gain from the eight tech groups over French's groups, same companies each quarter:

| Method | Eight tech groups | The 81 as they were | Today's MVP list |
|---|---|---|---|
| Today's Basic score | +0.001 (-0.006 to +0.012) | +0.026 (+0.012 to +0.047) | +0.015 (-0.003 to +0.034) |
| Round one: three sub-scores | +0.002 (-0.003 to +0.010) | +0.018 (-0.003 to +0.044) | +0.007 (-0.008 to +0.025) |
| Five sub-scores | +0.008 (+0.000 to +0.019) | +0.035 (+0.011 to +0.067) | +0.028 (+0.008 to +0.060) |

## Rank correlation, 12-month return against the median of all tech filers

| Method | Peer groups | Eight tech groups | The 81 as they were | Today's MVP list |
|---|---|---|---|---|
| Today's Basic score | French 48 | +0.056 (+0.000 to +0.100) | -0.034 (-0.081 to +0.016) | -0.062 (-0.130 to +0.006) |
| Today's Basic score | Eight tech | +0.058 (+0.007 to +0.098) | -0.002 (-0.053 to +0.054) | -0.053 (-0.113 to +0.006) |
| Round one: three sub-scores | French 48 | +0.063 (+0.004 to +0.115) | -0.028 (-0.074 to +0.021) | -0.073 (-0.138 to -0.005) |
| Round one: three sub-scores | Eight tech | +0.065 (+0.009 to +0.114) | -0.007 (-0.068 to +0.058) | -0.072 (-0.142 to -0.000) |
| Five sub-scores | French 48 | +0.061 (-0.000 to +0.120) | -0.030 (-0.075 to +0.021) | -0.083 (-0.149 to -0.005) |
| Five sub-scores | Eight tech | +0.065 (+0.008 to +0.121) | -0.009 (-0.060 to +0.052) | -0.065 (-0.123 to +0.011) |

Returns by fifth of score, lowest to highest, eight tech groups:

| Method | Universe | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Today's Basic score | Eight tech groups | +3.5% | +5.3% | +6.8% | +6.0% | +4.9% |
| Today's Basic score | The 81 as they were | +9.7% | +6.3% | +6.0% | +7.7% | +6.0% |
| Today's Basic score | Today's MVP list | +21.8% | +14.9% | +10.9% | +12.6% | +12.5% |
| Round one: three sub-scores | Eight tech groups | +4.2% | +5.7% | +6.1% | +6.0% | +5.3% |
| Round one: three sub-scores | The 81 as they were | +9.7% | +7.2% | +6.8% | +6.1% | +6.9% |
| Round one: three sub-scores | Today's MVP list | +22.4% | +14.6% | +12.3% | +10.8% | +12.2% |
| Five sub-scores | Eight tech groups | +3.4% | +5.8% | +5.6% | +6.2% | +5.8% |
| Five sub-scores | The 81 as they were | +9.8% | +6.3% | +7.3% | +6.0% | +7.1% |
| Five sub-scores | Today's MVP list | +21.6% | +13.1% | +12.9% | +12.4% | +11.2% |

Gain from the eight tech groups over French's groups, same companies each quarter:

| Method | Eight tech groups | The 81 as they were | Today's MVP list |
|---|---|---|---|
| Today's Basic score | +0.002 (-0.008 to +0.014) | +0.032 (+0.017 to +0.050) | +0.009 (-0.013 to +0.029) |
| Round one: three sub-scores | +0.002 (-0.005 to +0.012) | +0.021 (-0.002 to +0.047) | +0.001 (-0.014 to +0.017) |
| Five sub-scores | +0.004 (-0.005 to +0.017) | +0.022 (-0.002 to +0.048) | +0.018 (-0.004 to +0.049) |

## Notes

- Diagnostic only: development quarters, no locked quarters, no try used.
- Peer lists for chip equipment and internet platforms are hand-kept from today's companies, so older peers that have since gone are missing from those two groups' peer sets.
- Per-company values stay on the runner; only these summaries are committed.
