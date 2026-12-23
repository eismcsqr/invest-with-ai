# First letter-grade test: filings-based signals (try 9)

Run: 2026-12-23. Code: scripts/score_grades.py. Development: 47 quarter ends, 2011-12-31 to 2023-06-30. Bars fixed from development years only, within the eight tech peer groups. Outcome: 12-month return minus the median of all tech filers. The 81 as they were: S&P 500 members on each date in the eight groups (Sharadar's S&P 500 table (members on each date)).

## Coverage (tech filers, development average)

| Measure | Area | Share with it |
|---|---|---|
| Sales growth | Financials | 85% |
| Gross margin | Financials | 94% |
| Operating margin | Financials | 97% |
| Free cash flow margin | Financials | 98% |
| Operating income over invested capital | Financials | 94% |
| R&D track record | Product | 46% |
| R&D over sales | Product | 79% |
| Sales momentum | Product | 72% |
| Network effects (Helmer, Morningstar) | Strategy | 88% |
| Switching costs (Helmer, Morningstar) | Strategy | 88% |
| Scale (Helmer, Morningstar) | Strategy | 88% |
| Cornered resource and brand (Helmer, Morningstar) | Strategy | 88% |
| Aggregation (Thompson) | Strategy | 88% |
| Pricing evidence (Morningstar) | Strategy | 88% |
| Disruptive rivals (Christensen) | Strategy | 88% |
| 10-K alike last year's (Lazy prices, Grove) | Strategy | 88% |
| Opportunistic insider buying | Strategy | 44% |
| Earnings yield | Valuation | 96% |
| Free cash flow yield | Valuation | 95% |

## Development quarters

### Eight tech groups

| Grade | Share of companies | Average 12-month return against all tech |
|---|---|---|
| A+ | 2% | +4.0% |
| A | 18% | +7.4% |
| B | 51% | +5.6% |
| C | 25% | +3.4% |
| D | 4% | +4.1% |

A+ and A minus C and D: +3.4% (-4.8% to +9.9%), 47 quarters. Rank correlation of overall points: +0.092 (+0.044 to +0.141).

A+ and A minus the S&P 500 (equal weight, all sectors): -0.2% (-1.7% to +1.8%). Tech beat the S&P 500 in most of these years, so this flatters any tech list.

Rank correlation of each area's points:

| Area | Rank correlation |
|---|---|
| Financials | +0.071 |
| Product | +0.026 |
| Strategy | +0.013 |
| Valuation | +0.077 |

### The 81 as they were

| Grade | Share of companies | Average 12-month return against all tech |
|---|---|---|
| A+ | 3% | +7.2% |
| A | 39% | +8.5% |
| B | 51% | +5.7% |
| C | 8% | +9.8% |
| D | 2% | +45.3% |

A+ and A minus C and D: -3.3% (-13.1% to +4.7%), 43 quarters. Rank correlation of overall points: +0.009 (-0.052 to +0.072).

A+ and A minus the 81 as they were (equal weight): +0.9% (-1.2% to +2.9%).

Rank correlation of each area's points:

| Area | Rank correlation |
|---|---|
| Financials | -0.005 |
| Product | +0.027 |
| Strategy | -0.061 |
| Valuation | +0.002 |

### Today's MVP list

| Grade | Share of companies | Average 12-month return against all tech |
|---|---|---|
| A+ | 3% | +12.2% |
| A | 35% | +14.4% |
| B | 51% | +13.1% |
| C | 10% | +18.1% |
| D | 2% | +44.5% |

A+ and A minus C and D: -6.2% (-14.1% to +1.5%), 47 quarters. Rank correlation of overall points: -0.002 (-0.056 to +0.061).

Rank correlation of each area's points:

| Area | Rank correlation |
|---|---|
| Financials | -0.056 |
| Product | +0.067 |
| Strategy | -0.021 |
| Valuation | -0.067 |

## Locked quarters

Opened once: 9 quarter ends, 2023-09-30 to 2025-09-30.

| Universe | A+ and A minus C and D | Range | A+ and A minus all | Rank correlation |
|---|---|---|---|---|
| Eight tech groups | -5.0% | -15.8% to +5.1% | -2.6% | +0.049 |
| The 81 as they were | -34.3% | -62.6% to +0.7% | -0.8% | +0.017 |
| Today's MVP list | -111.4% | -196.3% to +0.2% | -6.5% | -0.069 |

A+ and A minus the S&P 500 (equal weight): -5.9%.

Pass rule (development spread across tech filers above zero; locked spread across tech filers above zero across its range; locked spread inside the 81 as they were not below zero on average): **does not pass**.

## Analyst ratings cross-check (not an input)

Finnhub monthly analyst counts for 82 of 82 MVP companies, earliest month 2026-09-01, median 4.0 months per company. Quarters with both: 0.

## Notes

- Bars are fixed from development years and never refit; only one try is used.
- The Strategy rubric is counted by fixed word rules from each 10-K filed before the date; no language model reads the text.
- R&D track record is a simple form of the published measure: sales growth per unit of earlier R&D.
- Candidate tries used so far, all rounds: 9 of 10.
- Per-company values stay on the runner; only these summaries are committed.
