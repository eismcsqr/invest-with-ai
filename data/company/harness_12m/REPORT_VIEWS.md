# Views lane: whose forward claims came true (phase 4)

Run: 2026-12-23. Code: scripts/views_signals.py and scripts/score_views.py. Source: free SEC filings only: 48,912 earnings releases from 2009 on, 25,541 of them quoting a named chief executive, and quarterly revenue as first reported to SEC. Claims are revenue guidance for the quarter in progress, read by fixed rules (no language model).

## Claims

7,735 guidance ranges read; 6,060 matched to a reported quarter. Beat 50%, met 35%, missed 15%. Median reported revenue against the middle of the range: +1.6%.

## Shortlist: chief executives with 8+ claims and 3+ in each half (before and from 2019), most reliable first

| Chief executive | Company | Claims | Met or beaten | Before 2019 | From 2019 | Median vs middle | Promotional words per 1,000 |
|---|---|---|---|---|---|---|---|
| Archie Black | SPS COMMERCE, INC. | 43 | 100% | 100% (29) | 100% (14) | +1.5% | 0.12 |
| Matthijs Glastra | NOVANTA INC. | 33 | 100% | 100% (6) | 100% (27) | +2.0% | 0.02 |
| Aaron Levie | Box, Inc. | 28 | 100% | 100% (13) | 100% (15) | +1.3% | 0.04 |
| Aneel Bhusri | WORKDAY, INC. | 23 | 100% | 100% (13) | 100% (10) | +12.7% | 0.03 |
| Philippe Courtot | QUALYS, INC. | 20 | 100% | 100% (14) | 100% (6) | +0.7% | 0.20 (high) |
| Brent Lang | VOCERA COMMUNICATIONS, INC. | 19 | 100% | 100% (14) | 100% (5) | +5.0% | 0.03 |
| Bill Wagner | LOGMEIN, INC.; Semrush Holdings, Inc. | 16 | 100% | 100% (9) | 100% (7) | +0.9% | 0.11 |
| Devin Wenig | eBay Inc. | 15 | 100% | 100% (12) | 100% (3) | +0.8% | 0.02 |
| Alex Davern | NATIONAL INSTRUMENTS CORPORATION | 13 | 100% | 100% (8) | 100% (5) | +0.0% | 0.08 |
| Howard Lerman | Yext, Inc. | 9 | 100% | 100% (6) | 100% (3) | +1.5% | 0.08 |
| Jeff Bezos | AMAZON.COM, INC. | 47 | 98% | 97% (37) | 100% (10) | +3.6% | 0.25 (high) |
| Marc Benioff | Salesforce, Inc. | 52 | 98% | 100% (27) | 96% (25) | +1.4% | 0.14 (high) |
| Robert J. Willett | COGNEX CORP | 37 | 97% | 96% (25) | 100% (12) | +3.2% | 0.01 |
| Ford Tamer | INPHI CORPORATION; Lattice Semiconductor Corp | 35 | 97% | 94% (18) | 100% (17) | +0.7% | 0.07 |
| Daniel P. McGahn | AMERICAN SUPERCONDUCTOR CORP /DE/ | 41 | 95% | 94% (17) | 96% (24) | +8.1% | 0.02 |
| Ron Konezny | DIGI INTERNATIONAL INC. | 21 | 95% | 93% (14) | 100% (7) | +2.4% | 0.04 |
| Ron Nersesian | KEYSIGHT TECHNOLOGIES, INC. | 27 | 93% | 93% (15) | 92% (12) | +2.4% | 0.24 (high) |
| Oleg Khaykin | Viavi Solutions Inc. | 42 | 93% | 100% (11) | 90% (31) | +3.3% | 0.70 (high) |
| Seamus Grady | FABRINET | 34 | 91% | 100% (3) | 90% (31) | +3.4% | 0.00 |
| Juergen Stark | TURTLE BEACH CORPORATION | 14 | 93% | 90% (10) | 100% (4) | +15.6% | 0.32 (high) |

Do records carry forward? Across the 37 chief executives with claims in both halves, rank correlation of the share met or beaten before 2019 and from 2019: +0.10.
Promotional talk against reliability, across 132 chief executives: rank correlation -0.03 (below zero means the more promotional miss more).

## Names you may know

| Chief executive | Claims | Met or beaten | Before 2019 | From 2019 | Promotional words per 1,000 |
|---|---|---|---|---|---|
| Jensen Huang | 3 | 67% |  (0) | 67% (3) | 0.27 |
| Lisa Su | no revenue guidance read in releases quoting them | | | | |
| Satya Nadella | no revenue guidance read in releases quoting them | | | | |
| Hock Tan | 24 | 100% |  (0) | 100% (24) | 0.04 |
| Marc Benioff | 52 | 98% | 100% (27) | 96% (25) | 0.14 |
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
| Chuck Robbins | 2 | 100% |  (0) | 100% (2) | 0.05 |
| Cristiano Amon | no revenue guidance read in releases quoting them | | | | |
| Sanjay Mehrotra | no revenue guidance read in releases quoting them | | | | |

## Does it matter for the stock? (development quarters only, no try)

Rank correlation of each signal known on the date with the 12-month return against all tech filers.

| Signal | Share of tech filers with it | All tech filers | Range | The 81 as they were | Range |
|---|---|---|---|---|---|
| Credibility: share of the last claims met or beaten | 22% | +0.022 | -0.042 to +0.075 | +0.190 | +0.169 to +0.237 |
| Last surprise: reported revenue against the guidance | 20% | +0.017 | -0.027 to +0.057 |  |  |
| Tone shift: confident minus cautious words, against the last release | 91% | +0.020 | +0.007 to +0.033 | +0.042 | +0.017 to +0.069 |
| Promotional talk (counted against) | 91% | +0.012 | -0.003 to +0.026 | -0.012 | -0.041 to +0.018 |

## Notes

- Only revenue guidance for the quarter in progress is scored; yearly guidance, margins and product claims are not yet read.
- Many companies, Apple and Alphabet among them, give no guidance in their releases, so their leaders have no record here.
- Industry leaders, experts, analysts on television, podcasts and social posts need dated transcripts; no free archive gives them in a form that can be scored yet.
- Records come from public SEC filings; no per-company Sharadar value is written.
