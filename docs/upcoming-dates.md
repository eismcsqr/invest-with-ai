# Upcoming dates

The Coming up section shows each stock's next three dates: its next results date and the next Fed decision, CPI release and jobs report. `scripts/upcoming_dates.py` builds them every Saturday, as a step in the company data workflow, right after the company measures.

## Sources and licence terms

| Date | Source | Cost | Licence for public display |
|---|---|---|---|
| Results date | SEC EDGAR filing history (`data.sec.gov` submissions API): 8-Ks with item 2.02, results of operations | free, no key | SEC filings are public: "Anyone can access and download this information for free." SEC asks automated clients for at most 10 requests a second and a User-Agent naming a contact. No attribution required. |
| Fed decision | Federal Reserve Board FOMC calendar (federalreserve.gov) | free, no key | A US government work, so public domain. The schedule is fixed a year or more ahead. |
| CPI release, jobs report | BLS release calendar (`bls.ics`) and each release's schedule page (`cpi.htm`, `empsit.htm`), which lists next year's dates once BLS posts them; the `.ics` feed stops at the end of the current year | free, no key | "Everything that we publish ... is in the public domain"; BLS asks to be cited as the source. The BLS emblem may not be used. |
| CPI release, jobs report (fallback and cross-check) | FRED release calendar (releases 10 and 50) | free, needs `FRED_API_KEY` (already set) | FRED's API terms allow apps used by others, but such an app must show "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.", link to FRED's API terms, and may not use "FRED" or the Fed's marks in its name. Only needed if the site shows dates that came from FRED rather than BLS. |

### Sources looked at and not used

Ready-made earnings calendars give each company's announced date, which is better than an estimate, but none checked allows public display on a free plan:

- **Alpha Vantage** (the key on the launch list for estimates): its terms grant use "for personal, non-commercial use, unless you and Alpha Vantage have agreed otherwise in writing", and count any use that lets people other than the user see the data as commercial. A public site needs a written agreement (premium@alphavantage.co).
- **EODHD:** the earnings calendar is in paid plans only, and personal plans bar "displaying, or granting access to" the data. Public display needs a commercial plan.
- **Finnhub:** its pricing page could not be read automatically, so its terms are unchecked. Its free tier is generally described as personal use.

So the job estimates results dates from SEC filings for now. A licensed calendar can be added later as a first choice: confirmed dates would replace estimates, and the estimate stays as the fallback.

## How the results date is estimated

Companies file an 8-K with item 2.02 the day they release quarterly results.

1. **Same quarter last year:** take the release filed about a year before the next one is due (220 to 420 days before the run date) and move it forward 52 weeks, which keeps its weekday (most companies report on the same weekday each year). It must land 50 to 135 days after the company's latest release, or it belongs to another quarter.
2. **Usual gap:** with no release a year back, add the company's usual gap between releases (median of the last four gaps of 60 to 120 days, or 91 days) to its latest release.
3. **10-Q and 10-K dates:** a company that has filed no 8-K for its results in 200 days (many small companies announce results only in their quarterly report) gets the same two steps run on its 10-Q and 10-K filing dates instead. The basis says "from 10-Q/10-K".
4. **No date:** no release in the last 200 days, no 2.02 or 10-Q filings at all (most foreign companies, which file 6-Ks and 20-Fs instead, and funds), or "late", when last year's date for this quarter has passed and no new release has come.

Usual-gap dates are not shown (decided Dec 2): in the measured check they land within a week only about 40% of the time, against about 90% for same-quarter dates. Those stocks show no results date, and the report counts them as "hidden: too rough". `SHOW_USUAL_GAP` in the script turns them back on.

The estimate is marked "expected" wherever it is shown. Releases filed within 20 days of each other count as one (previews and amendments).

**Measured check:** every release filed in the past year is estimated 21 days before it, from the filings before then, and compared with the real date. `data/upcoming/results_date_check.csv` and the report give the share exact, within 1, 3 and 7 days, and off by more than two weeks.

## Picking the three dates

The three nearest dates on or after the run date, from the stock's results date and the market dates. A results date within 92 days always takes a slot: if it isn't among the three nearest, it replaces the third. Two events on one day (CPI on a Fed day) take a slot each.

## What is committed

The repository is public, and the scored-stock list comes from the licensed company data, so the per-stock file stays on the runner (`raw/upcoming/coming_up_<date>.csv`): ticker, SEC number, results date and how it was estimated, the latest results filing, the next Fed, CPI and jobs dates, and the three Coming up dates with their names.

Committed to `data/upcoming/`:

- `market_dates.csv`: Fed decisions, CPI releases and jobs reports for the next 400 days, with time (Eastern) and source.
- `results_date_check.csv`: the measured check.
- `spot_check.csv`: six large companies' last results filing, expected next date, and the same quarter's date a year earlier.
- `UPCOMING_CHECK_REPORT.md`: checks, stock counts, the measured check, the spot check, the next market dates and notes.

Without a scored-stock file (the standalone workflow, `.github/workflows/upcoming-dates.yml`), the script reads the largest companies in SEC's ticker list instead (`--limit`, 1,000 by default), or, if SEC refuses that list, the largest active companies in the Sharadar tickers table.

## Source neutral

Ticker to SEC number comes from SEC's own ticker list, and from the Sharadar tickers table only if SEC refuses its list. The stock list is whatever file of scored stocks is on the runner. If buyers bring their own Sharadar account, or the company data moves to another source, this step needs only a list of tickers.
