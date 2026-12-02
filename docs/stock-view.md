# Stock view: the answer line and the three cards

Built 2026-12-02 for the Basic launch task "Stock view". Code: `scripts/stock_view.py`. It runs on the runner after the company measures every Saturday; per-company views stay there (`raw/stock_view/`), and only counts are committed (`data/company/stock_view/VIEW_CHECK.md`).

## What a stock shows

Each company gets one answer line and three cards. User-facing text follows the wording doc of Dec 2: the macro pillar is called "economy". The fourth pillar, events, is the "Upcoming dates" task and has an empty slot for now.

**Answer line,** for example:

- "Mixed readings: in line with its peers, with a strong economy headwind but an industry tailwind."
- "The readings lean unfavorable: below its peers, with an economy headwind and a steady industry."
- "The readings lean favorable: well above its peers, with steady economy and industry conditions."

**Economy card (the macro pillar):** a label (Strong tailwind, Tailwind, Neutral, Headwind, Strong headwind), score, range and confidence, and the group's two strongest reactions in words: "Interest rates: rising, which hurts this group", or "US dollar: steady now; this group gains when it strengthens".

**Industry card:** the same label scale, read for the company's broad group ("Read for Retail and wholesale"), the scored factors with their scores, and the factors not scored yet.

**Company card:** a peer label (Well above, Above, In line with, Below, Well below peers), score, range and confidence, with strengths (factor readings in the top two fifths) and weaknesses (bottom two fifths), and factors without enough data.

## How each pillar becomes a score

All on −3 to +3.

| Pillar | Score | Confidence |
|---|---|---|
| Macro | 3 × Σ(exposure × reading) ÷ Σ\|exposure\| over rates, inflation, spending and the dollar ([stock mapping](stock-mapping.md)) | Lowest among the factors the group reacts to most |
| Industry | 3 × Σ score ÷ Σ exposure over the scored industry factors (each score is already exposure × reading) | Lowest among the heaviest scored factors |
| Company | The company run's score against its peers, unchanged | The company run's |

Ranges add up the factor ranges with the same scaling. Labels: ±1.5 and beyond is "Strong" or "Well", ±0.5 to ±1.5 is the plain word, in between is Neutral or In line.

## The answer line

1. **Which pillars count.** Only pillars at Medium confidence or better reach the answer line. A Low pillar still shows on its card with its confidence.
2. **The lean.** Only pillars that reach the line and point one way (at least 0.5 either side) count, so a steady pillar doesn't pull a strong one toward zero. All one way: "The readings lean favorable" or "The readings lean unfavorable". Both ways: their average decides when it is at least 1 either side; otherwise "Mixed readings". None pointing either way: "Neutral readings". No pillar reaching the line: no opening words.
3. **The words.** The company's peer label ("below its peers"), then economy and industry conditions: both steady, both the same way ("economy and industry headwinds"), one way and one steady, or opposite ("an economy headwind but an industry tailwind"). A company the peer comparison didn't reach reads "too little reliable data to compare with its peers"; one with no score reads "not compared with peers".

Pillars count equally (`WEIGHTS` in the script).

## Kept apart from the data source

`build_view(company, link)` takes one company's row and its group link and returns the view; it reads no files. The script feeds it from `raw/company_results/`, but any source that writes the same company columns works (`--company-results`), so a buyer-owned data account changes nothing here.

The company calls (decided Dec 2: the capex measures on, owner signals out of the score, the stricter pass rule) change only the company run's output; the view takes whatever company score and factor readings it gets, and leaves factors that are out of the score off the company card.

## Choices made, open to change

1. **Low-confidence pillars stay off the answer line.** Today the macro pillar reaches it for groups with a clear rates reaction, the industry pillar mostly doesn't (most industry factors are Low), and about a third of companies are Low on the company pillar.
2. **Steady pillars don't dilute the lean.** A company well above its peers in steady conditions leans favorable, not neutral.
3. **Equal weights** for company, macro and industry.

## Limits

- **Not tested against returns.** Nothing yet checks that "leans unfavorable" goes with weaker returns.
- **Industry is read for the 12 broad groups,** so Retail and Wholesale share one industry card.
- **No events pillar yet.**
