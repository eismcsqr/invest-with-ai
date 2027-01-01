# Company measured check

Run: 2027-01-01. 103 quarter ends, 2001-03-31 to 2026-09-30, each scored with only the filings and prices known that day, then compared with the next quarter's return relative to the company's detailed peer group (the group's median). Method: docs/company-method.md section 9; write-up: docs/company-check.md. Code: scripts/company_check.py.

## Checks

| Check | Result | Detail |
|---|---|---|
| No filing or price after each run date | pass | 0 later dates used across 103 runs |
| Companies that later left the market are kept | pass | 5,163 company-quarters where the company stopped trading during the next quarter (return to its last close) |
| Enough companies each quarter | pass | 3,669 to 5,107 peer-set companies tested per quarter |

## Factors: top fifth minus bottom fifth, next quarter, relative to peers

Percent per quarter. Range: 95% bootstrap. FDR: Benjamini-Hochberg at 10% across the six factors.

| Factor | Quarters | Spread | Range | FDR | Up quarters | 2001-07 | 2008-19 | 2020 on |
|---|---|---|---|---|---|---|---|---|
| Growth | 103 | +0.32% | -0.39 to +1.00 | no | 68% | +1.03 | -0.12 | +0.35 |
| Profitability | 103 | +1.43% | -0.00 to +2.80 | pass | 64% | +1.63 | +1.04 | +1.91 |
| Balance sheet | 103 | +1.13% | +0.15 to +2.10 | pass | 68% | +1.01 | +0.69 | +2.05 |
| Capital use | 103 | +1.95% | +0.81 to +3.10 | pass | 61% | +2.02 | +1.21 | +3.17 |
| Earnings surprise | 103 | +0.40% | -0.08 to +0.80 | no | 60% | -0.03 | +0.51 | +0.64 |
| Owner signals | 72 | -0.56% | -1.10 to -0.03 | pass | 42% | – | -0.30 | -1.00 |
| Company score | 103 | +1.69% | +0.45 to +2.86 | – | 73% | +1.67 | +1.16 | +2.66 |

## Average next-quarter return relative to peers, by reading

| Factor | +1 | +0.5 | 0 | −0.5 | −1 |
|---|---|---|---|---|---|
| Growth | +1.13% | +1.71% | +1.61% | +1.38% | +0.97% |
| Profitability | +1.40% | +1.80% | +1.68% | +1.17% | -0.50% |
| Balance sheet | +1.32% | +1.67% | +1.65% | +1.19% | -0.59% |
| Capital use | +2.24% | +1.90% | +1.53% | +0.90% | -0.80% |
| Earnings surprise | +1.74% | +1.50% | +1.00% | +1.21% | +1.35% |
| Owner signals | – | -0.08% | +1.32% | +1.65% | +0.92% |

## Confidence check 3 by broad group

Y = passes (pooled test passed, and positive in this group overall and in at least two of three periods).

| Factor | Consumer nondurables | Consumer durables | Manufacturing | Energy | Chemicals | Business equipment | Telecom | Utilities | Shops | Healthcare | Money | Other |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Growth | +0.8 | -0.1 | +0.2 | -1.8 | -1.6 | +0.5 | -0.1 | -0.7 | +0.6 | +0.2 | +1.0 | +0.1 |
| Profitability | +0.7 | +3.8 | +0.4 | +0.6 | +1.4 | +1.6 | +1.2 | +0.4 | +2.1 | +2.7 | +0.8 | +1.5 |
| Balance sheet | Y | Y | Y | Y | Y | Y | Y | -0.2 | Y | Y | Y | Y |
| Capital use | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y |
| Earnings surprise | +0.5 | -0.3 | -0.5 | +1.1 | +0.1 | +0.1 | +1.2 | +0.3 | +0.8 | +0.2 | +0.6 | +0.4 |
| Owner signals | -0.4 | -1.4 | -0.7 | -0.5 | -0.5 | -0.6 | -1.4 | +0.2 | -1.7 | -1.1 | -0.6 | +0.7 |

Cells without Y show the group's average spread (percent per quarter).

## Measures whose direction isn't settled

Direction read from 2001 to 2013 only, then tested on 2014 on.

| Measure | Applies to | Quarters | 2001-13 | 2014 on | 2014-on range | Call |
|---|---|---|---|---|---|---|
| R&D ÷ revenue | business equipment, healthcare | 103 | -0.88 | +0.16 | -1.72 to +2.15 | no direction: the two halves disagree |
| Reinvestment rate (capex ÷ operating cash) | energy | 103 | +0.42 | +0.14 | -1.94 to +2.45 | leans higher is better; second half agrees but its range crosses zero |
| Dividend payout ratio | utilities | 103 | +0.39 | -0.80 | -3.30 to +1.74 | no direction: the two halves disagree |

Spreads here are higher value minus lower value, so a positive number means higher is better.

## Every measure

| Measure | Scored | Quarters | Spread | Range | 2001-07 | 2008-19 | 2020 on |
|---|---|---|---|---|---|---|---|
| Revenue growth | yes | 103 | +0.02 | -0.72 to +0.81 | +0.04 | -0.10 | +0.20 |
| Change in revenue growth | yes | 103 | +0.10 | -0.42 to +0.61 | +0.75 | -0.12 | -0.17 |
| Earnings change ÷ market value | yes | 103 | +0.50 | -0.21 to +1.18 | +1.26 | -0.32 | +1.17 |
| Deferred revenue growth | yes | 103 | +1.72 | +0.78 to +2.70 | +1.79 | +1.47 | +2.09 |
| Deposit growth | yes | 103 | +0.43 | -0.26 to +1.12 | +0.64 | -0.12 | +1.18 |
| Tangible book per share growth | yes | 103 | +1.19 | +0.37 to +2.09 | +1.71 | +0.74 | +1.47 |
| Return on equity | yes | 103 | +0.88 | -0.34 to +2.08 | +1.10 | +0.43 | +1.46 |
| Operating margin | yes | 103 | +0.99 | -0.41 to +2.31 | +1.58 | +0.14 | +1.87 |
| Return on invested capital | yes | 103 | +1.10 | -0.28 to +2.39 | +1.38 | +0.67 | +1.56 |
| Operating margin swings (3 years) | yes | 103 | +1.29 | -0.19 to +2.73 | +1.47 | +1.22 | +1.22 |
| Gross margin | yes | 103 | +0.81 | +0.07 to +1.55 | +1.14 | +0.60 | +0.83 |
| Incremental margin | yes | 103 | -0.06 | -1.11 to +0.92 | -0.32 | -0.53 | +1.07 |
| EBITDA margin | yes | 103 | +0.61 | -2.38 to +3.41 | +4.63 | -1.11 | -0.50 |
| Return on assets | yes | 103 | +0.20 | -0.75 to +1.17 | +0.39 | +0.77 | -1.02 |
| Efficiency ratio (costs ÷ revenue) | yes | 103 | +0.41 | -0.44 to +1.31 | +0.11 | +1.12 | -0.53 |
| Net debt ÷ EBITDA | yes | 103 | +0.84 | -0.33 to +1.93 | +1.50 | +0.25 | +1.18 |
| Interest cover | yes | 103 | +0.91 | -0.33 to +2.07 | +1.30 | +0.37 | +1.46 |
| Share of debt due within a year | yes | 103 | +0.77 | +0.25 to +1.29 | -0.08 | +0.22 | +2.64 |
| Inventory turns | yes | 103 | +0.74 | -0.03 to +1.54 | +0.78 | +0.27 | +1.54 |
| Cash runway (years of cash burn) | yes | 90 | +3.23 | +0.84 to +5.54 | +3.98 | +1.64 | +4.50 |
| Tangible equity ÷ tangible assets | yes | 103 | +0.44 | -0.27 to +1.23 | +0.35 | +1.11 | -0.67 |
| Debt ÷ equity | yes | 103 | -0.27 | -1.98 to +1.30 | +0.08 | -0.13 | -0.91 |
| Total payout yield (dividends + buybacks) | yes | 103 | +1.01 | +0.15 to +1.88 | +0.79 | +0.61 | +1.95 |
| Change in share count | yes | 103 | +1.98 | +0.93 to +2.98 | +1.68 | +1.42 | +3.30 |
| Free cash flow yield | yes | 103 | +2.15 | +1.24 to +3.10 | +2.41 | +1.46 | +3.12 |
| Share-based pay ÷ revenue | yes | 103 | +0.23 | -0.96 to +1.51 | +0.79 | -0.63 | +1.18 |
| Capex ÷ depreciation | yes | 103 | +1.04 | +0.06 to +2.01 | +0.36 | +0.83 | +2.13 |
| Capex ÷ revenue | yes | 103 | +1.71 | -0.69 to +4.08 | +1.89 | +1.69 | +1.56 |
| R&D ÷ revenue | no | 103 | -0.36 | -1.85 to +1.16 | -1.46 | +0.33 | -0.47 |
| Reinvestment rate (capex ÷ operating cash) | no | 103 | +0.28 | -1.24 to +1.73 | -0.86 | +0.15 | +1.69 |
| Dividend payout ratio | no | 103 | -0.20 | -1.76 to +1.26 | -0.26 | -0.90 | +1.12 |
| Results-day move beyond peers | yes | 103 | +0.40 | -0.08 to +0.80 | -0.03 | +0.51 | +0.64 |
| Net insider buying, 6 months | yes | 73 | -0.53 | -1.36 to +0.29 | – | -0.13 | -1.22 |
| Change in institutional ownership | yes | 52 | -1.15 | -1.88 to -0.45 | – | -0.53 | -1.72 |

For scored measures the spread is better minus worse (direction applied).

## Limits

- Peer groups use each company's industry as Sharadar lists it today, not as it was then.
- Companies that stop trading get the return to their last close; Sharadar has no delisting returns, so failures may look a little better than they were.
- Before August 2004 there are no 8-K results filings, so the earnings surprise uses the quarterly filing date, which comes after the results announcement.
- Insider trades start in 2008 and institutional holdings later, so owner signals are tested on fewer quarters.
- Only peer-set companies (above the size floor) are tested.
- Per-company results are not saved: the repository is public and the Sharadar licence doesn't allow redistributing its data.
