/* Price chart: TradingView's free Symbol Overview widget on a stock page.
 *
 * Markup (written by scripts/price_chart.py card_html):
 *   <div class="tradingview-widget-container price-chart"
 *        data-symbol="NASDAQ:NVDA" data-name="NVIDIA">
 *     <div class="tradingview-widget-container__widget"></div>
 *     <div class="tradingview-widget-copyright">...by TradingView</div>
 *   </div>
 *
 * This file adds TradingView's own embed script to each container, with
 * settings that follow the professional template (design approved Dec 17):
 * light only, the accent blue line (green and red stay for price changes),
 * the page's font and a one-year view to start. The quote header uses
 * TradingView's Single Quote widget and the home table its mini chart.
 * Prices are TradingView's delayed quotes, shown in TradingView's frame;
 * nothing is stored here.
 */
(function () {
  'use strict';

  var EMBED = 'https://s3.tradingview.com/external-embedding/embed-widget-symbol-overview.js';
  // Home page tiles: TradingView's Mini Symbol Overview (price, today's
  // change and a one-month line). The tile's own link covers it, so a tap
  // opens our stock page; the attribution sits under the tiles.
  var MINI = 'https://s3.tradingview.com/external-embedding/embed-widget-mini-symbol-overview.js';
  var QUOTE = 'https://s3.tradingview.com/external-embedding/embed-widget-single-quote.js';

  // Design tokens (Visual Design, style guide), as rgba for the widget.
  var PALETTE = {
    light: { line: '29, 78, 216', text: '14, 26, 43', grid: '226, 230, 235', bg: '255, 255, 255' },
    dark:  { line: '167, 181, 187', text: '228, 235, 237', grid: '42, 58, 65', bg: '19, 29, 33' }
  };

  function theme() {
    return 'light';     // the professional template is light only
  }

  function settings(symbol, name, t) {
    var p = PALETTE[t];
    return {
      symbols: [[name, symbol + '|12M']],
      chartOnly: false,
      width: '100%',
      height: '100%',
      autosize: true,
      locale: 'en',
      colorTheme: t,
      isTransparent: true,
      backgroundColor: 'rgba(' + p.bg + ', 1)',
      widgetFontColor: 'rgba(' + p.text + ', 1)',
      gridLineColor: 'rgba(' + p.grid + ', 0.6)',
      fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
      fontSize: '12',
      chartType: 'area',
      lineColor: 'rgba(' + p.line + ', 1)',
      topColor: 'rgba(' + p.line + ', ' + (t === 'dark' ? '0.16' : '0.14') + ')',
      bottomColor: 'rgba(' + p.line + ', 0)',
      lineWidth: 2,
      lineType: 0,
      showVolume: false,
      showMA: false,
      hideDateRanges: false,
      hideMarketStatus: true,
      hideSymbolLogo: true,
      scalePosition: 'right',
      scaleMode: 'Normal',
      noTimeScale: false,
      valuesTracking: '1',
      changeMode: 'price-and-percent',
      dateRanges: ['1d|1', '1m|30', '3m|60', '12m|1D', '60m|1W', 'all|1M'],
      dateFormat: 'MMM dd, yyyy'
    };
  }

  function miniSettings(symbol, t) {
    var p = PALETTE[t];
    return {
      symbol: symbol,
      width: '100%',
      height: '100%',
      locale: 'en',
      dateRange: '12M',
      colorTheme: t,
      isTransparent: true,
      autosize: true,
      chartOnly: true,
      noTimeScale: true,
      trendLineColor: 'rgba(' + p.line + ', 1)',
      underLineColor: 'rgba(' + p.line + ', 0.12)',
      underLineBottomColor: 'rgba(' + p.line + ', 0)'
    };
  }

  function quoteSettings(symbol, t) {
    return { symbol: symbol, width: '100%', isTransparent: true, colorTheme: t, locale: 'en' };
  }

  function render(box) {
    var symbol = box.getAttribute('data-symbol');
    if (!symbol) return;
    var mini = box.classList.contains('mini-chart');
    var quote = box.classList.contains('quote-tv');
    var name = box.getAttribute('data-name') || symbol.split(':')[1];
    var t = theme();
    if (box.getAttribute('data-rendered') === t) return;
    var slot = box.querySelector('.tradingview-widget-container__widget');
    if (!slot) return;
    // Clear an earlier widget (theme change), keep the attribution line.
    Array.prototype.slice.call(box.children).forEach(function (el) {
      if (el !== slot && !el.classList.contains('tradingview-widget-copyright')) box.removeChild(el);
    });
    slot.innerHTML = '';
    var s = document.createElement('script');
    s.type = 'text/javascript';
    s.async = true;
    s.src = quote ? QUOTE : mini ? MINI : EMBED;
    s.text = JSON.stringify(quote ? quoteSettings(symbol, t) : mini ? miniSettings(symbol, t) : settings(symbol, name, t));
    box.insertBefore(s, slot.nextSibling);
    box.setAttribute('data-rendered', t);
  }

  function renderAll() {
    Array.prototype.forEach.call(document.querySelectorAll('.price-chart[data-symbol], .mini-chart[data-symbol], .quote-tv[data-symbol]'), render);
  }

  window.PriceChart = { settings: settings, miniSettings: miniSettings, render: render, renderAll: renderAll };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', renderAll);
  else renderAll();

  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    if (mq.addEventListener) mq.addEventListener('change', renderAll);
  }
  if (window.MutationObserver) {
    new MutationObserver(renderAll).observe(document.documentElement,
      { attributes: true, attributeFilter: ['data-theme'] });
  }
})();
