# Company score test harness

Step 1 of the method test plan (Claude Doc "Company score: method test plan",
Dec 3): one pipeline that every way of scoring companies runs through, so
methods are compared on exactly the same companies, quarters and returns.

Numbers: `data/company/harness/HARNESS_REPORT.md`, rebuilt by
`.github/workflows/score-harness.yml`. Code: `scripts/score_harness.py`.
Offline check on made-up data: `tests/score_harness_sample.py` (runs in PR
checks). Only totals are committed; per-company scores and returns stay on
the runner.

## What it does

1. **Panel.** Every quarter end from Dec 2011, the Basic method on EDGAR
   fundamentals, run exactly as `scripts/basic_score_check.py` runs it:
   measure ranks, factor ranks and today's score for each peer-set company,
   S&P 500 membership on that date, and the next quarter's return relative to
   the company's detailed group median.
2. **Reproduction.** Today's score must match the published Basic check
   (`data/company/basic/basic_check.csv`: +1.37% all US filers, +0.12% S&P 500,
   top fifth minus bottom fifth over 59 quarters) to within 0.05 points before
   any method is compared. The run warns when it doesn't.
3. **Development quarters only.** Dec 2011 to Jun 2023 (47 quarter ends).
   The last 12 (Sep 2023 to Jun 2026) are locked. `--open-locked METHOD` opens
   them once, for one finalist against today's score; a second try is refused.
4. **Walk-forward.** A method scoring a quarter sees that quarter's ranks but
   never its returns, and returns only from two or more quarters back (fully
   known, with a one-quarter gap). Fitted methods skip the first 20 quarters.
5. **Measures.** Rank correlation (the main yardstick), top-minus-bottom
   spread, the five bands in order, stability from one quarter to the next,
   S&P 500 coverage and agreement with today's score; for all US filers and
   S&P 500 members; whole window and 2012-19 / 2020 on; 95% bootstrap ranges.
6. **Paired gains.** Each method minus today's score, quarter by quarter, with
   a Benjamini-Hochberg check at 10% across everything tried.
7. **Delisting stress.** The same results with -30% for every company that
   stopped trading during the quarter; the order of methods should hold.
8. **Test log.** `test_log.csv` keeps every run, so a winner's number of tries
   shows. Budget: 10 candidate configurations in development.

## Methods

Registered now: the plan's baselines (today's Basic score, capital use alone,
no signal). A candidate is a `Method` added to `CANDIDATES`: a function from a
`View` (that quarter's ranks, and `past()` for earlier quarters with returns)
to `{ticker: score}`. Next, per the plan: smooth ranks, z-scores and the two
settings (S&P peers, level only); then evidence weights and ridge; trees only
if ridge passes.
