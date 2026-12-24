# Views lane: whose forward claims came true (phase 4)

Run: 2026-12-24. Code: scripts/views_signals.py and scripts/score_views.py. Source: free SEC filings only: 49,100 earnings releases from 2009 on, 27,490 of them quoting a named chief executive, and quarterly revenue as first reported to SEC. Claims are revenue guidance for the quarter in progress, read by fixed rules (no language model).

## Claims

10,628 guidance ranges read; 7,828 matched to a reported quarter. Beat 51%, met 35%, missed 14%. Median reported revenue against the middle of the range: +1.7%.

## Shortlist: chief executives with 8+ claims and 3+ in each half (before and from 2019), most reliable first

| Chief executive | Company | Claims | Met or beaten | Before 2019 | From 2019 | Median vs middle | Promotional words per 1,000 |
|---|---|---|---|---|---|---|---|
| Archie Black | SPS COMMERCE, INC. | 48 | 100% | 100% (29) | 100% (19) | +1.5% | 0.12 |
| Fermi Wang | AMBARELLA, INC. | 43 | 100% | 100% (12) | 100% (31) | +1.0% | 0.02 |
| Matthijs Glastra | NOVANTA INC. | 33 | 100% | 100% (6) | 100% (27) | +2.0% | 0.02 |
| Mark Jagiela | TERADYNE, INC. | 29 | 100% | 100% (17) | 100% (12) | +4.0% | 0.02 |
| Brian Halligan | HubSpot, Inc. | 25 | 100% | 100% (15) | 100% (10) | +4.5% | 0.06 |
| Rob Bernshteyn | Coupa Software Inc | 23 | 100% | 100% (8) | 100% (15) | +7.7% | 0.05 |
| Aneel Bhusri | WORKDAY, INC. | 22 | 100% | 100% (12) | 100% (10) | +11.8% | 0.03 |
| Brent Lang | VOCERA COMMUNICATIONS, INC. | 18 | 100% | 100% (13) | 100% (5) | +4.9% | 0.03 |
| Howard Lerman | Yext, Inc. | 18 | 100% | 100% (6) | 100% (12) | +1.9% | 0.08 |
| Bill Wagner | LOGMEIN, INC.; Semrush Holdings, Inc. | 16 | 100% | 100% (9) | 100% (7) | +0.9% | 0.11 |
| Devin Wenig | eBay Inc. | 15 | 100% | 100% (12) | 100% (3) | +0.8% | 0.02 |
| Simon Biddiscombe | MobileIron, Inc.; QLOGIC CORP | 14 | 100% | 100% (7) | 100% (7) | +1.2% | 0.11 |
| Alex Davern | NATIONAL INSTRUMENTS CORPORATION | 13 | 100% | 100% (8) | 100% (5) | +0.0% | 0.08 |
| Dean Stoecker | ALTERYX, INC. | 12 | 100% | 100% (5) | 100% (7) | +8.2% | 0.06 |
| Juergen Stark | TURTLE BEACH CORPORATION | 9 | 100% | 100% (6) | 100% (3) | +14.5% | 0.32 (high) |
| Jeff Bezos | AMAZON.COM, INC. | 47 | 98% | 97% (37) | 100% (10) | +3.6% | 0.25 (high) |
| Aaron Levie | Box, Inc. | 46 | 98% | 100% (14) | 97% (32) | +1.0% | 0.04 |
| Marc Benioff | Salesforce, Inc. | 51 | 98% | 100% (26) | 96% (25) | +1.4% | 0.14 (high) |
| Robert J. Willett | COGNEX CORP | 42 | 98% | 96% (25) | 100% (17) | +3.2% | 0.01 |
| Ford Tamer | INPHI CORPORATION; Lattice Semiconductor Corp | 38 | 97% | 95% (21) | 100% (17) | +0.8% | 0.07 |

Do records carry forward? Across the 56 chief executives with claims in both halves, rank correlation of the share met or beaten before 2019 and from 2019: +0.33.
Promotional talk against reliability, across 208 chief executives: rank correlation +0.01 (below zero means the more promotional miss more).

## Names you may know

| Chief executive | Claims | Met or beaten | Before 2019 | From 2019 | Promotional words per 1,000 |
|---|---|---|---|---|---|
| Jensen Huang | 37 | 89% | 71% (7) | 93% (30) | 0.27 |
| Lisa Su | 16 | 88% |  (0) | 88% (16) | 0.12 |
| Satya Nadella | no revenue guidance read in releases quoting them | | | | |
| Hock Tan | 24 | 100% |  (0) | 100% (24) | 0.04 |
| Marc Benioff | 51 | 98% | 100% (26) | 96% (25) | 0.14 |
| Andy Jassy | 21 | 100% |  (0) | 100% (21) | 0.06 |
| Jeff Bezos | 47 | 98% | 97% (37) | 100% (10) | 0.25 |
| Mark Zuckerberg | 1 | 100% |  (0) | 100% (1) | 0.02 |
| Sundar Pichai | no revenue guidance read in releases quoting them | | | | |
| Tim Cook | 3 | 100% | 100% (3) |  (0) | 0.52 |
| Arvind Krishna | 1 | 100% |  (0) | 100% (1) | 0.07 |
| Pat Gelsinger | 5 | 40% | 100% (2) | 0% (3) | 0.09 |
| Michael Dell | no revenue guidance read in releases quoting them | | | | |
| Safra Catz | no revenue guidance read in releases quoting them | | | | |
| Frank Slootman | 1 | 100% | 100% (1) |  (0) | 0.00 |
| Jayshree Ullal | no revenue guidance read in releases quoting them | | | | |
| Shantanu Narayen | no revenue guidance read in releases quoting them | | | | |
| Chuck Robbins | 3 | 100% |  (0) | 100% (3) | 0.05 |
| Cristiano Amon | no revenue guidance read in releases quoting them | | | | |
| Sanjay Mehrotra | no revenue guidance read in releases quoting them | | | | |

## Does it matter for the stock? (development quarters only, no try)

Rank correlation of each signal known on the date with the 12-month return against all tech filers.

| Signal | Share of tech filers with it | All tech filers | Range | The 81 as they were | Range | Quarters inside the 81 | Companies a quarter inside the 81 |
|---|---|---|---|---|---|---|---|
| Credibility: share of the last claims met or beaten | 27% | +0.038 | -0.003 to +0.090 | +0.166 | +0.115 to +0.262 | 15 | 37 |
| Last surprise: reported revenue against the guidance | 25% | -0.002 | -0.034 to +0.030 |  |  | 0 |  |
| Tone shift: confident minus cautious words, against the last release | 91% | +0.020 | +0.008 to +0.033 | +0.042 | +0.017 to +0.069 | 47 | 82 |
| Promotional talk (counted against) | 91% | +0.012 | -0.003 to +0.026 | -0.012 | -0.041 to +0.018 | 47 | 82 |

## Notes

- Only revenue guidance for the quarter in progress is scored; yearly guidance, margins and product claims are not yet read.
- Many companies, Apple and Alphabet among them, give no guidance in their releases, so their leaders have no record here.
- Industry leaders, experts, analysts on television, podcasts and social posts need dated transcripts; no free archive gives them in a form that can be scored yet.
- Records come from public SEC filings; no per-company Sharadar value is written.
