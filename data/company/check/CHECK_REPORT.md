# Company measured check

Run: 2026-12-22. 102 quarter ends, 2001-03-31 to 2026-06-30, each scored with only the filings and prices known that day, then compared with the next quarter's return relative to the company's detailed peer group (the group's median). Method: docs/company-method.md section 9; write-up: docs/company-check.md. Code: scripts/company_check.py.

## Checks

| Check | Result | Detail |
|---|---|---|
| No filing or price after each run date | pass | 0 later dates used across 102 runs |
| Companies that later left the market are kept | pass | 5,110 company-quarters where the company stopped trading during the next quarter (return to its last close) |
| Enough companies each quarter | pass | 3,670 to 5,108 peer-set companies tested per quarter |

## Factors: top fifth minus bottom fifth, next quarter, relative to peers

Percent per quarter. Range: 95% bootstrap. FDR: Benjamini-Hochberg at 10% across the six factors.

| Factor | Quarters | Spread | Range | FDR | Up quarters | 2001-07 | 2008-19 | 2020 on |
|---|---|---|---|---|---|---|---|---|
| Growth | 102 | +0.34% | -0.40 to +1.05 | no | 69% | +1.04 | -0.12 | +0.44 |
| Profitability | 102 | +1.26% | -0.14 to +2.68 | no | 64% | +1.63 | +1.03 | +1.29 |
| Balance sheet | 102 | +1.03% | +0.04 to +1.98 | pass | 68% | +1.02 | +0.69 | +1.66 |
| Capital use | 102 | +1.75% | +0.64 to +2.84 | pass | 61% | +2.02 | +1.21 | +2.46 |
| Earnings surprise | 102 | +0.40% | -0.10 to +0.82 | no | 60% | -0.03 | +0.52 | +0.65 |
| Owner signals | 71 | -0.55% | -1.11 to +0.00 | no | 41% | – | -0.30 | -0.98 |
| Company score | 102 | +1.55% | +0.29 to +2.76 | – | 73% | +1.67 | +1.15 | +2.15 |

## Average next-quarter return relative to peers, by reading

| Factor | +1 | +0.5 | 0 | −0.5 | −1 |
|---|---|---|---|---|---|
| Growth | +1.24% | +1.74% | +1.61% | +1.40% | +1.06% |
| Profitability | +1.33% | +1.77% | +1.70% | +1.26% | -0.33% |
| Balance sheet | +1.37% | +1.66% | +1.66% | +1.26% | -0.46% |
| Capital use | +2.22% | +1.86% | +1.56% | +0.99% | -0.58% |
| Earnings surprise | +1.76% | +1.52% | +1.05% | +1.25% | +1.36% |
| Owner signals | – | +0.02% | +1.36% | +1.69% | +1.00% |

## Confidence check 3 by broad group

Y = passes (pooled test passed, and positive in this group overall and in at least two of three periods).

| Factor | Consumer nondurables | Consumer durables | Manufacturing | Energy | Chemicals | Business equipment | Telecom | Utilities | Shops | Healthcare | Money | Other |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Growth | +0.9 | +0.0 | +0.2 | -1.7 | -1.7 | +0.7 | -0.1 | -0.8 | +0.6 | +0.1 | +1.0 | +0.1 |
| Profitability | +0.7 | +3.6 | +0.2 | +0.5 | +1.2 | +1.4 | +0.9 | +0.2 | +2.0 | +2.5 | +0.7 | +1.4 |
| Balance sheet | Y | Y | Y | Y | Y | Y | Y | -0.2 | Y | Y | Y | Y |
| Capital use | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| Earnings surprise | +0.5 | -0.2 | -0.5 | +1.2 | +0.2 | +0.1 | +1.2 | +0.4 | +0.8 | +0.2 | +0.6 | +0.4 |
| Owner signals | -0.5 | -1.7 | -0.6 | -0.4 | -0.2 | -0.6 | -1.5 | -0.0 | -1.8 | -1.0 | -0.6 | +0.8 |

Cells without Y show the group's average spread (percent per quarter).

## Measures whose direction isn't settled

Direction read from 2001 to 2013 only, then tested on 2014 on.

| Measure | Applies to | Quarters | 2001-13 | 2014 on | 2014-on range | Call |
|---|---|---|---|---|---|---|
| R&D ÷ revenue | business equipment, healthcare | 102 | -0.86 | +0.43 | -1.30 to +2.28 | no direction: the two halves disagree |
| Reinvestment rate (capex ÷ operating cash) | energy | 102 | +0.39 | +0.18 | -2.05 to +2.48 | leans higher is better; second half agrees but its range crosses zero |
| Dividend payout ratio | utilities | 102 | +0.39 | -1.08 | -3.57 to +1.47 | no direction: the two halves disagree |

Spreads here are higher value minus lower value, so a positive number means higher is better.

## Every measure

| Measure | Scored | Quarters | Spread | Range | 2001-07 | 2008-19 | 2020 on |
|---|---|---|---|---|---|---|---|
| Revenue growth | yes | 102 | +0.03 | -0.72 to +0.83 | +0.04 | -0.10 | +0.28 |
| Change in revenue growth | yes | 102 | +0.13 | -0.39 to +0.63 | +0.75 | -0.12 | -0.07 |
| Earnings change ÷ market value | yes | 102 | +0.49 | -0.27 to +1.15 | +1.27 | -0.32 | +1.16 |
| Deferred revenue growth | yes | 102 | +1.86 | +0.99 to +2.79 | +1.81 | +1.46 | +2.65 |
| Deposit growth | yes | 102 | +0.43 | -0.25 to +1.12 | +0.65 | -0.12 | +1.21 |
| Tangible book per share growth | yes | 102 | +1.20 | +0.28 to +2.08 | +1.74 | +0.74 | +1.47 |
| Return on equity | yes | 102 | +0.76 | -0.53 to +1.98 | +1.12 | +0.42 | +0.99 |
| Operating margin | yes | 102 | +0.85 | -0.55 to +2.22 | +1.59 | +0.13 | +1.39 |
| Return on invested capital | yes | 102 | +0.97 | -0.40 to +2.33 | +1.40 | +0.66 | +1.09 |
| Operating margin swings (3 years) | yes | 102 | +1.09 | -0.37 to +2.48 | +1.49 | +1.21 | +0.44 |
| Gross margin | yes | 102 | +0.74 | -0.02 to +1.46 | +1.13 | +0.59 | +0.58 |
| Incremental margin | yes | 102 | -0.05 | -1.02 to +1.05 | -0.34 | -0.52 | +1.14 |
| EBITDA margin | yes | 102 | +0.29 | -2.62 to +2.98 | +4.73 | -1.15 | -1.84 |
| Return on assets | yes | 102 | +0.10 | -0.87 to +1.06 | +0.39 | +0.79 | -1.48 |
| Efficiency ratio (costs ÷ revenue) | yes | 102 | +0.38 | -0.50 to +1.26 | +0.12 | +1.14 | -0.74 |
| Net debt ÷ EBITDA | yes | 102 | +0.80 | -0.37 to +1.95 | +1.51 | +0.25 | +1.05 |
| Interest cover | yes | 102 | +0.82 | -0.41 to +2.06 | +1.32 | +0.36 | +1.13 |
| Share of debt due within a year | yes | 102 | +0.68 | +0.21 to +1.17 | -0.07 | +0.23 | +2.32 |
| Inventory turns | yes | 102 | +0.68 | -0.14 to +1.47 | +0.78 | +0.26 | +1.34 |
| Cash runway (years of cash burn) | yes | 89 | +2.89 | +0.49 to +5.13 | +3.97 | +1.61 | +3.43 |
| Tangible equity ÷ tangible assets | yes | 102 | +0.42 | -0.32 to +1.16 | +0.36 | +1.10 | -0.76 |
| Debt ÷ equity | yes | 102 | -0.27 | -1.97 to +1.30 | +0.08 | -0.13 | -0.92 |
| Total payout yield (dividends + buybacks) | yes | 102 | +0.84 | +0.01 to +1.62 | +0.78 | +0.61 | +1.35 |
| Change in share count | yes | 102 | +1.80 | +0.83 to +2.77 | +1.67 | +1.42 | +2.62 |
| Free cash flow yield | yes | 102 | +1.98 | +1.09 to +2.92 | +2.41 | +1.44 | +2.52 |
| Share-based pay ÷ revenue | yes | 102 | +0.16 | -1.04 to +1.37 | +0.77 | -0.62 | +0.93 |
| Capex ÷ depreciation | yes | 102 | +0.98 | +0.01 to +1.96 | +0.36 | +0.80 | +1.98 |
| Capex ÷ revenue | yes | 102 | +1.77 | -0.67 to +4.26 | +1.66 | +1.65 | +2.11 |
| R&D ÷ revenue | no | 102 | -0.23 | -1.66 to +1.26 | -1.46 | +0.36 | -0.00 |
| Reinvestment rate (capex ÷ operating cash) | no | 102 | +0.29 | -1.15 to +1.85 | -0.81 | +0.10 | +1.81 |
| Dividend payout ratio | no | 102 | -0.33 | -1.81 to +1.16 | -0.26 | -0.90 | +0.66 |
| Results-day move beyond peers | yes | 102 | +0.40 | -0.10 to +0.82 | -0.03 | +0.52 | +0.65 |
| Net insider buying, 6 months | yes | 72 | -0.54 | -1.36 to +0.35 | – | -0.13 | -1.27 |
| Change in institutional ownership | yes | 51 | -1.12 | -1.88 to -0.41 | – | -0.54 | -1.68 |

For scored measures the spread is better minus worse (direction applied).

## Limits

- Peer groups use each company's industry as Sharadar lists it today, not as it was then.
- Companies that stop trading get the return to their last close; Sharadar has no delisting returns, so failures may look a little better than they were.
- Before August 2004 there are no 8-K results filings, so the earnings surprise uses the quarterly filing date, which comes after the results announcement.
- Insider trades start in 2008 and institutional holdings later, so owner signals are tested on fewer quarters.
- Only peer-set companies (above the size floor) are tested.
- Per-company results are not saved: the repository is public and the Sharadar licence doesn't allow redistributing its data.
