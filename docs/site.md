# The Basic site

The public site is static HTML built once a week and published to a free
Cloudflare Pages address (`*.pages.dev`). It has no accounts, no sign-in, no
analytics and no server code.

## What's on it

- **Find a stock** (home): search and an A to Z list of S&P 500 companies.
  Never ordered by score.
- **Stock pages** (`/stock/<TICKER>/`): the answer line, then the economy,
  industry and company cards, the TradingView price chart and Coming up. An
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
| S&P 500 list | `config/sp500.csv`, a snapshot of Wikipedia's list (CC BY-SA); refresh by hand when members change | |
| Economy and industry | committed group readings in `results/stock_mapping/` | weekly macro and industry workflows |
| Coming up | SEC filing dates, Fed and BLS calendars | `scripts/upcoming_dates.py` |
| Price chart | TradingView widget, loaded in the visitor's browser | `site/assets/price-chart.js` |

Per-company results stay on the GitHub runner: the repository is public, and
only the built pages are published.

## How it's published

`.github/workflows/site.yml` runs on Saturdays at 20:00 UTC, by hand, and on
pushes that change the site. On `main` it publishes; on other branches it
only builds and keeps the result as a run artifact for 7 days. The build
stops before publishing when fewer than 400 stock pages or 300 company scores
come out, so the last good site stays up.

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
