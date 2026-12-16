# The Basic site

The public site is static HTML built once a week and published to a free
Cloudflare Pages address (`*.pages.dev`). It has no accounts, no sign-in, no
analytics and no server code.

## What's on it

- **Find a stock** (home): search and an A to Z list of the tech companies
  in the S&P 500 and Nasdaq-100 (the MVP list, 81 companies, Dec 12).
  Never ordered by score.
- **Stock pages** (`/stock/<TICKER>/`): the answer line and the indexes the
  company is in, then "What can move this stock" with three parts (Economy,
  Business outlook, Company), each showing its latest number first and the
  full reading behind a More link, the TradingView price chart, and Coming up
  (two dates, the rest behind See all dates). Redesign approved Dec 13 on the
  design canvas; the first view stays at or under 230 words. An
  empty, marked slot above the cards is kept for a possible overall stock
  score; nothing is built in it.
- **How it works, Terms, Privacy, Data sources** and a 404 page.

## Where the data comes from

All from free public sources; nothing from Sharadar.

| Part | Source | Script |
| --- | --- | --- |
| Company list | SEC ticker file (NYSE, Nasdaq, Cboe) | `scripts/site_scores.py` |
| Industry group | SIC code from SEC, mapped to French's 48 groups (`config/sic48_groups.csv`) | `scripts/site_scores.py` |
| Company vs. peers | SEC EDGAR financials, Basic method (growth, profitability, capital use; peers sized by revenue) | `scripts/site_scores.py`, `scripts/stock_view.py` |
| MVP list | `config/mvp_list.csv`: ticker, name, SEC number, group, indexes (S&P 500, Nasdaq-100), confidence. Built from `config/sp500.csv` and Wikipedia's Nasdaq-100 page (CC BY-SA); refresh by hand when members change. A blank SEC number is filled from SEC's ticker file | `scripts/site_scores.py` |
| Latest economy numbers | `data/fred/` (CPI, broad dollar index, 2-year yield, retail sales) | `scripts/build_site.py` |
| Business outlook | `results/industry_run/readings.csv` (BEA output and prices by group) | `scripts/build_site.py` |
| Economy and industry | committed group readings in `results/stock_mapping/` | weekly macro and industry workflows |
| Coming up | SEC filing dates, Fed and BLS calendars | `scripts/upcoming_dates.py` |
| Price chart | TradingView widget, loaded in the visitor's browser | `site/assets/price-chart.js` |

Per-company results stay on the GitHub runner: the repository is public, and
only the built pages are published.

## How it's published

`.github/workflows/site.yml` runs on Saturdays at 20:00 UTC, by hand, and on
pushes that change the site. On `main` it publishes the live site; on `claude/**` branches it publishes a
Cloudflare Pages preview at the branch's own address and leaves the live site
as it is. The build stops before publishing when fewer than 70 stock pages or
55 company scores come out, so the last good site stays up, and
`tests/site_checks.py` then checks the pages (MVP list only, sections,
indexes, first-view length).

**Visual check.** `tests/visual_check.py` opens pages in a real browser
(Chromium, through Playwright) at desktop (1440 px) and phone (390 px) widths,
stock pages in the light and dark palettes, saves a screenshot of each, and
fails on: sideways scroll, text cut off in a box that hides its overflow, the
TradingView price chart shorter than 330 px, not loaded, missing its chart
line or time-range buttons, hard to read (price text under 3:1 contrast with
what shows behind it) or sitting in a light box on a dark page, mini charts
under 60 px, broken images, and empty cards or sections. PR checks run it on
the sample site; every preview build runs it on the published preview and
puts the screenshots at `https://shots-<branch>.<project>.pages.dev/` (and as
a run artifact). A failure turns the check red, so a UI change can't be
merged past it.

`.github/workflows/site-check.yml` checks four times a day that the site
answers and that its data is under 9 days old; a failure emails the
repository's watchers. Pages also say "This week's update is late" by
themselves when their data is more than 9 days old.

## One-time setup

1. Cloudflare: create a free account, then an API token (My Profile, API
   Tokens, Create Custom Token) with one permission: Account, Cloudflare
   Pages, Edit. Note the Account ID (Workers and Pages overview).
2. GitHub, repository Settings, Secrets and variables, Actions, add the
   secrets `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. Recommended:
   `SEC_USER_AGENT`, a name and contact email that SEC asks automated
   clients to send.
3. Merge the site pull request, then run the Site workflow (Actions, Site,
   Run workflow). The first run creates the Pages project
   `invest-with-ai` (set the variable `CF_PAGES_PROJECT` for another name)
   and prints the address.
4. Add that address as the repository variable `SITE_URL`, so the site check
   starts watching it.

## Build locally

```
python tests/site_sample.py /tmp/sample          # made-up companies, no network
python scripts/build_site.py --scores /tmp/sample/company_scores_2026-11-28.csv \
  --out dist --min-pages 1 --min-scored 1
```
