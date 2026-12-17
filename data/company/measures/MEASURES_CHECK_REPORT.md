# Company measures check report

Run: 2026-12-16 (every filing and price on or before this date). Source: Sharadar tables from the weekly pull. Method: docs/company-method.md; write-up: docs/company-measures.md.

## Checks

| Check | Result | Detail |
|---|---|---|
| No filing or price after the run date | pass | 0 filing or price dates after 2026-12-16 among those used |
| Same results with later data deleted (a year back) | pass | run for 2025-12-16: 0 of 5,482 companies differ between all data and data cut at that date; 0 dates after it used |
| Companies that later left the market are kept | pass | 382 companies listed on 2025-12-16 aren't listed now and are still in that run |
| Peer ranks spread evenly | pass | 19.9% of peer-set level ranks in the top fifth (expect about 20%) |
| Most companies with fresh filings get a score | pass | 5,244 of the 5,321 with a filing in the last 200 days have a score |

## Universe

- **Listed common stocks on 2026-12-16:** 5,485 (a price in the week before), 5,321 with a filing in the last 200 days.
- **Peer sets:** 4,176 companies above the size floor (smallest fifth by market value left out; floor $46 million). Smaller companies are still ranked against their group's peer set, with low confidence.
- **Companies with a score:** 5,247. 103 have no French group in Sharadar and get no peer set.
- **Groups:** 48 detailed groups (Sharadar's French industry field uses his 48-group scheme), 12 broad groups from SIC codes.

## Factor coverage (all companies)

| Factor | With a reading | +1 | +0.5 | 0 | −0.5 | −1 | High | Medium | Low |
|---|---|---|---|---|---|---|---|---|---|
| Growth | 77% (4,226) | 348 | 999 | 1387 | 1001 | 491 | 0 | 3,202 | 1,024 |
| Profitability | 85% (4,680) | 138 | 1223 | 1384 | 1189 | 746 | 0 | 3,343 | 1,337 |
| Balance sheet | 87% (4,756) | 265 | 958 | 1735 | 1162 | 636 | 3,222 | 546 | 988 |
| Capital use | 92% (5,044) | 315 | 1070 | 1530 | 1254 | 875 | 3,761 | 233 | 1,050 |
| Earnings surprise | 92% (5,048) | 887 | 977 | 1156 | 1068 | 960 | 0 | 3,937 | 1,111 |
| Owner signals | 100% (5,483) | 0 | 949 | 2354 | 1802 | 378 | 0 | 3,967 | 1,516 |

Peer-set companies only (above the size floor), share in each band:

| Factor | +1 | +0.5 | 0 | −0.5 | −1 |
|---|---|---|---|---|---|
| Growth | 8% | 25% | 36% | 24% | 8% |
| Profitability | 3% | 31% | 34% | 23% | 9% |
| Balance sheet | 5% | 23% | 42% | 22% | 8% |
| Capital use | 8% | 25% | 34% | 24% | 9% |
| Earnings surprise | 20% | 20% | 20% | 20% | 20% |
| Owner signals | 0% | 17% | 41% | 35% | 7% |

Company confidence: High 712, Medium 3,064, Low 1,471 (the measured check of 2026-12-02 sets check 3).

## Measures: missing rates among companies they apply to

| Measure | Factor | Scored | Applies to | Missing | Broad fallback |
|---|---|---|---|---|---|
| Revenue growth | Growth | yes | 5,485 | 23% | 74 |
| Change in revenue growth | Growth | yes | 5,485 | 27% | 67 |
| Earnings change ÷ market value | Growth | yes | 4,886 | 17% | 74 |
| Deferred revenue growth | Growth | yes | 818 | 38% | 0 |
| Deposit growth | Growth | yes | 466 | 29% | 0 |
| Tangible book per share growth | Growth | yes | 599 | 13% | 0 |
| Return on equity | Profitability | yes | 5,485 | 19% | 79 |
| Operating margin | Profitability | yes | 4,886 | 20% | 82 |
| Return on invested capital | Profitability | yes | 4,886 | 16% | 85 |
| Operating margin swings (3 years) | Profitability | yes | 4,886 | 30% | 65 |
| Gross margin | Profitability | yes | 1,578 | 7% | 0 |
| Incremental margin | Profitability | yes | 393 | 18% | 0 |
| EBITDA margin | Profitability | yes | 91 | 21% | 0 |
| Return on assets | Profitability | yes | 466 | 8% | 0 |
| Efficiency ratio (costs ÷ revenue) | Profitability | yes | 466 | 10% | 0 |
| Net debt ÷ EBITDA | Balance sheet | yes | 4,886 | 32% | 82 |
| Interest cover | Balance sheet | yes | 4,886 | 28% | 90 |
| Share of debt due within a year | Balance sheet | yes | 4,886 | 10% | 154 |
| Inventory turns | Balance sheet | yes | 1,472 | 33% | 0 |
| Cash runway (years of cash burn) | Balance sheet | yes | 962 | 7% | 0 |
| Tangible equity ÷ tangible assets | Balance sheet | yes | 599 | 5% | 0 |
| Debt ÷ equity | Balance sheet | yes | 133 | 2% | 0 |
| Total payout yield (dividends + buybacks) | Capital use | yes | 5,485 | 3% | 146 |
| Change in share count | Capital use | yes | 5,485 | 9% | 89 |
| Free cash flow yield | Capital use | yes | 4,886 | 12% | 83 |
| Share-based pay ÷ revenue | Capital use | yes | 818 | 16% | 0 |
| Capex ÷ depreciation | Capital use | yes | 393 | 10% | 0 |
| Capex ÷ revenue | Capital use | yes | 91 | 16% | 0 |
| R&D ÷ revenue | Profitability | no | 1,780 | 22% | 0 |
| Reinvestment rate (capex ÷ operating cash) | Capital use | no | 145 | 20% | 0 |
| Dividend payout ratio | Capital use | no | 130 | 32% | 0 |
| Results-day move beyond peers | Earnings surprise | yes | 5,485 | 8% | 62 |
| Net insider buying, 6 months | Owner signals | yes | 5,485 | 0% | 171 |
| Change in institutional ownership | Owner signals | yes | 5,485 | 3% | 93 |

## Gaps by group (under half with a reading)

- (none), Growth: 13.6% of 103
- (none), Profitability: 24.3% of 103
- (none), Balance sheet: 22.3% of 103
- (none), Capital use: 24.3% of 103
- Non-Metallic and Industrial Metal Mining, Growth: 46.1% of 76
- Precious Metals, Growth: 47.2% of 72
- Trading, Growth: 49.5% of 612

## Spot check (readings only)

Readings on the −1 to +1 scale and the company score (−3 to +3). No Sharadar numbers are shown.

| Ticker | Group | Growth | Profit | Balance | Capital | Surprise | Owners | Score (range) | Confidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | Computers | 0.0 | 0.5 | 0.0 | 0.0 | -0.5 | 0.0 | +0.0 (-0.6 to +1.2) | Medium |
| MSFT | Business Services | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.0 | +0.9 (-0.3 to +1.6) | Medium |
| NVDA | Electronic Equipment | 1.0 | 1.0 | 0.0 | 1.0 | -0.5 | -0.5 | +1.8 (+0.6 to +2.1) | Medium |
| JPM | Banking | 0.5 | 0.5 | -1.0 | 0.5 | 0.5 | -0.5 | +0.3 (-0.5 to +0.5) | High |
| BAC | Banking | 0.0 | 0.0 | -0.5 | 1.0 | -1.0 | -0.5 | -0.4 (-1.0 to -0.1) | High |
| XOM | Petroleum and Natural Gas | 0.0 | 0.5 | 0.0 | 0.5 | 1.0 | -0.5 | +1.1 (-0.2 to +2.8) | High |
| JNJ | Pharmaceutical Products | 0.0 | 0.5 | 0.5 | 1.0 | 0.5 | -0.5 | +1.4 (+0.5 to +1.9) | Medium |
| WMT | Retail | 0.0 | 0.0 | 0.0 | -0.5 | 0.5 | -0.5 | +0.0 (-1.0 to +1.4) | Medium |
| HD | Retail | -0.5 | 0.5 | 0.0 | 0.0 | -0.5 | -0.5 | -0.1 (-1.1 to +0.1) | Medium |
| KO | Beer & Liquor | 0.0 | 0.5 | 0.5 | -0.5 | 0.5 | -0.5 | +0.7 (-0.3 to +1.9) | Low |
| PGR | Insurance | -0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | -0.5 (-0.8 to +0.0) | High |
| NEE | Utilities | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 | 0.0 | +1.1 (-0.3 to +2.4) | Medium |
| T | Communication | 0.0 | 0.0 | 0.0 | 0.5 | -0.5 | -0.5 | +0.0 (-1.2 to +0.8) | High |
| CAT | Machinery | 0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | +0.0 (-0.9 to +1.5) | Medium |
| MRNA | Pharmaceutical Products | 0.5 | 0.0 | 0.0 | 0.5 | 0.0 | -1.0 | +0.7 (+0.0 to +1.9) | Medium |

## Notes

- Insider trades: 11,651,579 rows filed 2008-01-02 to 2026-12-15 (codes:  3,426,604, A 2,182,652, S 1,878,655, M 1,730,182, F 800,667, P 688,876); 266,454 open-market buys and sales kept.
- Institutional holdings: 83,905,923 rows (by quarter: 2025-06-30 2,214,885, 2025-09-30 2,251,666, 2025-12-31 2,372,822, 2026-03-31 2,422,317, 2026-06-30 2,527,098, 2026-09-30 2,558,058); 82,039 company-quarters kept.
- Full per-company results stay on the runner (raw/company_results/): the repository is public and the Sharadar licence doesn't allow redistributing its data.
