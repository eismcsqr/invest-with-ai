# What if model research (Dec 30 2026)

Research only; nothing here feeds the site. Results: `results/stocks.txt` (81 MVP stocks' own prices,
learning from about 18,000 US stocks; Sharadar data stays on the runner, only totals are kept) and
`results/groups.txt` (Kenneth French's industry groups). Every method is built only from days before the
days it is judged on.

Key results, ranges meant to hold 80% of later moves (aim 75 to 90%):

| Way | Year by year since 2010 | Years in aim | Since 2022 | Score vs today's way |
| --- | --- | --- | --- | --- |
| This stock's past days (today) | 76% | 9 of 17 | 70% | 0 |
| Similar stocks (cross-stock replay, scaled, calibrated) | 79% | 11 of 17 | 78% | +5% |
| Learning model (boosted trees, calibrated) | 79% | 14 of 17 | 76% | +5% |

- No method's middle result beat guessing no change (lean skill below zero everywhere).
- Last 7 years only: worse for every method. Counting recent years more (half-life 5 years): no better.
- Finer grouping (size bins, language-model tariff grades in `tariff_grades.csv`): no better overall;
  only 13 broad tariff days, all since 2018, swing more than usual.

Scenario mapping eval for "Describe it": `../what_if_llm/scenarios.json` (40 cases); open 7B model
35 of 40 right (`../what_if_llm_open/map_eval_open_model.json`).
