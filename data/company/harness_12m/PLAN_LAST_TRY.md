# Last test try (try 10 of 10): evals and pass bar, written before any run

Written: 2026-12-23, before the free dry run (scripts/grades_last_try_check.py)
and before the locked quarters are opened for this design. Nothing below may
change after the dry run's results are seen, except picking which design goes
forward by rule 2.

## Why the first letter-grade test failed (try 9, REPORT_GRADES.md)

1. Bars were set across every tech filer in a peer group, small ones
   included, so large companies crowded into the top: 42% of the 81 got A+ or
   A and 9% got C or D. The gap between top and bottom grades then rested on a
   handful of names (one D group averaged +45%).
2. Fixed bars drift: the share of companies in each grade moves with the
   market, so the locked years (2023 to 2025, the AI rally) graded a different
   mix than the development years did.
3. The Strategy word counts ran backwards inside the 81 (rank order -0.061),
   and Financials and Valuation did nothing there (about 0.00).
4. Nine locked quarter ends of overlapping 12-month returns hold about three
   years of independent evidence, so inside the 81 only a rank order near
   +0.14 can be told from zero.

## Dry run (free, no try)

- Development quarters only (quarter ends before 2023-09-30). The script
  refuses any later quarter.
- Inside development: a pick window (2011-12-31 to 2017-06-30) and a check
  window (2018-06-30 to 2023-06-30), four quarters apart so no 12-month
  return overlaps. Bars and measure choices come from the pick window only;
  each design is judged on the check window, the way the last try will set
  bars on development years and be judged on locked years.
- Designs (bars x signals), fixed now:
  - Reference: try 9 (bars across all tech filers in each group, all 19 measures).
  - Peer bars, all measures: bars set within each peer group, where a peer
    group is one of the eight tech groups split into thirds by market value on
    each date (large companies are graded only against large companies).
  - Peer bars, no word counts: the same, without the eight Strategy word-count
    measures (opportunistic insider buying stays).
  - Peer bars, picked measures: the same, keeping only measures whose rank
    order with the outcome is above zero in the pick window both across tech
    filers and inside the 81 as they were.
  - Curve, no word counts: grades by position inside each peer group on each
    date (top 10% A+, next 20% A, middle 40% B, next 20% C, bottom 10% D).
  - Curve, picked measures.
- Today's Basic peer-comparison score is shown beside them as a reference.

## Rule 1: is any design worth the last try?

On the check window, a design qualifies when all hold:
- across tech filers: rank order of overall points at least +0.05 with its
  range above zero, and A+ and A minus C and D above zero with its range above
  zero;
- inside the 81 as they were: rank order and the A+ and A minus C and D gap
  both not below zero on average.

If none qualifies, the recommendation is to keep the last try and start a
forward record instead (grade new quarters as they come and check them a year
later), since a try on a design that fails in development would most likely
be wasted.

## Rule 2: which design goes forward

Among qualifying designs, the one with the highest check-window rank order
inside the 81 as they were; ties (within 0.01) go to the simpler design
(fewer measures, then bars before curve).

## Pass bar for the last try (locked quarters, 2023-09-30 to 2025-09-30)

Bars and measure choices refit on all development quarters, then fixed.
The try passes when all hold:
1. Across tech filers: A+ and A minus C and D above zero across its range.
2. Across tech filers: rank order of overall points above zero across its range.
3. Inside the 81 as they were: A+ and A minus C and D not below zero on average,
   and rank order not below zero on average.
4. Development (all 47 quarters): A+ and A minus C and D across tech filers
   above zero.

Reported beside the verdict, not part of it: the same numbers with a range
widened for ten tries (99.5%), today's MVP list, the S&P 500 comparison, and
grade shares.

## What a pass or a fail would mean

- Pass: the grades sorted tech stocks better than chance over 2023 to 2025,
  and did not run backwards inside the 81. It does not show the grades pick
  winners among the 81; nine quarters can't show that. After ten tries, a
  pass is promising, not proven: the grades would go on the site only as
  labelled peer grades with their track record, and a forward record decides
  the rest.
- Fail: no more tests on these years (all ten tries spent). The site keeps
  today's peer comparison, and any new score is judged only on new quarters
  as they arrive (the first quarter no try has touched ends 2025-12-31; its
  12-month result is known in early January 2027).

## Locked years are not fully fresh

Each earlier try looked at the same nine locked quarters, so we already know
some broad facts about them (big AI winners led; cheap stocks lagged; today's
Basic score was the only one above zero inside the 81). The design here is
chosen from development years only by the rules above, but that knowledge is
a reason to treat a pass with care.
