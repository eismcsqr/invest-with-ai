# Company measures check report

Run: 2026-11-28 (every filing and price on or before this date). Source: Sharadar tables from the weekly pull. Method: docs/company-method.md; write-up: docs/company-measures.md.

## Checks

| Check | Result | Detail |
|---|---|---|
| No filing or price after the run date | pass | 0 filing or price dates after 2026-11-28 among those used |
| Same results with later data deleted (a year back) | pass | run for 2025-11-28: 0 of 5,473 companies differ between all data and data cut at that date; 0 dates after it used |
| Companies that later left the market are kept | pass | 379 companies listed on 2025-11-28 aren't listed now and are still in that run |
| Peer ranks spread evenly | pass | 19.9% of peer-set level ranks in the top fifth (expect about 20%) |
| Most companies with fresh filings get a score | pass | 5,347 of the 5,347 with a filing in the last 200 days have a score |

## Universe

- **Listed common stocks on 2026-11-28:** 5,501 (a price in the week before), 5,347 with a filing in the last 200 days.
- **Peer sets:** 4,203 companies above the size floor (smallest fifth by market value left out; floor $49 million). Smaller companies are still ranked against their group's peer set, with low confidence.
- **Companies with a score:** 5,499. 98 have no French group in Sharadar and get no peer set.
- **Groups:** 48 detailed groups (Sharadar's French industry field uses his 48-group scheme), 12 broad groups from SIC codes.

## Factor coverage (all companies)

| Factor | With a reading | +1 | +0.5 | 0 | −0.5 | −1 | High | Medium | Low |
|---|---|---|---|---|---|---|---|---|---|
| Growth | 77% (4,249) | 351 | 1021 | 1377 | 1006 | 494 | 0 | 3,224 | 1,025 |
| Profitability | 85% (4,701) | 143 | 1236 | 1384 | 1190 | 748 | 0 | 3,367 | 1,334 |
| Balance sheet | 87% (4,784) | 269 | 955 | 1747 | 1177 | 636 | 3,241 | 547 | 996 |
| Capital use | 92% (5,072) | 317 | 1089 | 1522 | 1260 | 884 | 3,801 | 216 | 1,055 |
| Earnings surprise | 92% (5,083) | 889 | 978 | 1169 | 1083 | 964 | 0 | 3,964 | 1,119 |
| Owner signals | 100% (5,499) | 0 | 939 | 2376 | 1786 | 398 | 0 | 3,993 | 1,506 |

Peer-set companies only (above the size floor), share in each band:

| Factor | +1 | +0.5 | 0 | −0.5 | −1 |
|---|---|---|---|---|---|
| Growth | 8% | 25% | 35% | 24% | 8% |
| Profitability | 4% | 32% | 33% | 22% | 9% |
| Balance sheet | 5% | 23% | 42% | 23% | 8% |
| Capital use | 8% | 26% | 34% | 24% | 9% |
| Earnings surprise | 20% | 20% | 20% | 20% | 20% |
| Owner signals | 0% | 17% | 41% | 35% | 8% |

Company confidence: High 710, Medium 3,059, Low 1,730 (the measured check of 2026-11-27 sets check 3).

## Measures: missing rates among companies they apply to

| Measure | Factor | Scored | Applies to | Missing | Broad fallback |
|---|---|---|---|---|---|
| Revenue growth | Growth | yes | 5,501 | 23% | 75 |
| Change in revenue growth | Growth | yes | 5,501 | 27% | 68 |
| Earnings change ÷ market value | Growth | yes | 4,900 | 17% | 74 |
| Deferred revenue growth | Growth | yes | 821 | 38% | 0 |
| Deposit growth | Growth | yes | 466 | 29% | 0 |
| Tangible book per share growth | Growth | yes | 601 | 13% | 0 |
| Return on equity | Profitability | yes | 5,501 | 19% | 80 |
| Operating margin | Profitability | yes | 4,900 | 20% | 83 |
| Return on invested capital | Profitability | yes | 4,900 | 15% | 87 |
| Operating margin swings (3 years) | Profitability | yes | 4,900 | 30% | 66 |
| Gross margin | Profitability | yes | 1,584 | 6% | 0 |
| Incremental margin | Profitability | yes | 393 | 19% | 0 |
| EBITDA margin | Profitability | yes | 91 | 20% | 0 |
| Return on assets | Profitability | yes | 466 | 8% | 0 |
| Efficiency ratio (costs ÷ revenue) | Profitability | yes | 466 | 10% | 0 |
| Net debt ÷ EBITDA | Balance sheet | yes | 4,900 | 32% | 82 |
| Interest cover | Balance sheet | yes | 4,900 | 28% | 91 |
| Share of debt due within a year | Balance sheet | yes | 4,900 | 9% | 150 |
| Inventory turns | Balance sheet | yes | 1,477 | 33% | 0 |
| Cash runway (years of cash burn) | Balance sheet | yes | 964 | 7% | 0 |
| Tangible equity ÷ tangible assets | Balance sheet | yes | 601 | 5% | 0 |
| Debt ÷ equity | Balance sheet | yes | 135 | 1% | 0 |
| Total payout yield (dividends + buybacks) | Capital use | yes | 5,501 | 3% | 139 |
| Change in share count | Capital use | yes | 5,501 | 8% | 90 |
| Free cash flow yield | Capital use | yes | 4,900 | 12% | 84 |
| Share-based pay ÷ revenue | Capital use | yes | 821 | 15% | 0 |
| R&D ÷ revenue | Profitability | no | 1,785 | 21% | 0 |
| Capex ÷ depreciation | Capital use | no | 393 | 10% | 0 |
| Reinvestment rate (capex ÷ operating cash) | Capital use | no | 145 | 20% | 0 |
| Capex ÷ revenue | Capital use | no | 91 | 15% | 0 |
| Dividend payout ratio | Capital use | no | 130 | 32% | 0 |
| Results-day move beyond peers | Earnings surprise | yes | 5,501 | 8% | 56 |
| Net insider buying, 6 months | Owner signals | yes | 5,501 | 0% | 167 |
| Change in institutional ownership | Owner signals | yes | 5,501 | 2% | 94 |

## Gaps by group (under half with a reading)

- (none), Growth: 14.3% of 98
- (none), Profitability: 26.5% of 98
- (none), Balance sheet: 23.5% of 98
- (none), Capital use: 25.5% of 98
- Non-Metallic and Industrial Metal Mining, Growth: 46.1% of 76
- Precious Metals, Growth: 47.2% of 72
- Trading, Growth: 49.1% of 619

## Spot check (readings only)

Readings on the −1 to +1 scale and the company score (−3 to +3). No Sharadar numbers are shown.

| Ticker | Group | Growth | Profit | Balance | Capital | Surprise | Owners | Score (range) | Confidence |
|---|---|---|---|---|---|---|---|---|---|
| AAPL | Computers | 0.0 | 0.5 | 0.0 | 0.0 | -0.5 | 0.0 | +0.0 (-0.8 to +1.0) | Medium |
| MSFT | Business Services | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.0 | +0.8 (-0.2 to +1.4) | Medium |
| NVDA | Electronic Equipment | 0.5 | 1.0 | 0.5 | 0.5 | -0.5 | -0.5 | +0.8 (+0.0 to +1.5) | Medium |
| JPM | Banking | 0.5 | 0.5 | -1.0 | 0.5 | 0.5 | -0.5 | +0.0 (-0.9 to +0.5) | High |
| BAC | Banking | 0.0 | 0.0 | -0.5 | 1.0 | -1.0 | -0.5 | -0.6 (-1.3 to -0.1) | High |
| XOM | Petroleum and Natural Gas | 0.0 | 0.5 | 0.5 | 0.5 | 1.0 | -0.5 | +1.1 (-0.4 to +2.4) | High |
| JNJ | Pharmaceutical Products | 0.0 | 0.5 | 0.5 | 0.5 | 0.5 | -0.5 | +0.7 (+0.2 to +1.6) | Medium |
| WMT | Retail | 0.0 | 0.0 | 0.0 | -0.5 | 1.0 | -0.5 | +0.0 (-0.8 to +1.2) | Medium |
| HD | Retail | -0.5 | 0.5 | 0.0 | 0.0 | -0.5 | 0.0 | -0.1 (-1.3 to -0.1) | Medium |
| KO | Beer & Liquor | 0.0 | 0.5 | 0.5 | -0.5 | 0.5 | -0.5 | +0.3 (-0.5 to +1.6) | Low |
| PGR | Insurance | -0.5 | 0.5 | 0.0 | 0.0 | -1.0 | -0.5 | -0.7 (-0.9 to -0.2) | High |
| NEE | Utilities | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 | 0.5 | +1.1 (-0.2 to +2.2) | Medium |
| T | Communication | 0.0 | 0.0 | 0.0 | 0.5 | -1.0 | -0.5 | -0.5 (-1.3 to +0.5) | High |
| CAT | Machinery | 0.5 | 0.5 | 0.0 | 0.5 | -1.0 | 0.0 | +0.2 (-0.8 to +1.2) | Medium |
| MRNA | Pharmaceutical Products | 0.5 | 0.0 | 0.0 | 0.5 | 0.0 | -1.0 | +0.1 (-0.5 to +1.2) | Medium |

## Notes

- Insider trades: 11,629,026 rows filed 2008-01-02 to 2026-11-27 (codes:  3,420,207, A 2,179,387, S 1,874,048, M 1,727,413, F 799,299, P 686,999); 266,634 open-market buys and sales kept.
- Institutional holdings: 83,882,817 rows (by quarter: 2025-06-30 2,213,970, 2025-09-30 2,250,780, 2025-12-31 2,371,020, 2026-03-31 2,420,722, 2026-06-30 2,525,305, 2026-09-30 2,546,759); 81,954 company-quarters kept.
- Full per-company results stay on the runner (raw/company_results/): the repository is public and the Sharadar licence doesn't allow redistributing its data.
