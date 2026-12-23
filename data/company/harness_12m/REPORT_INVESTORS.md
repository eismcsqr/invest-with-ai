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

| Investor | Buys | Average buy | Sells | Average sell | Buys minus sells |
|---|---|---|---|---|---|
| Scion Asset Management (Michael Burry) | fewer than 10 tech buys | | | | |
| Berkshire Hathaway (Warren Buffett) | fewer than 10 tech buys | | | | |
| ARK Investment Management (Cathie Wood) | fewer than 10 tech buys | | | | |
| Pershing Square (Bill Ackman) | fewer than 10 tech buys | | | | |
| Tiger Global | fewer than 10 tech buys | | | | |
| Coatue | 401 | +15.0% | 416 | +8.9% | +6.1% |
| Duquesne Family Office (Stanley Druckenmiller) | fewer than 10 tech buys | | | | |
| Baillie Gifford | fewer than 10 tech buys | | | | |
| Appaloosa (David Tepper) | fewer than 10 tech buys | | | | |
| Third Point (Dan Loeb) | fewer than 10 tech buys | | | | |
| Lone Pine Capital | fewer than 10 tech buys | | | | |
| Soros Fund Management | fewer than 10 tech buys | | | | |
| Renaissance Technologies | fewer than 10 tech buys | | | | |
| Fundsmith | fewer than 10 tech buys | | | | |
| Altimeter Capital (Brad Gerstner) | fewer than 10 tech buys | | | | |

## Insiders (group rule, not per person)

Companies with opportunistic net insider buying in the last 6 months minus the rest, development quarters: +4.5% (-1.8% to +11.1%), 47 quarters.

## Notes

- Analysts and banks: Finnhub's free plan keeps about 4 months of ratings, so no record can be scored yet; a paid history is the only route.
- 13F shows long US stock positions at quarter ends only: no shorts, no options, no trades inside the quarter, and it is public 45 days late.
- Skill is buys minus sells, so it takes out the market and the tech sector; an index fund scores near zero.
- Only investor-level summaries are written here; no per-company value.
