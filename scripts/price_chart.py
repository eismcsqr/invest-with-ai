"""Price chart: TradingView's free Symbol Overview widget on each stock's page
(tracker, Basic launch task "Price chart"; decided Dec 2: prices in Basic come
from TradingView's widget, a paid price feed is a future release).

Nothing here downloads or stores prices. The widget runs in the visitor's
browser, inside TradingView's own frame, with TradingView's delayed quotes.
This script only works out which TradingView symbol each stock is:

  tv_symbol(ticker, exchange)   pure: "NVDA", "Nasdaq" -> "NASDAQ:NVDA"
  card_html(view)               pure: the Price card for one stock view
  price_symbols()               reads data/price/price_symbols.csv

  python scripts/price_chart.py --symbols
      reads SEC's ticker and exchange list (public) and writes
      data/price/price_symbols.csv and PRICE_CHECK.md (committed). Runs in the
      company data workflow before the stock view. SEC_USER_AGENT is used if set.
  python scripts/price_chart.py --preview
      writes site/preview/price-chart.html: the Price card for NVIDIA,
      Alphabet and Apple in the locked visual design, light and dark.

The browser side is site/assets/price-chart.js (widget settings, theme) and
site/assets/price-chart.css (the card). Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import os
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYMBOLS_OUT = ROOT / "data" / "price"
PREVIEW_OUT = ROOT / "site" / "preview" / "price-chart.html"
SEC_LIST = "https://www.sec.gov/files/company_tickers_exchange.json"
UA = os.environ.get("SEC_USER_AGENT", "").strip() or "invest-with-ai-data-pull"

# Exchange names as SEC's list and Sharadar write them -> TradingView's prefix.
# NYSE American and NYSE Arca are listed under AMEX on TradingView; Cboe's
# BZX (formerly BATS) under CBOE. OTC and unknown exchanges get no chart.
EXCHANGES = {
    "nasdaq": "NASDAQ", "nyse": "NYSE",
    "nysemkt": "AMEX", "nyse american": "AMEX", "nyse mkt": "AMEX", "amex": "AMEX",
    "nysearca": "AMEX", "nyse arca": "AMEX", "arca": "AMEX",
    "cboe": "CBOE", "bats": "CBOE", "cboe bzx": "CBOE",
}

# The three prototype-test stocks (decided Dec 1), for the preview page.
SAMPLES = [("NVDA", "NVIDIA", "Nasdaq"), ("GOOGL", "Alphabet", "Nasdaq"),
           ("AAPL", "Apple", "Nasdaq")]


def tv_symbol(ticker: str, exchange: str | None) -> str | None:
    """TradingView symbol, or None when the exchange isn't one it charts here.
    Share classes use a dot on TradingView (BRK.B), a dash in SEC's list."""
    t = (ticker or "").strip().upper().replace("-", ".").replace("/", ".")
    ex = EXCHANGES.get((exchange or "").strip().lower())
    return f"{ex}:{t}" if t and ex else None


def symbol_url(symbol: str) -> str:
    """TradingView's own page for the symbol, linked from the attribution."""
    return "https://www.tradingview.com/symbols/" + symbol.replace(":", "-") + "/"


def card_html(view: dict) -> str:
    """The Price card for one stock view. Empty string when there's no symbol,
    so the page simply leaves the card out. The attribution line is
    TradingView's own (a link to the symbol's page "by TradingView") and stays
    outside the widget's frame, as TradingView's embed code has it."""
    price = view.get("price") or {}
    symbol = price.get("symbol")
    if not symbol:
        return ""
    name = html.escape(view.get("name") or symbol.split(":")[1])
    sym = html.escape(symbol)
    return (
        '<section class="card price-card" aria-labelledby="price-h-' + sym.replace(":", "-") + '">'
        '<div class="card-h"><h3 id="price-h-' + sym.replace(":", "-") + '">Price</h3>'
        '<span class="src"><svg viewBox="0 0 12 12" fill="none" stroke="currentColor" '
        'stroke-width="1.3" aria-hidden="true"><path d="M1 9l3-3 2 2 5-5"/></svg>Market data</span></div>'
        '<div class="tradingview-widget-container price-chart" data-symbol="' + sym + '" data-name="' + name + '">'
        '<div class="tradingview-widget-container__widget"></div>'
        '<div class="tradingview-widget-copyright"><a href="' + symbol_url(symbol) + '" '
        'rel="noopener nofollow" target="_blank">' + name + ' stock price</a>'
        '<span class="trademark"> by TradingView</span></div>'
        '</div>'
        '<p class="tiny">Quotes are delayed. Shown beside the readings, not part of them.</p>'
        '</section>'
    )


# -------------------------------------------------------------- symbol list --

def sec_rows() -> list[tuple[str, str]]:
    """(ticker, exchange) from SEC's public company list."""
    req = urllib.request.Request(SEC_LIST, headers={"User-Agent": UA,
                                                    "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    f = data["fields"]
    it, ie = f.index("ticker"), f.index("exchange")
    return [(r[it], r[ie] or "") for r in data["data"]]


def write_symbols(rows: list[tuple[str, str]], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    seen, kept = set(), []
    for t, ex in rows:
        key = t.upper().replace("-", ".")
        if key in seen:
            continue
        seen.add(key)
        kept.append((key, ex, tv_symbol(t, ex) or ""))
    kept.sort()
    with (out / "price_symbols.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "exchange", "tradingview_symbol"])
        w.writerows(kept)
    by_ex = Counter(ex or "(none)" for _, ex, _ in kept)
    charted = sum(1 for *_, s in kept if s)
    lines = ["# Price chart symbols", "",
             f"From SEC's public ticker and exchange list. {len(kept):,} tickers; "
             f"{charted:,} get a TradingView symbol (Nasdaq, NYSE, NYSE American, "
             "NYSE Arca, Cboe). OTC and unlisted tickers get no chart.", "",
             "| Exchange | Tickers |", "|---|---|"]
    lines += [f"| {k} | {v:,} |" for k, v in by_ex.most_common()]
    lines += ["", "Spot check:", ""]
    known = {t: s for t, _, s in kept}
    for t, n, _ in SAMPLES:
        lines.append(f"- {n}: {known.get(t) or 'not found'}")
    (out / "PRICE_CHECK.md").write_text("\n".join(lines) + "\n")
    print(f"{len(kept):,} tickers, {charted:,} with a TradingView symbol -> {out}")


def price_symbols(path: Path = SYMBOLS_OUT / "price_symbols.csv") -> dict[str, str]:
    """ticker -> TradingView symbol, from the committed list (empty if absent)."""
    if not path.exists():
        return {}
    with path.open(newline="") as fh:
        return {r["ticker"]: r["tradingview_symbol"] for r in csv.DictReader(fh)
                if r["tradingview_symbol"]}


def resolve(ticker: str, exchange: str | None, symbols: dict[str, str]) -> str | None:
    """The company row's own exchange first (Sharadar or any source that has
    one), then SEC's list."""
    return tv_symbol(ticker, exchange) or symbols.get((ticker or "").upper().replace("-", "."))


# ------------------------------------------------------------------ preview --

PREVIEW = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Price chart preview</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Instrument+Sans:wght@500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<link rel="stylesheet" href="../assets/price-chart.css">
<style>
.preview{{max-width:1080px;margin:0 auto;padding:32px 16px 64px;display:flex;flex-direction:column;gap:24px}}
.preview header{{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px}}
.preview h1{{font:600 26px/32px var(--f-display);margin:0}}
.preview .seg{{display:inline-flex;border:1px solid var(--line-strong);border-radius:8px;overflow:hidden}}
.preview .seg button{{border:0;background:var(--surface);color:var(--ink-2);padding:6px 12px;font:500 13px/20px var(--f-body);cursor:pointer;min-height:36px}}
.preview .seg button+button{{border-left:1px solid var(--line)}}
.preview .seg button[aria-pressed="true"]{{background:var(--ink);color:var(--surface)}}
.preview .who{{font:600 18px/26px var(--f-display);margin:0 0 -12px}}
.preview .who small{{font:500 14px/20px var(--f-data);color:var(--ink-3);margin-left:8px}}
</style>
</head>
<body>
<main class="preview">
<header><h1>Price chart preview</h1>
<div class="seg" role="group" aria-label="Theme">
<button type="button" data-t="system" aria-pressed="true">System</button><button type="button" data-t="light" aria-pressed="false">Light</button><button type="button" data-t="dark" aria-pressed="false">Dark</button>
</div></header>
<p class="small">The Price card as it sits on each stock page, beside the company name, at the top of each stock page. Built from <code>scripts/price_chart.py --preview</code>.</p>
{cards}
</main>
<script src="../assets/price-chart.js"></script>
<script>
document.querySelectorAll('[data-t]').forEach(function (b) {{
  b.addEventListener('click', function () {{
    var t = b.getAttribute('data-t');
    if (t === 'system') document.documentElement.removeAttribute('data-theme');
    else document.documentElement.setAttribute('data-theme', t);
    document.querySelectorAll('[data-t]').forEach(function (x) {{ x.setAttribute('aria-pressed', String(x === b)); }});
  }});
}});
</script>
</body>
</html>
"""


def write_preview(out: Path) -> None:
    parts = []
    for t, n, ex in SAMPLES:
        view = {"ticker": t, "name": n, "price": {"symbol": tv_symbol(t, ex)}}
        parts.append(f'<p class="who">{n}<small>{t}</small></p>' + card_html(view))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PREVIEW.format(cards="\n".join(parts)))
    print(f"preview -> {out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", action="store_true", help="build data/price/ from SEC's list")
    ap.add_argument("--preview", action="store_true", help="write the preview page")
    a = ap.parse_args()
    if not (a.symbols or a.preview):
        ap.error("pass --symbols, --preview or both")
    if a.preview:
        write_preview(PREVIEW_OUT)
    if a.symbols:
        try:
            write_symbols(sec_rows(), SYMBOLS_OUT)
        except Exception as e:  # noqa: BLE001
            # Keep the last committed list; the stock view still uses each
            # company row's own exchange where it has one.
            print(f"::warning::SEC ticker list: {e}. Kept the earlier list. Set the "
                  "SEC_USER_AGENT secret (a name and contact) if SEC refuses the generic one.")
            sys.exit(0)


if __name__ == "__main__":
    main()
