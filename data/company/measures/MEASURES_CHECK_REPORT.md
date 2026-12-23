# Company measures check report

Run: 2026-12-23 (every filing and price on or before this date). Source: Sharadar tables from the weekly pull. Method: docs/company-method.md; write-up: docs/company-measures.md.

## Checks

| Check | Result | Detail |
|---|---|---|
| No filing or price after the run date | pass | 0 filing or price dates after 2026-12-23 among those used |
| Same results with later data deleted (a year back) | pass | run for 2025-12-23: 0 of 5,480 companies differ between all data and data cut at that date; 0 dates after it used |
| Companies that later left the market are kept | pass | 374 companies listed on 2025-12-23 aren't listed now and are still in that run |
| Peer ranks spread evenly | pass | 19.9% of peer-set level ranks in the top fifth (expect about 20%) |
| Most companies with fresh filings get a score | pass | 5,245 of the 5,327 with a filing in the last 200 days have a score |

## Universe

- **Listed common stocks on 2026-12-23:** 5,484 (a price in the week before), 5,327 with a filing in the last 200 days.
- **Peer sets:** 4,176 companies above the size floor (smallest fifth by market value left out; floor $45 million). Smaller companies are still ranked against their group's peer set, with low confidence.
- **Companies with a score:** 5,248. 107 have no French group in Sharadar and get no peer set.
- **Groups:** 48 detailed groups (Sharadar's French industry field uses his 48-group scheme), 12 broad groups from SIC codes.

## Factor coverage (all companies)

| Factor | With a reading | +1 | +0.5 | 0 | −0.5 | −1 | High | Medium | Low |
|---|---|---|---|---|---|---|---|---|---|
| Growth | 77% (4,231) | 348 | 1005 | 1382 | 1004 | 492 | 0 | 3,211 | 1,020 |
| Profitability | 85% (4,683) | 140 | 1238 | 1367 | 1192 | 746 | 0 | 3,351 | 1,332 |
| Balance sheet | 87% (4,755) | 266 | 956 | 1731 | 1160 | 642 | 3,225 | 544 | 986 |
| Capital use | 92% (5,045) | 316 | 1078 | 1526 | 1256 | 869 | 3,762 | 232 | 1,051 |
| Earnings surprise | 92% (5,061) | 879 | 974 | 1170 | 1079 | 959 | 0 | 3,946 | 1,115 |
| Owner signals | 100% (5,481) | 0 | 952 | 2344 | 1806 | 379 | 0 | 3,967 | 1,514 |

Peer-set companies only (above the size floor), share in each band:

| Factor | +1 | +0.5 | 0 | −0.5 | −1 |
|---|---|---|---|---|---|
| Growth | 8% | 25% | 36% | 23% | 8% |
| Profitability | 4% | 32% | 33% | 23% | 9% |
| Balance sheet | 5% | 23% | 42% | 23% | 8% |
| Capital use | 8% | 25% | 34% | 24% | 9% |
| Earnings surprise | 20% | 20% | 20% | 20% | 20% |
| Owner signals | 0% | 17% | 41% | 35% | 7% |

Company confidence: High 713, Medium 3,062, Low 1,473 (the measured check of 2026-12-22 sets check 3).

## Measures: missing rates among companies they apply to

| Measure | Factor | Scored | Applies to | Missing | Broad fallback |
|---|---|---|---|---|---|
| Revenue growth | Growth | yes | 5,484 | 23% | 74 |
| Change in revenue growth | Growth | yes | 5,484 | 27% | 68 |
| Earnings change ÷ market value | Growth | yes | 4,885 | 17% | 74 |
| Deferred revenue growth | Growth | yes | 815 | 38% | 0 |
| Deposit growth | Growth | yes | 466 | 29% | 0 |
| Tangible book per share growth | Growth | yes | 599 | 13% | 0 |
| Return on equity | Profitability | yes | 5,484 | 19% | 80 |
| Operating margin | Profitability | yes | 4,885 | 20% | 82 |
| Return on invested capital | Profitability | yes | 4,885 | 16% | 86 |
| Operating margin swings (3 years) | Profitability | yes | 4,885 | 30% | 65 |
| Gross margin | Profitability | yes | 1,577 | 7% | 0 |
| Incremental margin | Profitability | yes | 394 | 18% | 0 |
| EBITDA margin | Profitability | yes | 91 | 21% | 0 |
| Return on assets | Profitability | yes | 466 | 8% | 0 |
| Efficiency ratio (costs ÷ revenue) | Profitability | yes | 466 | 10% | 0 |
| Net debt ÷ EBITDA | Balance sheet | yes | 4,885 | 32% | 81 |
| Interest cover | Balance sheet | yes | 4,885 | 28% | 90 |
| Share of debt due within a year | Balance sheet | yes | 4,885 | 10% | 159 |
| Inventory turns | Balance sheet | yes | 1,470 | 33% | 0 |
| Cash runway (years of cash burn) | Balance sheet | yes | 961 | 7% | 0 |
| Tangible equity ÷ tangible assets | Balance sheet | yes | 599 | 5% | 0 |
| Debt ÷ equity | Balance sheet | yes | 133 | 2% | 0 |
| Total payout yield (dividends + buybacks) | Capital use | yes | 5,484 | 3% | 148 |
| Change in share count | Capital use | yes | 5,484 | 8% | 89 |
| Free cash flow yield | Capital use | yes | 4,885 | 12% | 84 |
| Share-based pay ÷ revenue | Capital use | yes | 815 | 16% | 0 |
| Capex ÷ depreciation | Capital use | yes | 394 | 10% | 0 |
| Capex ÷ revenue | Capital use | yes | 91 | 16% | 0 |
| R&D ÷ revenue | Profitability | no | 1,776 | 22% | 0 |
| Reinvestment rate (capex ÷ operating cash) | Capital use | no | 145 | 20% | 0 |
| Dividend payout ratio | Capital use | no | 130 | 33% | 0 |
| Results-day move beyond peers | Earnings surprise | yes | 5,484 | 8% | 62 |
| Net insider buying, 6 months | Owner signals | yes | 5,484 | 0% | 175 |
| Change in institutional ownership | Owner signals | yes | 5,484 | 3% | 93 |

## Gaps by group (under half with a reading)

- (none), Growth: 13.1% of 107
- (none), Profitability: 24.3% of 107
- (none), Balance sheet: 21.5% of 107
- (none), Capital use: 23.4% of 107
- Non-Metallic and Industrial Metal Mining, Growth: 46.1% of 76
- Precious Metals, Growth: 47.2% of 72
- Trading, Growth: 49.4% of 609

## Spot check (readings only)

Readings on the −1 to +1 scale and the company score (−3 to +3). No Sharadar numbers are shown.

| Ticker | Group | Growth | Profit | Balance | Capital | Surprise | Owners | Score (range) | Confidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | Computers | 0.0 | 0.5 | 0.0 | 0.5 | 0.0 | 0.0 | +0.6 (-0.1 to +1.5) | Medium |
| MSFT | Business Services | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.0 | +0.9 (-0.3 to +1.6) | Medium |
| NVDA | Electronic Equipment | 1.0 | 1.0 | 0.0 | 1.0 | -0.5 | -0.5 | +1.8 (+0.6 to +2.1) | Medium |
| JPM | Banking | 0.5 | 0.5 | -1.0 | 0.5 | 0.5 | -0.5 | +0.3 (-0.5 to +0.5) | High |
| BAC | Banking | 0.0 | 0.0 | -0.5 | 1.0 | -1.0 | -0.5 | -0.4 (-1.0 to -0.1) | High |
| XOM | Petroleum and Natural Gas | 0.0 | 0.5 | 0.5 | 0.5 | 1.0 | -0.5 | +1.5 (-0.2 to +2.8) | High |
| JNJ | Pharmaceutical Products | 0.0 | 0.5 | 0.5 | 1.0 | 0.5 | -0.5 | +1.4 (+0.5 to +1.9) | Medium |
| WMT | Retail | 0.0 | 0.0 | 0.0 | -0.5 | 1.0 | 0.0 | +0.3 (-0.7 to +1.6) | Medium |
| HD | Retail | -0.5 | 0.5 | 0.0 | 0.0 | -0.5 | -0.5 | -0.1 (-1.1 to +0.1) | Medium |
| KO | Beer & Liquor | 0.0 | 0.5 | 0.5 | -0.5 | 0.5 | -0.5 | +0.7 (-0.3 to +1.9) | Low |
| PGR | Insurance | -0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | -0.5 (-0.8 to +0.0) | High |
| NEE | Utilities | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 | 0.0 | +1.1 (-0.3 to +2.4) | Medium |
| T | Communication | 0.0 | 0.0 | 0.0 | 0.5 | -0.5 | -0.5 | +0.0 (-1.2 to +0.8) | High |
| CAT | Machinery | 0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | +0.0 (-0.9 to +1.5) | Medium |
| MRNA | Pharmaceutical Products | 0.5 | 0.0 | 0.0 | 0.5 | 0.0 | -1.0 | +0.7 (+0.0 to +1.9) | Medium |

## Notes

- Insider trades: 11,663,878 rows filed 2008-01-02 to 2026-12-22 (codes:  3,429,500, A 2,184,685, S 1,880,898, M 1,732,283, F 801,713, P 689,587); 266,247 open-market buys and sales kept.
- Institutional holdings: 83,911,467 rows (by quarter: 2025-06-30 2,215,206, 2025-09-30 2,251,883, 2025-12-31 2,373,702, 2026-03-31 2,423,734, 2026-06-30 2,528,731, 2026-09-30 2,558,716); 82,039 company-quarters kept.
- Full per-company results stay on the runner (raw/company_results/): the repository is public and the Sharadar licence doesn't allow redistributing its data.
