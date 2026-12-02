# Macro now: which way each macro factor is moving

Built 2026-12-02 for the Basic launch task "Macro now". Code: `scripts/macro_now.py`. Results: [`results/macro_now/`](../results/macro_now/RESULTS.md), refreshed every Saturday by the macro data pull.

## Why

The macro scorecard and the factor tests say how strongly a group reacts when a factor moves: its exposure. Nothing said which way the factors are moving now, so no exposure could be called a headwind or a tailwind. This adds a current reading for each of the four factors. A group's effect is exposure × reading, on the same −3 to +3 scale as the other pillars.

## Readings on Dec 1, 2026

| Factor | Reading | Range | Confidence | What the data shows |
|---|---|---|---|---|
| Interest rates | +1, rising | +1 | High | The 2-year yield rose 68 bp over 6 months (89th percentile of the last 20 years) and 46 bp over 3 months (90th) |
| Inflation | 0, on its trend | 0 to +1 | Medium | Core CPI has come in about on its trend over 6 months (35th percentile), but the last 3 months ran hot (88th). All-items CPI is up 4.1% over the year |
| Consumer spending | 0, on its trend | 0 to +1 | Medium | Retail sales on trend over 6 months (56th), strong over 3 months (82nd). Real spending up 2.5% over the year |
| US dollar | 0, steady | 0 to +1 | Medium | Up 3.0% over 6 months (74th), up 2.9% over 3 months (84th) |

So today the one clear macro force is rising rates. The other three lean up over the last 3 months, which the ranges show, but not enough over 6 months to count.

## The rule

Each factor gets one measure of its move over the last 6 months, ranked against the same measure over the last 20 years (240 months):

- **Top fifth:** +1, the factor is moving up unusually.
- **Bottom fifth:** −1, moving down unusually.
- **In between:** 0, no unusual move.

"Up" has the same sign as the factor tests, so reading × exposure gives the right direction: rates up, inflation hotter than its trend, spending stronger than its trend, dollar stronger.

| Factor | Measure | Why this one |
|---|---|---|
| Interest rates | Change in the 2-year Treasury yield over 6 months (monthly averages) | The rates test measured reactions to 2-year yield moves on Fed days |
| Inflation | Average core CPI surprise over the last 6 months, from first prints: each month's change minus its average over the prior 12 months | The same surprise the inflation test used |
| Consumer spending | Average retail sales surprise over the last 6 months, from first prints, built the same way | The spending test used retail sales release days |
| US dollar | Change in the broad trade-weighted dollar over 6 months (monthly averages) | The dollar test measured reactions to monthly dollar moves |

**Range and confidence.** The same measure over 3 months is the cross-check. The range takes in the cross-check's band, and the next band when the main value is within 5 points of a band edge (the industry pillar's rule). Confidence is High when the main value sits clear of an edge and the cross-check agrees, Medium when one of the two holds, Low when neither does or a series is stale.

**Context, not scored.** Each factor also shows a level (the yield, inflation over a year, real spending growth over a year, the dollar over a year), because a reader will ask "but inflation is 4%". The reading is about the move, because the exposures were measured as reactions to moves.

**History.** `reading_history.csv` holds every month's reading since 1986 (dollar since 2016), each ranked only against the 20 years before it. Over that history a factor reads +1 or −1 about 25 to 45% of the time.

## Choices made, open to change

1. **6 months, not 3.** A 3-month window would read inflation, spending and the dollar as +1 today. Six months keeps the overview from flipping week to week; the 3-month move still shows in the range.
2. **Moves, not levels.** Rates at 4.7% are high for the last 20 years (94th percentile) but the reading is about the rise. Levels are shown as context.
3. **Current data for rates and the dollar, first prints for inflation and spending.** First prints are what the market saw, and are what the tests used.

## Limits

- **No measured check of the readings.** The exposures are measured; whether "rates rising over 6 months" goes with weaker returns for rate-hurt groups over the next months isn't tested yet.
- **The dollar's history starts in 2006** (the current index), so its 20-year rank uses about 19 years.
- **Inflation exposures are still mostly unverified** (score review), so an inflation effect on a stock rests on weak evidence even when the reading is clear.
