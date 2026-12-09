# Price chart: TradingView's widget on each stock page

Built 2026-12-02 for the Basic launch task "Price chart". Decided Dec 2: prices in Basic come from TradingView's free widget, with Basic treated as personal use; a paid price feed (for example Tiingo) is a future release.

## What a stock page shows

A **Price** card beside the company name, at the top of each stock page. It holds TradingView's Symbol Overview widget for the stock: the last price (TradingView's delayed quote), the change over the range shown, an area chart opening on one year, and range buttons for 1 day, 1 month, 3 months, 1 year, 5 years and all. Under the chart is TradingView's attribution line, "NVIDIA stock price by TradingView", linking to the stock's page on TradingView. A small line says quotes are delayed and that the card sits beside the readings, not inside them.

Nothing here downloads or stores prices. The widget runs in the visitor's browser, inside TradingView's own frame.

## Files

| File | What it does |
|---|---|
| `scripts/price_chart.py` | `tv_symbol(ticker, exchange)` turns a ticker and exchange into TradingView's symbol (`NASDAQ:NVDA`); `card_html(view)` writes the Price card; `--symbols` builds the symbol list from SEC; `--preview` writes the preview page |
| `site/assets/price-chart.js` | Adds TradingView's embed script to each card with the design's settings, and rebuilds it when the theme changes |
| `site/assets/price-chart.css` | The card, in the locked visual design (tokens, type, spacing, light and dark) |
| `site/preview/price-chart.html` | The card for NVIDIA, Alphabet and Apple, with a System, Light and Dark switch |
| `data/price/price_symbols.csv` | Every ticker on SEC's list with its exchange and TradingView symbol (public data, committed after the first Saturday run) |

## Which symbol a stock gets

1. The company row's own exchange, when the company source has one (Sharadar's tickers table does; the company measures now pass it through as an `exchange` column).
2. Otherwise SEC's public ticker and exchange list (`data/price/price_symbols.csv`), refreshed every Saturday in the company data workflow before the stock view.

Exchanges map to TradingView's prefixes: Nasdaq to `NASDAQ`, NYSE to `NYSE`, NYSE American and NYSE Arca to `AMEX`, Cboe (and the old BATS name) to `CBOE`. Share classes use a dot (`NYSE:BRK.B`). OTC and unknown exchanges get no symbol, and the page leaves the card out. S&P 500 companies all trade on Nasdaq, NYSE or Cboe.

Each stock view now carries `"price": {"symbol": "NASDAQ:NVDA", "source": "TradingView widget"}`, the flat file has a `price_symbol` column, and `VIEW_CHECK.md` counts how many stocks have one.

## Styling choices, open to change

1. **Neutral ink line.** Cobalt and rust mean above and below peers, so the price line uses the design's soft ink (light `#46575F`, dark `#A7B5BB`) with a faint fill.
2. **Opens on one year.** Long enough to show the trend the readings talk about; the range buttons cover the rest.
3. **Below the three pillar cards.** The answer line and readings come first; the price is context.
4. **TradingView's change colors stay.** The widget colors the price change green or red inside its own frame, and none of its settings turn that off. The design avoids green and red elsewhere; turning it off would mean hiding the change (`changeMode: "price-only"` still colors the change figure in testing).
5. **Logo hidden, attribution kept.** The company logo is off (`hideSymbolLogo`); TradingView's small mark inside the chart and the "by TradingView" line under it stay. TradingView's FAQ says removing or changing the attribution goes through them, so it is kept as given.

## How it was checked

On Dec 2, the exact settings `price-chart.js` builds were loaded in TradingView's widget frame for NVIDIA (`NASDAQ:NVDA`), Alphabet (`NASDAQ:GOOGL`) and Apple (`NASDAQ:AAPL`), in light and dark and at phone width. All three showed the right company, a delayed price and a one-year chart. The embed script itself is TradingView's standard loader; this repo has no hosted page yet, so the full page was not loaded end to end.

## Limits

- **Delayed quotes** (TradingView marks them as delayed by 15 minutes).
- **Needs JavaScript and TradingView's servers.** If either is missing, the card shows only its title, the attribution link and the note.
- **TradingView's terms.** Basic is treated as personal use (decided Dec 2). A paid release would need TradingView's terms checked again, or a paid price source.
