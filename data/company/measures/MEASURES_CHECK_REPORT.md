# Company measures check report

Run: 2026-12-08 (every filing and price on or before this date). Source: Sharadar tables from the weekly pull. Method: docs/company-method.md; write-up: docs/company-measures.md.

## Checks

| Check | Result | Detail |
|---|---|---|
| No filing or price after the run date | pass | 0 filing or price dates after 2026-12-08 among those used |
| Same results with later data deleted (a year back) | pass | run for 2025-12-08: 0 of 5,478 companies differ between all data and data cut at that date; 0 dates after it used |
| Companies that later left the market are kept | pass | 375 companies listed on 2025-12-08 aren't listed now and are still in that run |
| Peer ranks spread evenly | pass | 19.9% of peer-set level ranks in the top fifth (expect about 20%) |
| Most companies with fresh filings get a score | pass | 5,251 of the 5,325 with a filing in the last 200 days have a score |

## Universe

- **Listed common stocks on 2026-12-08:** 5,498 (a price in the week before), 5,325 with a filing in the last 200 days.
- **Peer sets:** 4,183 companies above the size floor (smallest fifth by market value left out; floor $49 million). Smaller companies are still ranked against their group's peer set, with low confidence.
- **Companies with a score:** 5,254. 101 have no French group in Sharadar and get no peer set.
- **Groups:** 48 detailed groups (Sharadar's French industry field uses his 48-group scheme), 12 broad groups from SIC codes.

## Factor coverage (all companies)

| Factor | With a reading | +1 | +0.5 | 0 | −0.5 | −1 | High | Medium | Low |
|---|---|---|---|---|---|---|---|---|---|
| Growth | 77% (4,228) | 348 | 1007 | 1374 | 1004 | 495 | 0 | 3,207 | 1,021 |
| Profitability | 85% (4,685) | 142 | 1230 | 1379 | 1192 | 742 | 0 | 3,347 | 1,338 |
| Balance sheet | 87% (4,759) | 268 | 955 | 1730 | 1166 | 640 | 3,223 | 544 | 992 |
| Capital use | 92% (5,048) | 312 | 1084 | 1548 | 1250 | 854 | 3,766 | 231 | 1,051 |
| Earnings surprise | 92% (5,053) | 888 | 972 | 1163 | 1071 | 959 | 0 | 3,947 | 1,106 |
| Owner signals | 100% (5,495) | 0 | 940 | 2363 | 1816 | 376 | 0 | 3,974 | 1,521 |

Peer-set companies only (above the size floor), share in each band:

| Factor | +1 | +0.5 | 0 | −0.5 | −1 |
|---|---|---|---|---|---|
| Growth | 8% | 25% | 35% | 24% | 8% |
| Profitability | 4% | 31% | 33% | 23% | 9% |
| Balance sheet | 5% | 23% | 42% | 22% | 8% |
| Capital use | 7% | 25% | 35% | 24% | 9% |
| Earnings surprise | 20% | 20% | 20% | 20% | 20% |
| Owner signals | 0% | 16% | 41% | 35% | 7% |

Company confidence: High 712, Medium 3,071, Low 1,471 (the measured check of 2026-12-02 sets check 3).

## Measures: missing rates among companies they apply to

| Measure | Factor | Scored | Applies to | Missing | Broad fallback |
|---|---|---|---|---|---|
| Revenue growth | Growth | yes | 5,498 | 23% | 75 |
| Change in revenue growth | Growth | yes | 5,498 | 27% | 68 |
| Earnings change ÷ market value | Growth | yes | 4,898 | 17% | 74 |
| Deferred revenue growth | Growth | yes | 820 | 38% | 0 |
| Deposit growth | Growth | yes | 466 | 29% | 0 |
| Tangible book per share growth | Growth | yes | 600 | 13% | 0 |
| Return on equity | Profitability | yes | 5,498 | 19% | 80 |
| Operating margin | Profitability | yes | 4,898 | 21% | 83 |
| Return on invested capital | Profitability | yes | 4,898 | 16% | 87 |
| Operating margin swings (3 years) | Profitability | yes | 4,898 | 30% | 66 |
| Gross margin | Profitability | yes | 1,581 | 7% | 0 |
| Incremental margin | Profitability | yes | 393 | 19% | 0 |
| EBITDA margin | Profitability | yes | 91 | 21% | 0 |
| Return on assets | Profitability | yes | 466 | 8% | 0 |
| Efficiency ratio (costs ÷ revenue) | Profitability | yes | 466 | 10% | 0 |
| Net debt ÷ EBITDA | Balance sheet | yes | 4,898 | 32% | 82 |
| Interest cover | Balance sheet | yes | 4,898 | 28% | 91 |
| Share of debt due within a year | Balance sheet | yes | 4,898 | 10% | 152 |
| Inventory turns | Balance sheet | yes | 1,475 | 33% | 0 |
| Cash runway (years of cash burn) | Balance sheet | yes | 964 | 7% | 0 |
| Tangible equity ÷ tangible assets | Balance sheet | yes | 600 | 5% | 0 |
| Debt ÷ equity | Balance sheet | yes | 134 | 1% | 0 |
| Total payout yield (dividends + buybacks) | Capital use | yes | 5,498 | 4% | 141 |
| Change in share count | Capital use | yes | 5,498 | 9% | 90 |
| Free cash flow yield | Capital use | yes | 4,898 | 12% | 84 |
| Share-based pay ÷ revenue | Capital use | yes | 820 | 16% | 0 |
| Capex ÷ depreciation | Capital use | yes | 393 | 10% | 0 |
| Capex ÷ revenue | Capital use | yes | 91 | 16% | 0 |
| R&D ÷ revenue | Profitability | no | 1,784 | 22% | 0 |
| Reinvestment rate (capex ÷ operating cash) | Capital use | no | 145 | 20% | 0 |
| Dividend payout ratio | Capital use | no | 130 | 32% | 0 |
| Results-day move beyond peers | Earnings surprise | yes | 5,498 | 8% | 56 |
| Net insider buying, 6 months | Owner signals | yes | 5,498 | 0% | 169 |
| Change in institutional ownership | Owner signals | yes | 5,498 | 2% | 94 |

## Gaps by group (under half with a reading)

- (none), Growth: 13.9% of 101
- (none), Profitability: 25.7% of 101
- (none), Balance sheet: 22.8% of 101
- (none), Capital use: 24.8% of 101
- Non-Metallic and Industrial Metal Mining, Growth: 46.1% of 76
- Precious Metals, Growth: 47.2% of 72
- Trading, Growth: 49.1% of 619

## Spot check (readings only)

Readings on the −1 to +1 scale and the company score (−3 to +3). No Sharadar numbers are shown.

| Ticker | Group | Growth | Profit | Balance | Capital | Surprise | Owners | Score (range) | Confidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | Computers | 0.0 | 0.5 | 0.0 | 0.0 | -0.5 | 0.0 | +0.0 (-0.6 to +1.2) | Medium |
| MSFT | Business Services | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.0 | +0.9 (-0.3 to +1.6) | Medium |
| NVDA | Electronic Equipment | 0.5 | 1.0 | 0.5 | 0.5 | -0.5 | -0.5 | +1.2 (+0.3 to +2.1) | Medium |
| JPM | Banking | 0.5 | 0.5 | -1.0 | 0.5 | 0.5 | -0.5 | +0.3 (-0.5 to +0.5) | High |
| BAC | Banking | 0.0 | 0.0 | -0.5 | 1.0 | -1.0 | -0.5 | -0.4 (-1.0 to -0.1) | High |
| XOM | Petroleum and Natural Gas | 0.0 | 0.5 | 0.5 | 0.5 | 1.0 | -0.5 | +1.5 (-0.2 to +2.8) | High |
| JNJ | Pharmaceutical Products | 0.0 | 0.5 | 0.5 | 0.5 | 0.5 | -0.5 | +1.1 (+0.5 to +1.9) | Medium |
| WMT | Retail | 0.0 | 0.0 | 0.0 | -0.5 | 1.0 | -0.5 | +0.3 (-0.7 to +1.6) | Medium |
| HD | Retail | -0.5 | 0.5 | 0.0 | 0.0 | -0.5 | 0.0 | -0.1 (-1.5 to +0.1) | Medium |
| KO | Beer & Liquor | 0.0 | 0.5 | 0.5 | -0.5 | 0.5 | -0.5 | +0.7 (-0.3 to +1.9) | Low |
| PGR | Insurance | -0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | -0.5 (-0.8 to +0.0) | High |
| NEE | Utilities | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 | 0.5 | +1.1 (-0.3 to +2.4) | Medium |
| T | Communication | 0.0 | 0.0 | 0.0 | 0.5 | -0.5 | -0.5 | +0.0 (-1.2 to +0.8) | High |
| CAT | Machinery | 0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | +0.0 (-0.9 to +1.5) | Medium |
| MRNA | Pharmaceutical Products | 0.5 | 0.0 | 0.0 | 0.5 | 0.0 | -1.0 | +0.7 (+0.0 to +1.9) | Medium |

## Notes

- Insider trades: 11,639,960 rows filed 2008-01-02 to 2026-12-07 (codes:  3,423,414, A 2,180,800, S 1,876,792, M 1,728,351, F 799,723, P 688,009); 267,162 open-market buys and sales kept.
- Institutional holdings: 83,895,665 rows (by quarter: 2025-06-30 2,214,162, 2025-09-30 2,250,994, 2025-12-31 2,371,844, 2026-03-31 2,421,581, 2026-06-30 2,526,217, 2026-09-30 2,553,772); 82,015 company-quarters kept.
- Full per-company results stay on the runner (raw/company_results/): the repository is public and the Sharadar licence doesn't allow redistributing its data.
