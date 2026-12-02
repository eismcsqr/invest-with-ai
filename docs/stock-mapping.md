# Stock mapping: linking each company to its macro and industry readings

Built 2026-12-02 for the Basic launch task "Stock mapping". Code: `scripts/stock_mapping.py`, with the group table in `config/french48_groups.csv`. Results: [`results/stock_mapping/`](../results/stock_mapping/), refreshed every Saturday after Macro now.

## Why

The company run scores 5,499 companies against their peers, the industry run scores French's 12 groups, and Macro now says which way each macro factor is moving. Nothing tied a company to the other two. This does, through the two group labels every company already carries:

- **Detailed group:** Sharadar's French industry field, his 48 groups by name (Retail, Steel, Banks …).
- **Broad group:** French's 12 groups, from the company's SIC code.

`config/french48_groups.csv` turns each of the 48 names into its French 49 code and its usual broad group. 139 companies have no detailed group; they link through their broad group alone.

## Macro: how each group reacts, and what that means today

The scorecard covers 10 company types only, so the link uses the measured reactions instead: the factor tests' slope for each group, relative to the market.

**Exposure, −3 to +3.** No clear reaction (the 95% range crosses zero) is 0. Otherwise the slope is scaled against the largest clear slope among the 12 groups for that factor, rounded, at least 1 and at most 3. Confidence is the test's.

**Rates use the finer test where it speaks.** Rates were also tested on French's 49 groups. Where a company's detailed group has a clear 49-group result, that is its exposure (Retail −3, Packaging −3, Rubber and plastics −3, Gold −3, Steel −2, Autos −2, Ships +3). Otherwise it falls back to its broad group's result, with confidence capped at Medium, and Low when the 49-group slope points the other way. Inflation, spending and the dollar were only tested on the 12 groups.

**Inflation confidence is capped at Medium,** because its surprise measure is a free stand-in for consensus forecasts.

**Effect now = exposure × reading.** The range takes the reading's range, and a smaller exposure when confidence is below High (Medium: one step less; Low: down to zero), the same rule as the industry run.

### Exposures from the tests

| Factor | Clear reactions (French 12) |
|---|---|
| Interest rates | Durables −3, Retail and wholesale −2, Other −1 |
| Inflation | Business equipment −2, Healthcare +3 |
| Consumer spending | Durables +2, Manufacturing +2, Retail and wholesale +2, Other +1, Utilities −3, Healthcare −3 |
| US dollar | Energy −3, Chemicals −2, Utilities −2, Staples −1, Manufacturing −1, Other −1, Business equipment +2, Retail and wholesale +1 |

### What it shows on Dec 1

Rates are the one clear macro force (+1, High), so the groups hurt by rising rates carry a clear macro headwind: Retail, Packaging, Rubber and plastics and Gold (−3), Steel, Autos, Wholesale, Personal services and Restaurants (−2), and Entertainment, Construction, Mining and Transportation (−1, Medium). Ships and railcars is the one rate winner (+3).

Inflation, spending and the dollar read 0 today with an upward lean, so their effects are 0 with ranges toward their exposure: for example Energy's dollar effect is 0, range −3 to 0.

## Industry

A company takes its broad group's row from `results/industry_run/scores.csv`: score, range and confidence for the three factors scored so far (demand cycle, capacity cycle, coping with shocks), and the reason for the three that aren't (competition, regulation, technology shifts). The 48 detailed groups have no industry readings of their own yet.

## Files

- `macro_exposure.csv`: exposure, slope and range for each 12-group factor and each 49-group rates result.
- `group_links.csv`: each of the 48 detailed groups (at its usual broad group), plus each broad group for companies with no detailed group, with its macro exposures, effects, ranges and confidence, and its scored industry factors.

Everything here is group-level. The per-company join runs on the runner (`scripts/stock_view.py`), because company results stay off the public repo.

## Limits

- **A company can sit in a different broad group than its detailed group usually does,** because the broad group comes from its own SIC code. The link follows the company's own broad group, and its detailed group only for rates.
- **Exposures are group averages.** A company's own sensitivity can differ; a per-company measure needs daily prices against the same event days, which is possible from the Sharadar prices on the runner but not built.
- **No measured check of the effects.** Whether today's effect goes with the group's next months is not tested yet.
