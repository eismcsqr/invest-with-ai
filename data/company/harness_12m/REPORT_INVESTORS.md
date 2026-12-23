# Actions lane: investors' tech calls (phase 3)

Run: 2026-12-23. Code: scripts/score_investors.py. Source: 13F holdings in the licensed data (83,913,066 rows, 13,369 investors). Calls: a new tech position or units up 25% or more is a buy; a closed position or units down 25% or more is a sell. Skill each quarter: the average 12-month return against all tech of the buys minus that of the sells, from the first quarter end after the 13F was public. Development years only; the locked quarters are not read.

Older half (pick): decisions 2013-12-31 to 2018-06-30. Newer half (check): 2018-09-30 to 2023-06-30. An investor needs 8 or more quarters with at least 2 buys and 2 sells in each half. 67,580 investor-quarters had enough calls.

## Does a good record hold up?

| | Investors | Newer-half skill (average) | Share positive in newer half |
|---|---|---|---|
| Strong older record (t 2 or more) | 2 | +3.8% | 100% |
| Everyone else | 1,054 | +0.3% | 52% |

Passed both halves: 2 of 1,056 eligible investors. By luck alone (sign-flip check, 200 runs): 0.2.

## Shortlist: passed both halves, best newer half first

| Investor | Older quarters | Older skill | Older t | Newer quarters | Newer skill | Newer t | Calls a quarter |
|---|---|---|---|---|---|---|---|
| BECKCA | 9 | +16.8% | 2.4 | 17 | +7.5% | 0.4 | 10 |
| CONNAB | 9 | +21.7% | 2.8 | 14 | +0.1% | 0.0 | 9 |

## Names you may know

Every tech call in development years, pooled, with no minimum per quarter (12-month return against all tech filers).

| Investor | Buys | Sells | Buys minus sells | Older half (quarters) | Newer half (quarters) |
|---|---|---|---|---|---|
| Scion Asset Management (Michael Burry) | 16 | 19 | +13.0% | -48.7% (1) | -21.7% (4) |
| Berkshire Hathaway (Warren Buffett) | 332 | 292 | -4.1% | +0.3% (14) | -0.4% (35) |
| ARK Investment Management (Cathie Wood) | 546 | 286 | -0.1% | +15.2% (5) | -2.2% (20) |
| Pershing Square (Bill Ackman) | fewer than 10 tech buys | | | | |
| Tiger Global | 192 | 261 | -2.4% | +8.0% (18) | +5.1% (20) |
| Coatue | 401 | 416 | +6.1% | -7.4% (19) | +4.3% (20) |
| Duquesne Family Office (Stanley Druckenmiller) | 256 | 263 | +5.9% | -7.1% (17) | +7.0% (20) |
| Baillie Gifford | fewer than 10 tech buys | | | | |
| Appaloosa (David Tepper) | 87 | 86 | +5.7% | +7.5% (16) | +0.2% (8) |
| Third Point (Dan Loeb) | fewer than 10 tech buys | | | | |
| Lone Pine Capital | fewer than 10 tech buys | | | | |
| Soros Fund Management | 668 | 619 | -3.3% | -2.6% (19) | -3.7% (20) |
| Renaissance Technologies | 343 | 303 | -1.2% | -4.2% (30) | -5.5% (37) |
| Fundsmith | 54 | 25 | -9.4% | -16.0% (2) | -8.0% (6) |
| Altimeter Capital (Brad Gerstner) | 125 | 113 | +12.8% | +11.3% (16) | +27.6% (17) |

## Insiders (group rule, not per person)

Companies with opportunistic net insider buying in the last 6 months minus the rest, development quarters: +4.5% (-1.8% to +11.1%), 47 quarters.

## Notes

- Analysts and banks: Finnhub's free plan keeps about 4 months of ratings, so no record can be scored yet; a paid history is the only route.
- 13F shows long US stock positions at quarter ends only: no shorts, no options, no trades inside the quarter, and it is public 45 days late.
- Skill is buys minus sells, so it takes out the market and the tech sector; an index fund scores near zero.
- Only investor-level summaries are written here; no per-company value.
