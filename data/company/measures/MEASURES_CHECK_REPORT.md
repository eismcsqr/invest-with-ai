# Company measures check report

Run: 2026-12-13 (every filing and price on or before this date). Source: Sharadar tables from the weekly pull. Method: docs/company-method.md; write-up: docs/company-measures.md.

## Checks

| Check | Result | Detail |
|---|---|---|
| No filing or price after the run date | pass | 0 filing or price dates after 2026-12-13 among those used |
| Same results with later data deleted (a year back) | pass | run for 2025-12-13: 0 of 5,482 companies differ between all data and data cut at that date; 0 dates after it used |
| Companies that later left the market are kept | pass | 380 companies listed on 2025-12-13 aren't listed now and are still in that run |
| Peer ranks spread evenly | pass | 19.9% of peer-set level ranks in the top fifth (expect about 20%) |
| Most companies with fresh filings get a score | pass | 5,249 of the 5,325 with a filing in the last 200 days have a score |

## Universe

- **Listed common stocks on 2026-12-13:** 5,488 (a price in the week before), 5,325 with a filing in the last 200 days.
- **Peer sets:** 4,181 companies above the size floor (smallest fifth by market value left out; floor $47 million). Smaller companies are still ranked against their group's peer set, with low confidence.
- **Companies with a score:** 5,252. 102 have no French group in Sharadar and get no peer set.
- **Groups:** 48 detailed groups (Sharadar's French industry field uses his 48-group scheme), 12 broad groups from SIC codes.

## Factor coverage (all companies)

| Factor | With a reading | +1 | +0.5 | 0 | −0.5 | −1 | High | Medium | Low |
|---|---|---|---|---|---|---|---|---|---|
| Growth | 77% (4,229) | 348 | 999 | 1386 | 999 | 497 | 0 | 3,213 | 1,016 |
| Profitability | 85% (4,685) | 140 | 1229 | 1382 | 1188 | 746 | 0 | 3,349 | 1,336 |
| Balance sheet | 87% (4,762) | 268 | 956 | 1735 | 1167 | 636 | 3,230 | 542 | 990 |
| Capital use | 92% (5,049) | 312 | 1071 | 1548 | 1247 | 871 | 3,769 | 230 | 1,050 |
| Earnings surprise | 92% (5,044) | 887 | 979 | 1156 | 1067 | 955 | 0 | 3,941 | 1,103 |
| Owner signals | 100% (5,486) | 0 | 940 | 2359 | 1804 | 383 | 0 | 3,974 | 1,512 |

Peer-set companies only (above the size floor), share in each band:

| Factor | +1 | +0.5 | 0 | −0.5 | −1 |
|---|---|---|---|---|---|
| Growth | 8% | 24% | 36% | 23% | 8% |
| Profitability | 4% | 31% | 34% | 23% | 9% |
| Balance sheet | 5% | 23% | 42% | 23% | 8% |
| Capital use | 8% | 25% | 35% | 24% | 9% |
| Earnings surprise | 20% | 20% | 20% | 20% | 20% |
| Owner signals | 0% | 17% | 41% | 35% | 7% |

Company confidence: High 712, Medium 3,070, Low 1,470 (the measured check of 2026-12-02 sets check 3).

## Measures: missing rates among companies they apply to

| Measure | Factor | Scored | Applies to | Missing | Broad fallback |
|---|---|---|---|---|---|
| Revenue growth | Growth | yes | 5,488 | 23% | 74 |
| Change in revenue growth | Growth | yes | 5,488 | 27% | 67 |
| Earnings change ÷ market value | Growth | yes | 4,889 | 17% | 73 |
| Deferred revenue growth | Growth | yes | 819 | 38% | 0 |
| Deposit growth | Growth | yes | 466 | 29% | 0 |
| Tangible book per share growth | Growth | yes | 599 | 13% | 0 |
| Return on equity | Profitability | yes | 5,488 | 19% | 79 |
| Operating margin | Profitability | yes | 4,889 | 20% | 82 |
| Return on invested capital | Profitability | yes | 4,889 | 16% | 86 |
| Operating margin swings (3 years) | Profitability | yes | 4,889 | 30% | 65 |
| Gross margin | Profitability | yes | 1,578 | 7% | 0 |
| Incremental margin | Profitability | yes | 393 | 18% | 0 |
| EBITDA margin | Profitability | yes | 91 | 21% | 0 |
| Return on assets | Profitability | yes | 466 | 8% | 0 |
| Efficiency ratio (costs ÷ revenue) | Profitability | yes | 466 | 10% | 0 |
| Net debt ÷ EBITDA | Balance sheet | yes | 4,889 | 32% | 81 |
| Interest cover | Balance sheet | yes | 4,889 | 28% | 90 |
| Share of debt due within a year | Balance sheet | yes | 4,889 | 10% | 153 |
| Inventory turns | Balance sheet | yes | 1,472 | 33% | 0 |
| Cash runway (years of cash burn) | Balance sheet | yes | 962 | 7% | 0 |
| Tangible equity ÷ tangible assets | Balance sheet | yes | 599 | 5% | 0 |
| Debt ÷ equity | Balance sheet | yes | 133 | 2% | 0 |
| Total payout yield (dividends + buybacks) | Capital use | yes | 5,488 | 3% | 144 |
| Change in share count | Capital use | yes | 5,488 | 8% | 89 |
| Free cash flow yield | Capital use | yes | 4,889 | 12% | 83 |
| Share-based pay ÷ revenue | Capital use | yes | 819 | 16% | 0 |
| Capex ÷ depreciation | Capital use | yes | 393 | 10% | 0 |
| Capex ÷ revenue | Capital use | yes | 91 | 16% | 0 |
| R&D ÷ revenue | Profitability | no | 1,781 | 22% | 0 |
| Reinvestment rate (capex ÷ operating cash) | Capital use | no | 145 | 20% | 0 |
| Dividend payout ratio | Capital use | no | 129 | 32% | 0 |
| Results-day move beyond peers | Earnings surprise | yes | 5,488 | 8% | 55 |
| Net insider buying, 6 months | Owner signals | yes | 5,488 | 0% | 170 |
| Change in institutional ownership | Owner signals | yes | 5,488 | 3% | 93 |

## Gaps by group (under half with a reading)

- (none), Growth: 13.7% of 102
- (none), Profitability: 25.5% of 102
- (none), Balance sheet: 22.5% of 102
- (none), Capital use: 24.5% of 102
- Non-Metallic and Industrial Metal Mining, Growth: 46.1% of 76
- Precious Metals, Growth: 47.2% of 72
- Trading, Growth: 49.3% of 614

## Spot check (readings only)

Readings on the −1 to +1 scale and the company score (−3 to +3). No Sharadar numbers are shown.

| Ticker | Group | Growth | Profit | Balance | Capital | Surprise | Owners | Score (range) | Confidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | Computers | 0.0 | 0.5 | 0.0 | 0.0 | -0.5 | 0.0 | +0.0 (-0.6 to +1.2) | Medium |
| MSFT | Business Services | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.0 | +0.9 (-0.3 to +1.6) | Medium |
| NVDA | Electronic Equipment | 1.0 | 1.0 | 0.0 | 1.0 | -0.5 | -0.5 | +1.8 (+0.6 to +2.1) | Medium |
| JPM | Banking | 0.5 | 0.5 | -1.0 | 0.5 | 0.5 | -0.5 | +0.3 (-0.5 to +0.5) | High |
| BAC | Banking | 0.0 | 0.0 | -0.5 | 1.0 | -1.0 | -0.5 | -0.4 (-1.0 to -0.1) | High |
| XOM | Petroleum and Natural Gas | 0.0 | 0.5 | 0.5 | 0.5 | 1.0 | -0.5 | +1.5 (-0.2 to +2.8) | High |
| JNJ | Pharmaceutical Products | 0.0 | 0.5 | 0.5 | 0.5 | 0.5 | -0.5 | +1.1 (+0.5 to +1.9) | Medium |
| WMT | Retail | 0.0 | 0.0 | 0.0 | -0.5 | 1.0 | -0.5 | +0.3 (-0.7 to +1.6) | Medium |
| HD | Retail | -0.5 | 0.5 | 0.0 | 0.0 | -0.5 | -0.5 | -0.1 (-1.1 to +0.1) | Medium |
| KO | Beer & Liquor | 0.0 | 0.5 | 0.5 | -0.5 | 0.5 | -0.5 | +0.7 (-0.3 to +1.9) | Low |
| PGR | Insurance | -0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | -0.5 (-0.8 to +0.0) | High |
| NEE | Utilities | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 | 0.0 | +1.1 (-0.3 to +2.4) | Medium |
| T | Communication | 0.0 | 0.0 | 0.0 | 0.5 | -0.5 | -0.5 | +0.0 (-1.2 to +0.8) | High |
| CAT | Machinery | 0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | +0.0 (-0.9 to +1.8) | Medium |
| MRNA | Pharmaceutical Products | 0.5 | 0.0 | 0.0 | 0.5 | 0.0 | -1.0 | +0.7 (+0.0 to +1.9) | Medium |

## Notes

- Insider trades: 11,650,595 rows filed 2008-01-02 to 2026-12-11 (codes:  3,425,682, A 2,182,367, S 1,878,375, M 1,730,869, F 801,020, P 688,590); 266,405 open-market buys and sales kept.
- Institutional holdings: 83,903,949 rows (by quarter: 2025-06-30 2,214,737, 2025-09-30 2,251,525, 2025-12-31 2,372,600, 2026-03-31 2,422,169, 2026-06-30 2,526,954, 2026-09-30 2,557,930); 82,042 company-quarters kept.
- Full per-company results stay on the runner (raw/company_results/): the repository is public and the Sharadar licence doesn't allow redistributing its data.
