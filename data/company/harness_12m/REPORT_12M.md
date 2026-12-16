# 12-month stock score test

Run: 2026-12-16. Code: scripts/score_12m.py. Question: does a 0 to 100 rank of expected 12-month performance line up with what stocks then did?

Outcome: return over the next 12 months minus the company's detailed group median. Each method's score is turned into a 0 to 100 percentile among all US filers tested that quarter. Ranges are 95% block-bootstrap (blocks of four quarters, since 12-month returns overlap).

Development: 47 quarter ends, 2011-12-31 to 2023-06-30. MVP list: 82 tickers (today's list, so survivor bias). S&P 500 members: Sharadar's S&P 500 table (members on each date).

## Development quarters

### All US filers

| Method | Rank correlation | Range | Top fifth minus bottom | 90+ beat group | Stability | Typical count |
|---|---|---|---|---|---|---|
| Today's Basic score | +0.063 | +0.026 to +0.095 | +1.8% | 51% | +0.787 | 2,800 |
| Capital use alone | +0.076 | +0.040 to +0.113 | +3.3% | 53% | +0.849 | 2,759 |
| No signal (random scores) | -0.003 | -0.006 to +0.001 | -0.9% | 50% | +0.003 | 2,800 |
| Sub-scores, equal weight | +0.067 | +0.029 to +0.100 | +2.1% | 52% | +0.829 | 2,752 |
| Momentum alone (12 to 1 months) | +0.048 | +0.006 to +0.081 | +2.0% | 49% | +0.713 | 2,755 |
| Ridge on sub-scores and momentum | +0.020 | -0.050 to +0.074 | -3.4% | 49% | +0.737 | 2,811 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +2.3% | +4.3% | +5.0% | +4.6% | +4.1% |
| Capital use alone | +1.8% | +4.1% | +4.4% | +5.0% | +5.1% |
| No signal (random scores) | +4.3% | +4.0% | +4.1% | +4.5% | +3.5% |
| Sub-scores, equal weight | +2.3% | +4.3% | +4.8% | +4.8% | +4.4% |
| Momentum alone (12 to 1 months) | +2.8% | +4.4% | +4.4% | +4.1% | +4.8% |
| Ridge on sub-scores and momentum | +7.0% | +6.0% | +4.8% | +4.9% | +3.6% |

### Tech groups

| Method | Rank correlation | Range | Top fifth minus bottom | 90+ beat group | Stability | Typical count |
|---|---|---|---|---|---|---|
| Today's Basic score | +0.062 | +0.016 to +0.099 | +1.3% | 52% | +0.810 | 594 |
| Capital use alone | +0.092 | +0.035 to +0.147 | +4.6% | 59% | +0.894 | 590 |
| No signal (random scores) | -0.013 | -0.025 to -0.005 | -2.1% | 50% | -0.001 | 594 |
| Sub-scores, equal weight | +0.070 | +0.019 to +0.113 | +2.3% | 54% | +0.873 | 589 |
| Momentum alone (12 to 1 months) | +0.028 | -0.024 to +0.073 | -0.4% | 47% | +0.716 | 581 |
| Ridge on sub-scores and momentum | -0.009 | -0.090 to +0.057 | -6.1% | 45% | +0.741 | 591 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +3.4% | +4.9% | +6.3% | +5.9% | +4.7% |
| Capital use alone | +2.4% | +5.1% | +5.8% | +5.2% | +6.9% |
| No signal (random scores) | +6.0% | +5.6% | +5.1% | +4.8% | +3.8% |
| Sub-scores, equal weight | +2.7% | +6.5% | +6.0% | +5.7% | +5.0% |
| Momentum alone (12 to 1 months) | +4.8% | +5.5% | +5.3% | +5.2% | +4.5% |
| Ridge on sub-scores and momentum | +8.5% | +7.6% | +7.7% | +4.6% | +2.4% |

### MVP list (81)

| Method | Rank correlation | Range | Top fifth minus bottom | 90+ beat group | Stability | Typical count |
|---|---|---|---|---|---|---|
| Today's Basic score | -0.062 | -0.133 to +0.011 | -9.3% | 63% | +0.741 | 63 |
| Capital use alone | -0.070 | -0.133 to +0.015 | -11.8% | 66% | +0.889 | 63 |
| No signal (random scores) | +0.010 | -0.027 to +0.051 | -0.3% | 67% | -0.022 | 63 |
| Sub-scores, equal weight | -0.070 | -0.139 to +0.002 | -10.9% | 65% | +0.836 | 63 |
| Momentum alone (12 to 1 months) | -0.013 | -0.064 to +0.031 | -1.8% | 63% | +0.691 | 63 |
| Ridge on sub-scores and momentum | -0.088 | -0.124 to -0.047 | -9.0% | 67% | +0.737 | 67 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +21.7% | +14.8% | +14.2% | +13.1% | +12.3% |
| Capital use alone | +22.4% | +17.5% | +13.9% | +12.1% | +10.6% |
| No signal (random scores) | +14.8% | +14.6% | +15.9% | +16.7% | +14.5% |
| Sub-scores, equal weight | +22.8% | +15.0% | +14.0% | +12.5% | +11.9% |
| Momentum alone (12 to 1 months) | +19.6% | +13.8% | +13.5% | +10.8% | +17.8% |
| Ridge on sub-scores and momentum | +23.5% | +18.7% | +15.3% | +15.2% | +14.5% |

### S&P 500 members

| Method | Rank correlation | Range | Top fifth minus bottom | 90+ beat group | Stability | Typical count |
|---|---|---|---|---|---|---|
| Today's Basic score | +0.023 | -0.016 to +0.061 | +0.5% | 57% | +0.760 | 430 |
| Capital use alone | +0.045 | +0.007 to +0.081 | +2.5% | 59% | +0.858 | 429 |
| No signal (random scores) | +0.001 | -0.008 to +0.011 | +0.3% | 57% | +0.003 | 430 |
| Sub-scores, equal weight | +0.027 | -0.014 to +0.065 | +0.9% | 58% | +0.821 | 429 |
| Momentum alone (12 to 1 months) | -0.023 | -0.079 to +0.033 | -1.9% | 54% | +0.699 | 429 |
| Ridge on sub-scores and momentum | -0.008 | -0.093 to +0.043 | -1.1% | 57% | +0.752 | 432 |

Average 12-month relative return by fifth of score, lowest to highest:

| Method | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Today's Basic score | +4.4% | +4.7% | +4.5% | +5.6% | +4.9% |
| Capital use alone | +3.7% | +3.7% | +5.3% | +5.5% | +6.1% |
| No signal (random scores) | +4.5% | +5.4% | +4.5% | +5.2% | +4.8% |
| Sub-scores, equal weight | +4.5% | +4.8% | +4.4% | +5.3% | +5.4% |
| Momentum alone (12 to 1 months) | +6.1% | +5.6% | +4.7% | +3.6% | +4.2% |
| Ridge on sub-scores and momentum | +6.6% | +7.1% | +4.8% | +5.3% | +5.5% |

## Paired with today's score (development)

Rank correlation gain each quarter, same companies. False-discovery check: Benjamini-Hochberg at 10% across every candidate and universe.

| Method | Universe | Gain | Range | Passes check |
|---|---|---|---|---|
| Sub-scores, equal weight | All US filers | +0.004 | +0.002 to +0.007 | Yes |
| Sub-scores, equal weight | Tech groups | +0.008 | +0.001 to +0.015 | Yes |
| Sub-scores, equal weight | MVP list (81) | -0.009 | -0.025 to +0.009 | No |
| Sub-scores, equal weight | S&P 500 members | +0.004 | -0.003 to +0.009 | No |
| Momentum alone (12 to 1 months) | All US filers | -0.015 | -0.051 to +0.017 | No |
| Momentum alone (12 to 1 months) | Tech groups | -0.034 | -0.084 to +0.013 | No |
| Momentum alone (12 to 1 months) | MVP list (81) | +0.048 | -0.040 to +0.123 | No |
| Momentum alone (12 to 1 months) | S&P 500 members | -0.046 | -0.104 to +0.005 | No |
| Ridge on sub-scores and momentum | All US filers | -0.060 | -0.130 to +0.007 | No |
| Ridge on sub-scores and momentum | Tech groups | -0.079 | -0.187 to +0.023 | No |
| Ridge on sub-scores and momentum | MVP list (81) | -0.087 | -0.152 to -0.012 | No |
| Ridge on sub-scores and momentum | S&P 500 members | -0.075 | -0.148 to -0.030 | No |

## Locked quarters

Finalist, fixed in advance as the best development tech rank correlation: **Sub-scores, equal weight**.

Opened once: 9 quarter ends, 2023-09-30 to 2025-09-30.

| Method | Universe | Rank correlation | Range | Top fifth minus bottom |
|---|---|---|---|---|
| Today's Basic score | All US filers | +0.115 | +0.059 to +0.172 | +8.3% |
| Today's Basic score | Tech groups | +0.107 | +0.049 to +0.170 | +13.4% |
| Today's Basic score | MVP list (81) | +0.057 | +0.016 to +0.152 | +8.1% |
| Today's Basic score | S&P 500 members | +0.057 | -0.016 to +0.137 | +2.9% |
| Sub-scores, equal weight | All US filers | +0.112 | +0.053 to +0.172 | +7.9% |
| Sub-scores, equal weight | Tech groups | +0.103 | +0.033 to +0.174 | +10.3% |
| Sub-scores, equal weight | MVP list (81) | +0.021 | -0.058 to +0.155 | -7.5% |
| Sub-scores, equal weight | S&P 500 members | +0.041 | -0.047 to +0.135 | +1.7% |

Pass rule (locked tech rank correlation above zero across its range, and a development gain in tech that passes the false-discovery check): **passes**.

## Notes

- Walk-forward: a fitted method learns only from quarters 5 or more back; it sits out the first 20 quarters.
- Momentum uses prices up to a month before the scoring date. No valuation input yet: market value needs a licensed price source to show, and it is the next input to test.
- Tech groups: Business services and software, Computers, Chips and electronics, Measuring equipment. Business services also holds some non-tech firms.
- Per-company scores and returns stay on the runner; only these summaries are committed. Candidates tried: 3.
