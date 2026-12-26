# Event data check report

Run: 2026-12-26. Written by `scripts/build_event_data.py`. Event types: `docs/event-types.md`; sources: `docs/event-sources.md`; write-up: `docs/event-data.md`.

## Events by type

| Type | Level | Main | Cross-check | Unmapped | First | Last |
|---|---|---|---|---|---|---|
| Geopolitical shocks | market | 156 | 0 | 0 | 1987-04-28 | 2026-12-11 |
| Trade and tariff actions | market | 345 | 38 | 0 | 1994-06-30 | 2026-12-28 |
| Elections and policy shocks | market | 238 | 0 | 0 | 1987-10-31 | 2026-11-15 |
| Energy and commodity supply shocks | market | 123 | 0 | 0 | 1988-10-24 | 2026-11-23 |
| Major regulatory actions | industry | 7,344 | 0 | 2,197 | 1995-01-06 | 2026-12-23 |
| Guidance changes | company | 19,695 | 149,089 | 0 | 2005-09-06 | 2026-12-23 |
| Mergers and acquisitions | company | 25,262 | 102,220 | 0 | 1994-01-04 | 2026-12-23 |
| Leadership changes | company | 45,233 | 238,542 | 0 | 1994-12-05 | 2026-12-23 |
| Capital structure breaks | company | 33,482 | 0 | 0 | 1998-11-04 | 2026-12-24 |
| Accounting and legal trouble | company | 71,300 | 0 | 0 | 1994-01-13 | 2026-12-24 |
| Distress and restructuring | company | 17,301 | 0 | 0 | 1994-01-05 | 2026-12-23 |
| Activist stakes | company | 22,758 | 156,446 | 0 | 1993-11-08 | 2026-12-23 |

## Checks

| Check | Status | Detail |
|---|---|---|
| Trade actions: documents read and kept | pass | 1,474 documents mention tariffs (274 proclamations, 58 executive orders, 1142 USTR); 404 kept as actions on 345 days (write-up: 274 proclamations and 1,124 USTR documents mention tariffs) |
| Regulation: every significant rule read | pass | 9,542 rules read; the API counts 9,542 (write-up: 9,521) |
| Regulation: rules tied to an industry group | pass | 7,344 of 9,542 (77%) map to a French group through config/regulation_agencies.csv |
| Dates: market-wide events | fail | 900 events; 1 dated after today; 0 public after day 0; 0 with day 0 before the event date; 0 with no trading day within 5 days (no returns) |
| Dates: regulatory events | pass | 9,541 events; 0 dated after today; 0 public after day 0; 0 with day 0 before the event date; 1 with no trading day within 5 days (no returns) |
| Spot check: known events present | pass | Russia invades Ukraine (2022-02-24): found; oil price war crash (2020-03-09): found; oil jump (2008-09-22): found; 2016 election (2016-11-08): found; reciprocal tariffs (2025-04-02): found; steel and aluminum tariffs (Section 232) (2018-03-08): found |
| Spot check: energy on the Mar 9, 2020 oil crash | pass | energy minus market -11.9% that day |
| EDGAR search pulled | pass | 60 query-months fetched, 4620 from cache, 0 missing, in 15s |
| Dates: company events | pass | 881,328 events; 0 dated after today; 0 public after day 0; 0 with day 0 before the event date; 49,802 with no trading day within 5 days (no returns) |
| No look-ahead: Geopolitical risk spikes | pass | 148 events up to 2025-12-26 with all data, 148 with data cut at 2025-12-26; identical |
| No look-ahead: Policy uncertainty spikes | pass | 218 events up to 2025-12-26 with all data, 218 with data cut at 2025-12-26; identical |
| No look-ahead: Oil price moves | pass | 111 events up to 2025-12-26 with all data, 111 with data cut at 2025-12-26; identical |
| No look-ahead: off-cycle guidance | pass | 3,000 companies' off-cycle 2.02 days up to 2025-12-26 (6,948 events) rerun with later filings deleted: 0 companies differ |
| No look-ahead: dividend breaks | pass | 3,000 payers' breaks up to 2025-12-26 (612 events) rerun with later payments and prices deleted: 0 payers differ |
| Count: Geopolitical shocks (risk index spike) | pass | 146 episodes (write-up: 135 with whole-sample top-5% days; this rule uses only earlier days) |
| Count: Elections and policy shocks (policy uncertainty spike) | pass | 202 episodes (write-up: 131 with whole-sample top-5% days; this rule uses only earlier days) |
| Count: elections | pass | 8 presidential and 9 midterm since 1994 (write-up: 8 and 9, before the Nov 3, 2026 midterm) |
| Count: Energy and commodity supply shocks | pass | 123 big one-day oil moves since 1988 |
| Count: Trade and tariff actions | pass | 345 days with tariff actions (main) |
| Count: Sharadar code 13 | pass | 3,130 rows now vs 3,130 in the Nov 27 source check |
| Count: Sharadar code 21 | pass | 67,263 rows now vs 67,254 in the Nov 27 source check |
| Count: Sharadar code 22 | pass | 380,957 rows now vs 380,949 in the Nov 27 source check |
| Count: Sharadar code 24 | pass | 3,255 rows now vs 3,254 in the Nov 27 source check |
| Count: Sharadar code 25 | pass | 7,567 rows now vs 7,567 in the Nov 27 source check |
| Count: Sharadar code 31 | pass | 25,372 rows now vs 25,351 in the Nov 27 source check |
| Count: Sharadar code 35 | pass | 156,446 rows now vs 156,387 in the Nov 27 source check |
| Count: Sharadar code 37 | pass | 34,957 rows now vs 34,952 in the Nov 27 source check |
| Count: Sharadar code 40 | pass | 6,818 rows now vs 6,818 in the Nov 27 source check |
| Count: Sharadar code 41 | pass | 10,739 rows now vs 10,735 in the Nov 27 source check |
| Count: Sharadar code 42 | pass | 5,029 rows now vs 5,029 in the Nov 27 source check |
| Count: Sharadar code 52 | pass | 238,542 rows now vs 238,456 in the Nov 27 source check |
| Count: Sharadar code 71 | pass | 295,404 rows now vs 295,310 in the Nov 27 source check |
| Count: dividend cut of 25% or more | pass | 2,019 (write-up: 3,137; differences come from the point-in-time rules and one row per company and day) |
| Count: dividend stopped (no payment for 200 days) | pass | 1,173 (write-up: 994; differences come from the point-in-time rules and one row per company and day) |
| Count: target: deal completed | pass | 7,540 (write-up: 8,270; differences come from the point-in-time rules and one row per company and day) |
| Count: delisted after bankruptcy or liquidation | pass | 3,349 (write-up: 3,337; differences come from the point-in-time rules and one row per company and day) |
| Count: delisted by the exchange or regulator | pass | 1,079 (write-up: 1,010; differences come from the point-in-time rules and one row per company and day) |
| Count: Guidance changes (main rows) | pass | 19,695 company events |
| Count: Mergers and acquisitions (main rows) | pass | 25,262 company events |
| Count: Leadership changes (main rows) | pass | 45,233 company events |
| Count: Capital structure breaks (main rows) | pass | 33,482 company events |
| Count: Accounting and legal trouble (main rows) | pass | 71,300 company events |
| Count: Distress and restructuring (main rows) | pass | 17,301 company events |
| Count: Activist stakes (main rows) | pass | 22,758 company events |
| Count: EDGAR SC 13D | pass | about 1,479 documents a quarter (write-up: about 1,586) |
| Count: EDGAR SC TO-T | pass | about 142 documents a quarter (write-up: about 200) |

## Event days against ordinary days (sector level, day 0)

Mean absolute group-minus-market move on event days, against every day since 1994, French's 12 groups. A ratio above 1 means event days move groups more than usual.

| Type | Events | Event days (%) | All days (%) | Ratio |
|---|---|---|---|---|
| Geopolitical shocks | 156 | 0.607 | 0.565 | 1.08 |
| Trade and tariff actions | 345 | 0.643 | 0.565 | 1.14 |
| Elections and policy shocks | 238 | 0.639 | 0.565 | 1.13 |
| Energy and commodity supply shocks | 123 | 0.860 | 0.565 | 1.52 |
| Major regulatory actions | 7344 | 0.595 | 0.565 | 1.05 |

## Company events: moves against peers

Stock minus its French group (equal-weighted peers). Abs d0 is the median absolute day-0 move beyond peers; the ordinary-day figure is the same over a sample of every stock-day. d01 is days 0 and 1; post20 is days 2 to 21 (drift). Per-company rows stay on the runner (licence).

| Type | Subtype | Role | Events | Companies | With returns | Median abs d0 (%) | Ordinary (%) | Ratio | Median d01 (%) | Median post20 (%) | Picked with a later filing |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Guidance changes | Reg FD disclosure away from results, mostly presentations (8-K 7.01) | cross-check | 149,089 | 7,738 | 147,264 | 1.330 | 1.255 | 1.06 | 0.006 | -0.531 | 0 |
| Guidance changes | results release away from the regular schedule (8-K 2.02) | main | 19,695 | 6,662 | 19,375 | 2.372 | 1.255 | 1.89 | -0.552 | -1.192 | 0 |
| Mergers and acquisitions | acquisition or sale completed, either side (8-K 2.01) | cross-check | 67,263 | 11,745 | 56,078 | 1.618 | 1.255 | 1.29 | -0.135 | -1.017 | 0 |
| Mergers and acquisitions | tender offer (Sharadar code 37, inferred) | cross-check | 34,957 | 3,915 | 32,392 | 1.228 | 1.255 | 0.98 | 0.078 | -0.682 | 0 |
| Mergers and acquisitions | buyer: deal announced (from the target's filing) | main | 2,104 | 1,225 | 1,949 | 1.276 | 1.255 | 1.02 | -0.407 | -0.459 | 2,104 |
| Mergers and acquisitions | buyer: deal completed | main | 5,188 | 2,623 | 4,701 | 1.195 | 1.255 | 0.95 | 0.093 | -0.474 | 0 |
| Mergers and acquisitions | target: deal announced (8-K 1.01 before the deal filing) | main | 4,592 | 4,343 | 4,576 | 3.549 | 1.255 | 2.83 | 3.026 | -0.237 | 4,592 |
| Mergers and acquisitions | target: deal completed | main | 7,540 | 7,506 | 15 | 0.918 | 1.255 | 0.73 | 2.377 | -4.576 | 0 |
| Mergers and acquisitions | target: merger proxy filed | main | 4,970 | 4,655 | 4,941 | 0.836 | 1.255 | 0.67 | -0.046 | -0.739 | 0 |
| Mergers and acquisitions | target: tender offer filed | main | 868 | 801 | 842 | 0.998 | 1.255 | 0.80 | 0.250 | -0.368 | 0 |
| Leadership changes | any officer or director change (8-K 5.02) | cross-check | 238,542 | 11,199 | 229,055 | 1.326 | 1.255 | 1.06 | -0.194 | -0.848 | 0 |
| Leadership changes | CEO exit (effective immediately) | main | 4,507 | 3,142 | 4,360 | 1.701 | 1.255 | 1.36 | -0.249 | -1.274 | 0 |
| Leadership changes | CEO exit (other wording) | main | 31,177 | 8,032 | 29,620 | 1.384 | 1.255 | 1.10 | -0.261 | -0.818 | 0 |
| Leadership changes | CFO exit (effective immediately) | main | 879 | 713 | 863 | 1.782 | 1.255 | 1.42 | -0.312 | -1.819 | 0 |
| Leadership changes | CFO exit (other wording) | main | 8,670 | 4,209 | 8,560 | 1.268 | 1.255 | 1.01 | -0.333 | -0.731 | 0 |
| Capital structure breaks | dividend cut of 25% or more | main | 2,019 | 1,466 | 1,998 | 1.337 | 1.255 | 1.07 | -0.128 | -1.137 | 0 |
| Capital structure breaks | dividend stopped (no payment for 200 days) | main | 1,173 | 1,076 | 1,158 | 1.700 | 1.255 | 1.35 | -0.356 | -1.274 | 0 |
| Capital structure breaks | first dividend | main | 1,639 | 1,639 | 1,618 | 1.269 | 1.255 | 1.01 | 0.449 | -0.748 | 0 |
| Capital structure breaks | new share offering | main | 4,068 | 2,491 | 4,049 | 2.905 | 1.255 | 2.31 | -0.789 | -1.769 | 0 |
| Capital structure breaks | new share offering | main | 24,583 | 3,889 | 24,527 | 1.948 | 1.255 | 1.55 | -1.128 | -1.295 | 0 |
| Accounting and legal trouble | auditor change (8-K 4.01) | main | 10,739 | 5,007 | 9,851 | 1.669 | 1.255 | 1.33 | -0.424 | -1.936 | 0 |
| Accounting and legal trouble | auditor change, pre-2004 item | main | 6,818 | 3,567 | 5,029 | 1.820 | 1.255 | 1.45 | -0.311 | -1.692 | 0 |
| Accounting and legal trouble | delisted by the exchange or regulator | main | 1,079 | 1,079 | 0 | 6.945 | 1.255 | 5.53 |  |  | 0 |
| Accounting and legal trouble | delisting or listing-rule notice (8-K 3.01) | main | 25,372 | 7,763 | 21,215 | 2.447 | 1.255 | 1.95 | -1.287 | -3.460 | 0 |
| Accounting and legal trouble | late annual report notice (NT 10-K) | main | 9,033 | 4,516 | 8,888 | 2.123 | 1.255 | 1.69 | -0.809 | -2.650 | 0 |
| Accounting and legal trouble | late quarterly report notice (NT 10-Q) | main | 13,230 | 4,753 | 13,027 | 1.888 | 1.255 | 1.50 | -0.534 | -3.509 | 0 |
| Accounting and legal trouble | restatement: past results no longer reliable (8-K 4.02) | main | 5,029 | 3,173 | 4,851 | 1.481 | 1.255 | 1.18 | -0.575 | -0.983 | 0 |
| Distress and restructuring | bankruptcy or receivership (8-K 1.03) | main | 3,130 | 1,721 | 1,541 | 6.591 | 1.255 | 5.25 | -4.072 | -6.063 | 0 |
| Distress and restructuring | debt default or acceleration trigger (8-K 2.04) | main | 3,255 | 1,855 | 2,847 | 2.256 | 1.255 | 1.80 | -1.297 | -2.742 | 0 |
| Distress and restructuring | delisted after bankruptcy or liquidation | main | 3,349 | 3,349 | 0 | 4.481 | 1.255 | 3.57 |  |  | 0 |
| Distress and restructuring | layoffs, closures or exit costs (8-K 2.05) | main | 7,567 | 2,952 | 7,447 | 1.836 | 1.255 | 1.46 | -0.563 | -1.081 | 0 |
| Activist stakes | 13D stake (Sharadar code 35, inferred) | cross-check | 156,446 | 13,910 | 135,280 | 1.583 | 1.255 | 1.26 | 0.020 | -1.198 | 0 |
| Activist stakes | 13D stake of 5% or more | main | 21,147 | 8,973 | 20,889 | 1.705 | 1.255 | 1.36 | 0.297 | -1.203 | 0 |
| Activist stakes | 13D stake of 5% or more | main | 1,611 | 1,254 | 1,556 | 2.176 | 1.255 | 1.73 | 0.140 | -2.259 | 0 |

## Gaps

- Regulation: agencies not mapped to an industry (rules kept, role unmapped): Personnel Management Office (203), Small Business Administration (164), Homeland Security Department (151), Social Security Administration (148), Occupational Safety and Health Administration (140), State Department (132), Farm Credit Administration (124), Employment and Training Administration (99), General Services Administration (90), Justice Department (79)
- Sector moves wait for French's data, which ends 2026-10-30: Geopolitical shocks 3, Trade and tariff actions 7, Elections and policy shocks 2, Energy and commodity supply shocks 3, Major regulatory actions 45 events have no full set of windows yet.
- Company filings not tied to a stock: late quarterly report notice (NT 10-Q): no listed company 56,007, late annual report notice (NT 10-K): no listed company 30,817, 13D stake of 5% or more: no listed company 18,751, leadership: no listed company 9,832, new share offering: under 60 days of trading before (IPO) 5,110, new share offering: no listed company 2,457, 13D stake of 5% or more: ambiguous 2,408, merger proxy: no listed company 1,978, target: tender offer filed: no listed company 907, target: tender offer filed: ambiguous 750, leadership: ambiguous 8, merger proxy: ambiguous 5
- Filing times: Sharadar and EDGAR search give filing dates only, so the main company window is days 0 and 1, which covers filings after the 4 PM close.
- Merger announcements are picked out by the deal filing that follows them: the 8-K was public that day, but choosing it uses a later filing (flagged later_filing).
- OPEC meeting dates are not in v1 (agreed Nov 27); energy shocks are big oil moves.
- SEC enforcement actions are not in v1 (names only, no company numbers).

## Notes

- Geopolitical risk index: 1985-01-01 to 2026-12-21, column GPRD.
- Trade actions are dated on the signing day for presidential documents (the White House releases the text that day) and the publication day for USTR notices.
- Regulation: 1 rules scheduled for publication after 2026-12-26 left for the next pull.
