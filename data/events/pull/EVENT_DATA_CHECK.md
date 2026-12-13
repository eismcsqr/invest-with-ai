# Event data check report

Run: 2026-12-13. Written by `scripts/build_event_data.py`. Event types: `docs/event-types.md`; sources: `docs/event-sources.md`; write-up: `docs/event-data.md`.

## Events by type

| Type | Level | Main | Cross-check | Unmapped | First | Last |
|---|---|---|---|---|---|---|
| Geopolitical shocks | market | 155 | 0 | 0 | 1987-04-28 | 2026-11-18 |
| Trade and tariff actions | market | 344 | 38 | 0 | 1994-06-30 | 2026-11-10 |
| Elections and policy shocks | market | 238 | 0 | 0 | 1987-10-31 | 2026-11-15 |
| Energy and commodity supply shocks | market | 123 | 0 | 0 | 1988-10-24 | 2026-11-23 |
| Major regulatory actions | industry | 7,336 | 0 | 2,195 | 1995-01-06 | 2026-12-14 |
| Guidance changes | company | 19,680 | 148,776 | 0 | 2005-09-06 | 2026-12-11 |
| Mergers and acquisitions | company | 25,227 | 102,103 | 0 | 1994-01-04 | 2026-12-11 |
| Leadership changes | company | 45,130 | 238,156 | 0 | 1994-12-05 | 2026-12-11 |
| Capital structure breaks | company | 33,439 | 0 | 0 | 1998-11-04 | 2026-12-11 |
| Accounting and legal trouble | company | 71,166 | 0 | 0 | 1994-01-13 | 2026-12-11 |
| Distress and restructuring | company | 17,283 | 0 | 0 | 1994-01-05 | 2026-12-11 |
| Activist stakes | company | 22,726 | 156,208 | 0 | 1993-11-08 | 2026-12-11 |

## Checks

| Check | Status | Detail |
|---|---|---|
| Trade actions: documents read and kept | pass | 1,472 documents mention tariffs (274 proclamations, 58 executive orders, 1140 USTR); 403 kept as actions on 344 days (write-up: 274 proclamations and 1,124 USTR documents mention tariffs) |
| Regulation: every significant rule read | pass | 9,531 rules read; the API counts 9,531 (write-up: 9,521) |
| Regulation: rules tied to an industry group | pass | 7,336 of 9,531 (77%) map to a French group through config/regulation_agencies.csv |
| Dates: market-wide events | pass | 898 events; 0 dated after today; 0 public after day 0; 0 with day 0 before the event date; 0 with no trading day within 5 days (no returns) |
| Dates: regulatory events | fail | 9,531 events; 1 dated after today; 0 public after day 0; 0 with day 0 before the event date; 1 with no trading day within 5 days (no returns) |
| Spot check: known events present | pass | Russia invades Ukraine (2022-02-24): found; oil price war crash (2020-03-09): found; oil jump (2008-09-22): found; 2016 election (2016-11-08): found; reciprocal tariffs (2025-04-02): found; steel and aluminum tariffs (Section 232) (2018-03-08): found |
| Spot check: energy on the Mar 9, 2020 oil crash | pass | energy minus market -11.9% that day |
| EDGAR search pulled | pass | 60 query-months fetched, 4620 from cache, 0 missing, in 14s |
| Dates: company events | pass | 879,894 events; 0 dated after today; 0 public after day 0; 0 with day 0 before the event date; 49,763 with no trading day within 5 days (no returns) |
| No look-ahead: Geopolitical risk spikes | pass | 147 events up to 2025-12-13 with all data, 147 with data cut at 2025-12-13; identical |
| No look-ahead: Policy uncertainty spikes | pass | 218 events up to 2025-12-13 with all data, 218 with data cut at 2025-12-13; identical |
| No look-ahead: Oil price moves | pass | 111 events up to 2025-12-13 with all data, 111 with data cut at 2025-12-13; identical |
| No look-ahead: off-cycle guidance | pass | 3,000 companies' off-cycle 2.02 days up to 2025-12-13 (6,870 events) rerun with later filings deleted: 0 companies differ |
| No look-ahead: dividend breaks | pass | 3,000 payers' breaks up to 2025-12-13 (1,229 events) rerun with later payments and prices deleted: 0 payers differ |
| Count: Geopolitical shocks (risk index spike) | pass | 145 episodes (write-up: 135 with whole-sample top-5% days; this rule uses only earlier days) |
| Count: Elections and policy shocks (policy uncertainty spike) | pass | 202 episodes (write-up: 131 with whole-sample top-5% days; this rule uses only earlier days) |
| Count: elections | pass | 8 presidential and 9 midterm since 1994 (write-up: 8 and 9, before the Nov 3, 2026 midterm) |
| Count: Energy and commodity supply shocks | pass | 123 big one-day oil moves since 1988 |
| Count: Trade and tariff actions | pass | 344 days with tariff actions (main) |
| Count: Sharadar code 13 | pass | 3,128 rows now vs 3,130 in the Nov 27 source check |
| Count: Sharadar code 21 | pass | 67,203 rows now vs 67,098 in the Nov 27 source check |
| Count: Sharadar code 22 | pass | 380,845 rows now vs 380,500 in the Nov 27 source check |
| Count: Sharadar code 24 | pass | 3,245 rows now vs 3,236 in the Nov 27 source check |
| Count: Sharadar code 25 | pass | 7,566 rows now vs 7,564 in the Nov 27 source check |
| Count: Sharadar code 31 | pass | 25,296 rows now vs 25,130 in the Nov 27 source check |
| Count: Sharadar code 35 | pass | 156,208 rows now vs 155,890 in the Nov 27 source check |
| Count: Sharadar code 37 | pass | 34,900 rows now vs 34,867 in the Nov 27 source check |
| Count: Sharadar code 40 | pass | 6,815 rows now vs 6,806 in the Nov 27 source check |
| Count: Sharadar code 41 | pass | 10,721 rows now vs 10,698 in the Nov 27 source check |
| Count: Sharadar code 42 | pass | 5,020 rows now vs 5,015 in the Nov 27 source check |
| Count: Sharadar code 52 | pass | 238,156 rows now vs 237,661 in the Nov 27 source check |
| Count: Sharadar code 71 | pass | 294,937 rows now vs 294,387 in the Nov 27 source check |
| Count: dividend cut of 25% or more | pass | 2,016 (write-up: 3,137; differences come from the point-in-time rules and one row per company and day) |
| Count: dividend stopped (no payment for 200 days) | pass | 1,171 (write-up: 994; differences come from the point-in-time rules and one row per company and day) |
| Count: target: deal completed | pass | 7,535 (write-up: 8,270; differences come from the point-in-time rules and one row per company and day) |
| Count: delisted after bankruptcy or liquidation | pass | 3,344 (write-up: 3,337; differences come from the point-in-time rules and one row per company and day) |
| Count: delisted by the exchange or regulator | pass | 1,072 (write-up: 1,010; differences come from the point-in-time rules and one row per company and day) |
| Count: Guidance changes (main rows) | pass | 19,680 company events |
| Count: Mergers and acquisitions (main rows) | pass | 25,227 company events |
| Count: Leadership changes (main rows) | pass | 45,130 company events |
| Count: Capital structure breaks (main rows) | pass | 33,439 company events |
| Count: Accounting and legal trouble (main rows) | pass | 71,166 company events |
| Count: Distress and restructuring (main rows) | pass | 17,283 company events |
| Count: Activist stakes (main rows) | pass | 22,726 company events |
| Count: EDGAR SC 13D | pass | about 1,481 documents a quarter (write-up: about 1,586) |
| Count: EDGAR SC TO-T | pass | about 142 documents a quarter (write-up: about 200) |

## Event days against ordinary days (sector level, day 0)

Mean absolute group-minus-market move on event days, against every day since 1994, French's 12 groups. A ratio above 1 means event days move groups more than usual.

| Type | Events | Event days (%) | All days (%) | Ratio |
|---|---|---|---|---|
| Geopolitical shocks | 155 | 0.607 | 0.565 | 1.08 |
| Trade and tariff actions | 344 | 0.643 | 0.565 | 1.14 |
| Elections and policy shocks | 238 | 0.639 | 0.565 | 1.13 |
| Energy and commodity supply shocks | 123 | 0.860 | 0.565 | 1.52 |
| Major regulatory actions | 7336 | 0.595 | 0.565 | 1.05 |

## Company events: moves against peers

Stock minus its French group (equal-weighted peers). Abs d0 is the median absolute day-0 move beyond peers; the ordinary-day figure is the same over a sample of every stock-day. d01 is days 0 and 1; post20 is days 2 to 21 (drift). Per-company rows stay on the runner (licence).

| Type | Subtype | Role | Events | Companies | With returns | Median abs d0 (%) | Ordinary (%) | Ratio | Median d01 (%) | Median post20 (%) | Picked with a later filing |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Guidance changes | Reg FD disclosure away from results, mostly presentations (8-K 7.01) | cross-check | 148,776 | 7,727 | 146,928 | 1.330 | 1.255 | 1.06 | 0.007 | -0.532 | 0 |
| Guidance changes | results release away from the regular schedule (8-K 2.02) | main | 19,680 | 6,658 | 19,367 | 2.374 | 1.255 | 1.89 | -0.550 | -1.185 | 0 |
| Mergers and acquisitions | acquisition or sale completed, either side (8-K 2.01) | cross-check | 67,203 | 11,726 | 56,043 | 1.618 | 1.255 | 1.29 | -0.135 | -1.016 | 0 |
| Mergers and acquisitions | tender offer (Sharadar code 37, inferred) | cross-check | 34,900 | 3,908 | 32,366 | 1.227 | 1.255 | 0.98 | 0.078 | -0.681 | 0 |
| Mergers and acquisitions | buyer: deal announced (from the target's filing) | main | 2,101 | 1,224 | 1,946 | 1.274 | 1.255 | 1.02 | -0.406 | -0.461 | 2,101 |
| Mergers and acquisitions | buyer: deal completed | main | 5,185 | 2,622 | 4,698 | 1.195 | 1.255 | 0.95 | 0.095 | -0.461 | 0 |
| Mergers and acquisitions | target: deal announced (8-K 1.01 before the deal filing) | main | 4,580 | 4,332 | 4,564 | 3.549 | 1.255 | 2.83 | 3.032 | -0.238 | 4,580 |
| Mergers and acquisitions | target: deal completed | main | 7,535 | 7,501 | 15 | 0.918 | 1.255 | 0.73 | 2.377 | -4.576 | 0 |
| Mergers and acquisitions | target: merger proxy filed | main | 4,960 | 4,646 | 4,931 | 0.836 | 1.255 | 0.67 | -0.046 | -0.738 | 0 |
| Mergers and acquisitions | target: tender offer filed | main | 866 | 800 | 842 | 0.998 | 1.255 | 0.80 | 0.251 | -0.368 | 0 |
| Leadership changes | any officer or director change (8-K 5.02) | cross-check | 238,156 | 11,188 | 228,651 | 1.325 | 1.255 | 1.06 | -0.192 | -0.848 | 0 |
| Leadership changes | CEO exit (effective immediately) | main | 4,490 | 3,136 | 4,341 | 1.696 | 1.255 | 1.35 | -0.248 | -1.258 | 0 |
| Leadership changes | CEO exit (other wording) | main | 31,107 | 8,025 | 29,551 | 1.384 | 1.255 | 1.10 | -0.260 | -0.816 | 0 |
| Leadership changes | CFO exit (effective immediately) | main | 878 | 712 | 862 | 1.782 | 1.255 | 1.42 | -0.306 | -1.809 | 0 |
| Leadership changes | CFO exit (other wording) | main | 8,655 | 4,206 | 8,545 | 1.268 | 1.255 | 1.01 | -0.330 | -0.726 | 0 |
| Capital structure breaks | dividend cut of 25% or more | main | 2,016 | 1,465 | 1,997 | 1.335 | 1.255 | 1.06 | -0.127 | -1.146 | 0 |
| Capital structure breaks | dividend stopped (no payment for 200 days) | main | 1,171 | 1,074 | 1,156 | 1.700 | 1.255 | 1.35 | -0.363 | -1.274 | 0 |
| Capital structure breaks | first dividend | main | 1,636 | 1,636 | 1,616 | 1.272 | 1.255 | 1.01 | 0.449 | -0.750 | 0 |
| Capital structure breaks | new share offering | main | 4,064 | 2,490 | 4,045 | 2.900 | 1.255 | 2.31 | -0.789 | -1.787 | 0 |
| Capital structure breaks | new share offering | main | 24,552 | 3,884 | 24,490 | 1.944 | 1.255 | 1.55 | -1.126 | -1.295 | 0 |
| Accounting and legal trouble | auditor change (8-K 4.01) | main | 10,721 | 5,000 | 9,838 | 1.669 | 1.255 | 1.33 | -0.422 | -1.928 | 0 |
| Accounting and legal trouble | auditor change, pre-2004 item | main | 6,815 | 3,565 | 5,029 | 1.820 | 1.255 | 1.45 | -0.311 | -1.688 | 0 |
| Accounting and legal trouble | delisted by the exchange or regulator | main | 1,072 | 1,072 | 0 | 6.913 | 1.255 | 5.51 |  |  | 0 |
| Accounting and legal trouble | delisting or listing-rule notice (8-K 3.01) | main | 25,296 | 7,747 | 21,151 | 2.444 | 1.255 | 1.95 | -1.287 | -3.448 | 0 |
| Accounting and legal trouble | late annual report notice (NT 10-K) | main | 9,028 | 4,514 | 8,888 | 2.123 | 1.255 | 1.69 | -0.809 | -2.650 | 0 |
| Accounting and legal trouble | late quarterly report notice (NT 10-Q) | main | 13,214 | 4,750 | 13,023 | 1.889 | 1.255 | 1.51 | -0.534 | -3.489 | 0 |
| Accounting and legal trouble | restatement: past results no longer reliable (8-K 4.02) | main | 5,020 | 3,170 | 4,846 | 1.479 | 1.255 | 1.18 | -0.575 | -0.986 | 0 |
| Distress and restructuring | bankruptcy or receivership (8-K 1.03) | main | 3,128 | 1,720 | 1,539 | 6.605 | 1.255 | 5.26 | -4.072 | -6.064 | 0 |
| Distress and restructuring | debt default or acceleration trigger (8-K 2.04) | main | 3,245 | 1,849 | 2,843 | 2.256 | 1.255 | 1.80 | -1.297 | -2.729 | 0 |
| Distress and restructuring | delisted after bankruptcy or liquidation | main | 3,344 | 3,344 | 0 | 4.454 | 1.255 | 3.55 |  |  | 0 |
| Distress and restructuring | layoffs, closures or exit costs (8-K 2.05) | main | 7,566 | 2,951 | 7,446 | 1.836 | 1.255 | 1.46 | -0.562 | -1.081 | 0 |
| Activist stakes | 13D stake (Sharadar code 35, inferred) | cross-check | 156,208 | 13,897 | 135,096 | 1.582 | 1.255 | 1.26 | 0.020 | -1.197 | 0 |
| Activist stakes | 13D stake of 5% or more | main | 21,138 | 8,968 | 20,890 | 1.705 | 1.255 | 1.36 | 0.298 | -1.204 | 0 |
| Activist stakes | 13D stake of 5% or more | main | 1,588 | 1,237 | 1,532 | 2.148 | 1.255 | 1.71 | 0.145 | -2.259 | 0 |

## Gaps

- Regulation: agencies not mapped to an industry (rules kept, role unmapped): Personnel Management Office (202), Small Business Administration (164), Homeland Security Department (151), Social Security Administration (148), Occupational Safety and Health Administration (140), State Department (131), Farm Credit Administration (124), Employment and Training Administration (99), General Services Administration (90), Justice Department (79)
- Sector moves wait for French's data, which ends 2026-10-30: Geopolitical shocks 2, Trade and tariff actions 6, Elections and policy shocks 2, Energy and commodity supply shocks 3, Major regulatory actions 35 events have no full set of windows yet.
- Company filings not tied to a stock: late quarterly report notice (NT 10-Q): no listed company 56,003, late annual report notice (NT 10-K): no listed company 30,822, 13D stake of 5% or more: no listed company 18,756, leadership: no listed company 9,821, new share offering: under 60 days of trading before (IPO) 5,107, new share offering: no listed company 2,455, 13D stake of 5% or more: ambiguous 2,406, merger proxy: no listed company 1,976, target: tender offer filed: no listed company 909, target: tender offer filed: ambiguous 748, leadership: ambiguous 8, merger proxy: ambiguous 5
- Filing times: Sharadar and EDGAR search give filing dates only, so the main company window is days 0 and 1, which covers filings after the 4 PM close.
- Merger announcements are picked out by the deal filing that follows them: the 8-K was public that day, but choosing it uses a later filing (flagged later_filing).
- OPEC meeting dates are not in v1 (agreed Nov 27); energy shocks are big oil moves.
- SEC enforcement actions are not in v1 (names only, no company numbers).

## Notes

- Geopolitical risk index: 1985-01-01 to 2026-12-07, column GPRD.
- Trade actions are dated on the signing day for presidential documents (the White House releases the text that day) and the publication day for USTR notices.
