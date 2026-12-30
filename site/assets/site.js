/* Invest with AI, Basic site: search, the full list filter, score rulers,
   the "update is late" line, and My list.

   My list is kept in this browser (localStorage) and in the page address
   after "#", which browsers don't send to websites. Nothing here sends data
   anywhere; the only request is for assets/stocks.json on this site. */
(function () {
  'use strict';

  var KEY = 'iwai.mylist';
  var MAX = 10;
  var root = (document.body && document.body.getAttribute('data-root')) || '';
  var dataP = null;

  function norm(s) { return (s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }
  function slug(t) { return String(t).toUpperCase().replace(/[^A-Z0-9-]/g, ''); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function stockHref(t) { return root + 'stock/' + slug(t) + '/'; }

  function data() {
    if (!dataP) {
      // The build's tag makes a new build's data load at once (assets are cached an hour).
      var build = (document.body && document.body.getAttribute('data-build')) || '';
      dataP = fetch(root + 'assets/stocks.json' + (build ? '?v=' + build : ''), { credentials: 'same-origin' })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
    }
    return dataP;
  }

  // ------------------------------------------------------------- my list --
  function readList() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(v) ? v.filter(function (t) { return typeof t === 'string'; }).slice(0, MAX) : [];
    } catch (e) { return []; }
  }
  function saveList(list) {
    try { localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX))); } catch (e) { /* private mode */ }
    showCount(list);
  }
  function showCount(list) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-list-count]'), function (c) {
      c.textContent = list.length ? String(list.length) : '';
      c.hidden = !list.length;
    });
  }

  var PLUS = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M8 3v10M3 8h10"></path></svg>';
  var TICK = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M3 8.5l3.2 3L13 5"></path></svg>';
  var XSVG = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"></path></svg>';

  // "Add to My list" at the top of a stock page; it turns into "On My list".
  function addButton() {
    var b = document.querySelector('[data-add]');
    if (!b) return;
    var t = b.getAttribute('data-add');
    var msg = el('p', 'tiny list-msg');
    msg.setAttribute('aria-live', 'polite');
    b.parentNode.appendChild(msg);
    function paint() {
      var on = readList().indexOf(t) !== -1;
      b.setAttribute('aria-pressed', String(on));
      b.classList.toggle('on', on);
      b.innerHTML = (on ? TICK : PLUS) + '<span>' + (on ? 'On My list' : 'Add to My list') + '</span>';
    }
    b.addEventListener('click', function () {
      var list = readList();
      var i = list.indexOf(t);
      msg.textContent = '';
      if (i !== -1) { list.splice(i, 1); }
      else if (list.length >= MAX) { msg.textContent = 'My list holds up to ' + MAX + ' stocks. Remove one first.'; return; }
      else { list.push(t); }
      saveList(list);
      paint();
    });
    b.hidden = false;
    paint();
  }

  // -------------------------------------------------------------- search --
  // Wording comes from the page (site/copy.json), with a fallback if it's missing.
  function msg(kind, fallback) {
    var t = document.body && document.body.getAttribute('data-msg-' + kind);
    return t || fallback;
  }

  function matches(stocks, q, skip) {
    var nq = norm(q);
    if (!nq) return [];
    var up = q.trim().toUpperCase();
    var a = [], b = [], c = [];
    Object.keys(stocks).forEach(function (t) {
      if (skip && skip.indexOf(t) !== -1) return;
      var n = norm(stocks[t].n);
      if (t === up || t.indexOf(up) === 0) a.push(t);
      else if ((' ' + n).indexOf(' ' + nq) !== -1) b.push(t);
      else if (n.indexOf(nq) !== -1) c.push(t);
    });
    a.sort(function (x, y) { return x.length - y.length || (x < y ? -1 : 1); });
    return a.concat(b, c).slice(0, 8);
  }

  function suggest(form) {
    var input = form.querySelector('input');
    var list = form.querySelector('.suggest');
    if (!input || !list) return;
    var active = -1;
    function close() { list.hidden = true; list.innerHTML = ''; active = -1; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); }
    function mark() {
      Array.prototype.forEach.call(list.children, function (li, i) {
        li.setAttribute('aria-selected', String(i === active));
        if (i === active) input.setAttribute('aria-activedescendant', li.id);
      });
    }
    function run() {
      data().then(function (d) {
        var hits = matches(d.stocks, input.value);
        list.innerHTML = '';
        active = -1;
        hits.forEach(function (t, i) {
          var li = el('li');
          li.id = list.id + '-' + i;
          li.setAttribute('role', 'option');
          var a = el('a');
          a.href = stockHref(t);
          a.tabIndex = -1;
          a.appendChild(el('span', '', d.stocks[t].n));
          a.appendChild(el('span', 'tk', t));
          li.appendChild(a);
          list.appendChild(li);
        });
        if (!hits.length && norm(input.value)) {
          var none = el('li', 'none', msg('none', 'No S&P 500 company matches'));
          none.setAttribute('role', 'option');
          none.setAttribute('aria-disabled', 'true');
          list.appendChild(none);
        }
        var open = list.children.length > 0;
        list.hidden = !open;
        input.setAttribute('aria-expanded', String(open));
      }).catch(function () { close(); });
    }
    input.addEventListener('input', run);
    input.addEventListener('focus', function () { data().catch(function () {}); if (input.value) run(); });
    input.addEventListener('keydown', function (e) {
      var links = list.querySelectorAll('a');
      if (e.key === 'ArrowDown' && links.length) { e.preventDefault(); active = Math.min(active + 1, links.length - 1); mark(); }
      else if (e.key === 'ArrowUp' && links.length) { e.preventDefault(); active = Math.max(active - 1, 0); mark(); }
      else if (e.key === 'Escape') { close(); }
      else if (e.key === 'Enter' && links.length) { e.preventDefault(); window.location.href = links[Math.max(active, 0)].getAttribute('href'); }
    });
    document.addEventListener('click', function (e) { if (!form.contains(e.target)) close(); });
  }

  // The full A to Z list: filter as you type (and from ?q= in the address).
  function filter() {
    var box = document.getElementById('q');
    var items = document.querySelectorAll('.stock-list li');
    var count = document.getElementById('q-count');
    if (!box || !items.length) return;
    function run() {
      var q = norm(box.value);
      var shown = 0;
      Array.prototype.forEach.call(items, function (li) {
        var hit = !q || (li.getAttribute('data-k') || '').indexOf(q) !== -1;
        li.hidden = !hit;
        if (hit) shown += 1;
      });
      if (count) count.textContent = q ? msg(shown === 1 ? 'one' : 'many', '{n} matches').replace('{n}', shown) : '';
    }
    try { var q = new URLSearchParams(window.location.search).get('q'); if (q) box.value = q; } catch (e) { /* old browser */ }
    box.addEventListener('input', run);
    box.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter') return;
      var first = document.querySelector('.stock-list li:not([hidden]) a');
      if (first) { e.preventDefault(); window.location.href = first.getAttribute('href'); }
    });
    run();
  }

  // ------------------------------------------------------- my list page --
  // Design approved Dec 23: Your stocks, What moves your list, and Coming up
  // for your list. Everything comes from assets/stocks.json on this site.
  function lower(s) { return s.charAt(0).toLowerCase() + s.slice(1); }
  function upper(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  function short(n) { return n.replace(/ Inc\.$/, '').replace(/ \(Class [A-Z]\)$/, ''); }
  function names(ts, d) {
    var n = ts.map(function (t) { return short(d.stocks[t].n); });
    return n.length < 2 ? n.join('') : n.slice(0, -1).join(', ') + ' and ' + n[n.length - 1];
  }
  function niceDate(iso) {
    var p = iso.split('-');
    var m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][Number(p[1]) - 1];
    return m + ' ' + Number(p[2]) + ', ' + p[0];
  }
  function leans(d, t, k) { return !!(d.stocks[t].e[k] && d.stocks[t].e[k][0] !== 0); }
  var MARKS = { 'Well above peers': 5, 'Above peers': 4, 'In line with peers': 3, 'Below peers': 2, 'Well below peers': 1 };
  function pillEl(label) {
    var n = MARKS[label];
    var s = el('span', 'rd' + (n ? '' : ' plain muted'));
    if (n) {
      var m = el('span', 'mark pos' + n);
      m.setAttribute('aria-hidden', 'true');
      for (var i = 0; i < 5; i++) m.appendChild(el('i'));
      s.appendChild(m);
    }
    s.appendChild(document.createTextNode(n ? label : 'Not compared yet'));
    return s;
  }
  function count(k, n) { return k === n ? (n === 2 ? 'Both' : 'All ' + n) : k + ' of ' + n; }

  // Which way a driver pulls on the stocks that lean on it, in a few words.
  function pullWords(d, who, k) {
    var help = who.filter(function (t) { return d.stocks[t].e[k][1] > 0; });
    var hurt = who.filter(function (t) { return d.stocks[t].e[k][1] < 0; });
    var one = function (ts) { return ts.length === who.length ? (who.length === 1 ? names(ts, d) : (who.length === 2 ? 'both' : 'all ' + who.length)) : (ts.length <= 2 ? names(ts, d) : ts.length); };
    if (!help.length && !hurt.length) return 'no clear pull';
    var parts = [];
    if (help.length) parts.push('helping ' + one(help));
    if (hurt.length) parts.push('weighing on ' + one(hurt));
    return parts.join(', ');
  }
  // "have tended to do better when the dollar strengthens", by the group's lean.
  function tendWords(d, who, k) {
    var up = (d.up && d.up[k]) || lower(d.drivers[k]) + ' rises';
    var better = who.filter(function (t) { return d.stocks[t].e[k][0] > 0; });
    var worse = who.filter(function (t) { return d.stocks[t].e[k][0] < 0; });
    var has = function (ts) { return ts.length === 1 ? ' has' : ' have'; };
    var parts = [];
    if (better.length) parts.push(names(better, d) + has(better) + ' tended to do better when ' + up);
    if (worse.length) parts.push(names(worse, d) + has(worse) + ' tended to do worse when ' + up);
    return parts.join('; ');
  }

  function myListPage() {
    var view = document.querySelector('[data-list-view]');
    if (!view) return;
    var rail = document.querySelector('[data-list-rail]');
    var sub = document.querySelector('[data-list-sub]');
    var note = document.querySelector('[data-list-msg]');
    var sheet = document.querySelector('[data-add-sheet]');
    var openBtn = document.querySelector('[data-open-add]');
    var copyBtn = document.querySelector('[data-copy-link]');
    var aq = document.getElementById('aq');
    var pick = document.querySelector('[data-pick]');
    var pickNote = document.querySelector('[data-pick-note]');

    data().then(function (d) {
      function clean(list) {
        var seen = {};
        return list.map(function (t) { return slug(t); })
          .filter(function (t) { if (!d.stocks[t] || seen[t]) return false; seen[t] = 1; return true; })
          .slice(0, MAX);
      }
      function fromHash() {
        var h = (window.location.hash || '').replace(/^#/, '');
        try { h = decodeURIComponent(h); } catch (e) { h = ''; }
        return h ? h.split(',') : null;
      }
      var list = clean(fromHash() || readList());
      function setList(l) {
        list = clean(l);
        saveList(list);
        var h = list.length ? '#' + list.join(',') : '';
        try { history.replaceState(null, '', window.location.pathname + window.location.search + h); } catch (e) { /* ignore */ }
        render();
      }
      function dname(k) { return k === 'dollar' ? 'US dollar' : lower(d.drivers[k]); }
      function nowLine(k) { return d.now && d.now[k] ? d.now[k] : null; }
      function byName(a, b) { return d.stocks[a].n.toLowerCase() < d.stocks[b].n.toLowerCase() ? -1 : 1; }
      function addBtn(label, cls, onClick) {
        var b = el('button', cls);
        b.type = 'button';
        b.innerHTML = PLUS;
        b.appendChild(el('span', '', label));
        b.addEventListener('click', onClick);
        return b;
      }

      function renderEmpty() {
        var box = el('section', 'empty');
        box.setAttribute('aria-labelledby', 'h-empty');
        var h = el('h2', '', 'Start with the stocks you own or follow');
        h.id = 'h-empty';
        box.appendChild(h);
        box.appendChild(el('p', '', 'Add two or more to see which economy drivers they share and which dates test several of them at once. You can keep up to ' + MAX + '.'));
        box.appendChild(addBtn('Add a stock', 'btn', openSheet));
        var picks = ['GOOGL', 'AAPL', 'MSFT'].filter(function (t) { return d.stocks[t]; });
        if (picks.length) {
          var q = el('div', 'quick');
          q.appendChild(el('span', 'lbl', 'Or start with'));
          picks.forEach(function (t) {
            var b = addBtn(short(d.stocks[t].n), 'btn ghost sm', function () { setList(list.concat([t])); });
            b.setAttribute('aria-label', 'Add ' + short(d.stocks[t].n) + ' to My list');
            q.appendChild(b);
          });
          box.appendChild(q);
        }
        view.appendChild(box);
        var steps = el('div', 'steps3');
        [['Add from anywhere', 'Use Add to My list at the top of any stock page, or Add a stock here.'],
         ['See what they share', 'Which economy drivers move several of your stocks, and which way each is pulling now.'],
         ['Know what\u2019s coming', 'The dates that test your stocks, with how many each one touches.']].forEach(function (x) {
          var s = el('div');
          s.appendChild(el('h3', '', x[0]));
          s.appendChild(el('p', '', x[1]));
          steps.appendChild(s);
        });
        view.appendChild(steps);
      }

      function renderStocks(sorted) {
        var sec = el('section', 'sec');
        sec.setAttribute('aria-labelledby', 'h-yours');
        var ph = el('div', 'ph');
        var h = el('h2', '', 'Your stocks');
        h.id = 'h-yours';
        ph.appendChild(h);
        ph.appendChild(el('span', 'src', 'Listed A to Z. We never rank stocks to buy.'));
        sec.appendChild(ph);
        var wrap = el('div', 'tblwrap');
        var table = el('table', 'wl mine');
        var thead = el('thead');
        var hr = el('tr');
        ['Company', 'Price, past year', 'Vs similar companies', ''].forEach(function (x, i) {
          var th = el('th', '', x);
          th.scope = 'col';
          if (i === 3) th.appendChild(el('span', 'vh', 'Remove'));
          hr.appendChild(th);
        });
        thead.appendChild(hr);
        table.appendChild(thead);
        var tb = el('tbody');
        sorted.forEach(function (t) {
          var s = d.stocks[t];
          var tr = el('tr');
          var co = el('td', 'co');
          var a = el('a', '', s.n);
          a.href = stockHref(t);
          co.appendChild(a);
          co.appendChild(el('span', '', t + (s.p ? ' \u00b7 ' + s.p : '')));
          tr.appendChild(co);
          var sp = el('td', 'spark');
          if (s.s) {
            var box = el('div', 'tradingview-widget-container mini-chart');
            box.setAttribute('data-symbol', s.s);
            box.setAttribute('aria-hidden', 'true');
            box.appendChild(el('div', 'tradingview-widget-container__widget'));
            sp.appendChild(box);
          }
          tr.appendChild(sp);
          var band = el('td', 'band');
          band.appendChild(pillEl(s.w));
          tr.appendChild(band);
          var xc = el('td', 'xcell');
          var x = el('button', 'xbtn');
          x.type = 'button';
          x.innerHTML = XSVG;
          x.setAttribute('aria-label', 'Remove ' + short(s.n) + ' from My list');
          x.addEventListener('click', function () { setList(list.filter(function (y) { return y !== t; })); });
          xc.appendChild(x);
          tr.appendChild(xc);
          tb.appendChild(tr);
        });
        table.appendChild(tb);
        wrap.appendChild(table);
        sec.appendChild(wrap);
        sec.appendChild(el('p', 'tiny after-table', 'Price charts come from TradingView and run a little behind. Open a company for its price and full page.'));
        view.appendChild(sec);
      }

      // What if, across your list (design approved Dec 30, "Go with both"):
      // one change, each stock replayed on its own past days next to its
      // ordinary days. Numbers come from the build (scripts/what_if_ready.py),
      // the same as each stock's What if page. Only stocks whose ranges passed
      // the check get a verdict or a place in the order; the lean shows only
      // where the lean check passed too.
      var WI_KEY = null, WI_ORDER = 'swing';
      function wiPct(x) {
        var s = (x * 100).toFixed(1);
        if (Number(s) === 0) return '0.0%';
        return (Number(s) > 0 ? '+' + s : s.replace('-', '\u2212')) + '%';
      }
      function wiScale(vals) {
        var m = 0; vals.forEach(function (v) { m = Math.max(m, Math.abs(v)); }); m = m * 105;
        var S = [3, 6, 9, 12, 15, 20, 30, 50];
        for (var i = 0; i < S.length; i++) if (S[i] >= m) return S[i];
        return S[S.length - 1];
      }
      function wiBar(mid, lo, hi, sc, ord) {
        var NS = 'http://www.w3.org/2000/svg';
        function X(v) { return Math.round((10 + (Math.max(-sc, Math.min(sc, v * 100)) + sc) / (2 * sc) * 280) * 100) / 100; }
        function mk(tag, attrs) { var e = document.createElementNS(NS, tag); Object.keys(attrs).forEach(function (k) { e.setAttribute(k, attrs[k]); }); return e; }
        var svg = mk('svg', { 'class': ord ? 'rb o' : 'rb', viewBox: '0 0 300 14', 'aria-hidden': 'true', focusable: 'false' });
        svg.appendChild(mk('line', { 'class': 'tr', x1: 10, y1: 7, x2: 290, y2: 7 }));
        svg.appendChild(mk('line', { 'class': 'z', x1: X(0), y1: 1, x2: X(0), y2: 13 }));
        svg.appendChild(mk('rect', { 'class': 's', x: X(lo), y: 3, width: Math.max(X(hi) - X(lo), 1), height: 8, rx: 4 }));
        svg.appendChild(mk('circle', { 'class': 'd', cx: X(mid), cy: 7, r: 5 }));
        return svg;
      }
      function renderWhatIf(sorted) {
        var W = d.wiw;
        if (!W) return;
        var keys = W.keys.filter(function (k) { return sorted.some(function (t) { return d.stocks[t].wi && d.stocks[t].wi[k]; }); });
        if (!keys.length) return;
        if (keys.indexOf(WI_KEY) < 0) WI_KEY = keys[0];
        var sec = el('section', 'sec wsx');
        sec.setAttribute('aria-labelledby', 'h-wsx');
        sec.setAttribute('data-wsx', '');
        var ph = el('div', 'ph');
        var h = el('h2', '', W.heading);
        h.id = 'h-wsx';
        ph.appendChild(h);
        ph.appendChild(el('span', 'src', W.src));
        sec.appendChild(ph);
        var chips = el('div', 'wsx-chips');
        chips.setAttribute('role', 'group');
        chips.setAttribute('aria-label', W.pick);
        keys.forEach(function (k) {
          var b = el('button', 'qchip', W.names[k]);
          b.type = 'button';
          b.setAttribute('data-wsx-key', k);
          b.setAttribute('aria-pressed', k === WI_KEY ? 'true' : 'false');
          b.addEventListener('click', function () { WI_KEY = k; redraw('[data-wsx-key][aria-pressed="true"]'); });
          chips.appendChild(b);
        });
        var hard = el('span', 'wsx-hard', W.hard);
        hard.appendChild(el('b', '', W.lot));
        chips.appendChild(hard);
        sec.appendChild(chips);
        var k = WI_KEY;
        var rows = sorted.map(function (t) { var r = d.stocks[t].wi && d.stocks[t].wi[k]; return { t: t, r: r, ok: !!(r && r[7].charAt(2) === '1') }; });
        var ok = rows.filter(function (x) { return x.ok; });
        var nc = rows.filter(function (x) { return !x.ok; });
        var bySwing = ok.slice().sort(function (a, b) { return b.r[6] - a.r[6] || byName(a.t, b.t); });
        var sum = el('div', 'wsx-sum');
        sum.setAttribute('aria-live', 'polite');
        var phrase = W.phrases[k];
        var head;
        if (ok.length >= 2) head = short(d.stocks[bySwing[0].t].n) + ' swung the most on days ' + phrase + '. ' + short(d.stocks[bySwing[bySwing.length - 1].t].n) + ' swung the least.';
        else if (ok.length === 1) head = short(d.stocks[ok[0].t].n) + ' is the only one of your stocks checked for this change.';
        else head = 'None of your stocks is checked for this change yet, so there\u2019s no verdict.';
        sum.appendChild(el('h3', '', head));
        var days = W.days[k] === 1 ? 'on the day of the news' : 'over the 2 days of the news';
        var tail = nc.length ? ' ' + (nc.length === 1 ? '1 of your ' + rows.length + ' isn\u2019t checked for this change, so it sits at the bottom without a verdict.' : nc.length + ' of your ' + rows.length + ' aren\u2019t checked for this change, so they sit at the bottom without a verdict.') : '';
        sum.appendChild(el('p', '', 'Each stock next to its own ordinary days, ' + days + '.' + tail));
        sec.appendChild(sum);
        if (ok.length >= 2) {
          var so = el('div', 'wsx-sort');
          so.setAttribute('role', 'group');
          so.setAttribute('aria-label', 'Order');
          so.appendChild(document.createTextNode('Order: '));
          [['swing', 'Biggest swings first'], ['az', 'A to Z']].forEach(function (o) {
            var b = el('button', '', o[1]);
            b.type = 'button';
            b.setAttribute('data-wsx-order', o[0]);
            b.setAttribute('aria-pressed', WI_ORDER === o[0] ? 'true' : 'false');
            b.addEventListener('click', function () { WI_ORDER = o[0]; redraw('[data-wsx-order][aria-pressed="true"]'); });
            so.appendChild(b);
          });
          sec.appendChild(so);
        }
        var tbl = el('div', 'wst');
        tbl.setAttribute('role', 'list');
        var hd = el('div', 'wr wh');
        hd.setAttribute('aria-hidden', 'true');
        ['Company', W.bars[k] + ' vs usual', 'On days like this', 'Check'].forEach(function (x) { hd.appendChild(el('div', '', x)); });
        tbl.appendChild(hd);
        var vals = [];
        ok.forEach(function (x) { vals.push(x.r[1], x.r[2], x.r[4], x.r[5]); });
        var sc = wiScale(vals);
        function href(t) { return stockHref(t) + 'what-if/#v=basic&' + k + '=lot'; }
        function coCell(t) {
          var co = el('div', 'co');
          var a = el('a', '', d.stocks[t].n);
          a.href = href(t);
          co.appendChild(a);
          co.appendChild(el('span', '', t + (d.stocks[t].p ? ' \u00b7 ' + d.stocks[t].p : '')));
          return co;
        }
        (WI_ORDER === 'az' ? ok.slice().sort(function (a, b) { return byName(a.t, b.t); }) : bySwing).forEach(function (x) {
          var r = x.r, code = r[7];
          var row = el('div', 'wr');
          row.setAttribute('role', 'listitem');
          row.setAttribute('data-t', x.t);
          row.appendChild(coCell(x.t));
          var bars = el('div', 'wbars');
          bars.appendChild(wiBar(r[0], r[1], r[2], sc, false));
          bars.appendChild(wiBar(r[3], r[4], r[5], sc, true));
          var lab = el('div', 'rbl');
          lab.appendChild(el('span', '', wiPct(r[1]) + ' to ' + wiPct(r[2])));
          lab.appendChild(el('span', '', 'usual ' + wiPct(r[4]) + ' to ' + wiPct(r[5])));
          bars.appendChild(lab);
          bars.setAttribute('aria-label', W.bars[k] + ': ' + wiPct(r[0]) + ' middle, ' + wiPct(r[1]) + ' to ' + wiPct(r[2]) + '. Ordinary days: ' + wiPct(r[3]) + ' middle, ' + wiPct(r[4]) + ' to ' + wiPct(r[5]) + '.');
          bars.setAttribute('role', 'img');
          row.appendChild(bars);
          var v = el('div', 'v');
          v.appendChild(el('b', '', W.swing[code.charAt(0)]));
          v.appendChild(document.createTextNode(W.lean[code.charAt(1)]));
          row.appendChild(v);
          var ck = el('div', 'ck');
          ck.appendChild(el('span', 'tag2 ok', 'Checked'));
          row.appendChild(ck);
          tbl.appendChild(row);
        });
        if (nc.length) {
          tbl.appendChild(el('div', 'wsep', 'Not checked for this change, so no verdict'));
          nc.sort(function (a, b) { return byName(a.t, b.t); }).forEach(function (x) {
            var row = el('div', 'wr nc');
            row.setAttribute('role', 'listitem');
            row.setAttribute('data-t', x.t);
            row.setAttribute('data-nc', '');
            row.appendChild(coCell(x.t));
            row.appendChild(el('div', 'wbars', x.r ? 'Its ranges didn\u2019t hold up on later days.' : 'Too few past days like this.'));
            var v = el('div', 'v');
            if (x.r) { var a = el('a', '', 'Open to read loosely'); a.href = href(x.t); v.appendChild(a); }
            row.appendChild(v);
            var ck = el('div', 'ck');
            ck.appendChild(el('span', 'tag2 no', 'Not checked'));
            row.appendChild(ck);
            tbl.appendChild(row);
          });
        }
        sec.appendChild(tbl);
        sec.appendChild(el('p', 'wsx-foot', W.foot));
        var old = view.querySelector('[data-wsx]');
        if (old) old.replaceWith(sec); else view.appendChild(sec);
        function redraw(sel) { renderWhatIf(sorted); var nb = view.querySelector('[data-wsx]'); var f = nb && nb.querySelector(sel); if (f) f.focus(); }
      }

      function renderMoves(n) {
        var sec = el('section', 'sec');
        sec.setAttribute('aria-labelledby', 'h-moves');
        var ph = el('div', 'ph');
        var h = el('h2', '', 'What moves your list');
        h.id = 'h-moves';
        ph.appendChild(h);
        var src = el('span', 'src', 'Official data');
        src.title = 'FRED and the Kenneth R. French Data Library';
        ph.appendChild(src);
        sec.appendChild(ph);
        var rows = Object.keys(d.drivers).map(function (k) {
          return { k: k, who: list.filter(function (t) { return leans(d, t, k); }).sort(byName) };
        }).filter(function (r) { return r.who.length; })
          .sort(function (a, b) { return b.who.length - a.who.length; });
        var call = el('div', 'call');
        var top = rows[0];
        if (n === 1) {
          call.appendChild(el('h3', '', 'Add one more to compare'));
          call.appendChild(el('p', '', 'With two or more stocks, this shows which drivers they share.'));
        } else if (top && top.who.length >= 2) {
          call.appendChild(el('h3', '', count(top.who.length, n) + ' lean on ' + (top.k === 'dollar' ? 'the ' : '') + dname(top.k)));
          var nl = nowLine(top.k);
          var all = top.who.length === n ? (n === 2 ? 'both' : 'all ' + n) : 'these ' + top.who.length;
          call.appendChild(el('p', '', (nl ? nl[0] + ' now. ' : '') +
            tendWords(d, top.who, top.k) + '. A shift in it could move ' + all + ' together.'));
        } else {
          call.appendChild(el('h3', '', 'No economy driver is shared'));
          call.appendChild(el('p', '', 'None of the drivers we test moves two or more of these stocks.'));
        }
        sec.appendChild(call);
        var ul = el('ul', 'shd');
        ul.setAttribute('aria-label', 'Economy drivers your stocks share');
        rows.forEach(function (r) {
          var li = el('li');
          li.appendChild(el('span', 'name', d.drivers[r.k]));
          var met = el('span', 'meter');
          var m = el('span', 'm');
          m.setAttribute('aria-hidden', 'true');
          var fill = el('i');
          fill.style.width = Math.round(r.who.length / n * 100) + '%';
          m.appendChild(fill);
          met.appendChild(m);
          met.appendChild(document.createTextNode(r.who.length + ' of ' + n));
          li.appendChild(met);
          var nl = nowLine(r.k);
          li.appendChild(el('span', 'now', (nl ? upper(nl[1]) + ' now \u00b7 ' : '') + pullWords(d, r.who, r.k)));
          var who = el('span', 'who');
          who.appendChild(el('b', '', count(r.who.length, n) + ':'));
          who.appendChild(document.createTextNode(' ' + tendWords(d, r.who, r.k)));
          li.appendChild(who);
          ul.appendChild(li);
        });
        if (!rows.length) ul.appendChild(el('li', 'small', 'None of the economy drivers we test moves these stocks clearly.'));
        sec.appendChild(ul);
        var groups = {};
        list.forEach(function (t) { var g = d.stocks[t].p; if (g) (groups[g] = groups[g] || []).push(t); });
        Object.keys(groups).filter(function (g) { return groups[g].length >= 2; }).sort().forEach(function (g) {
          var p = el('p', 'same');
          p.appendChild(el('b', '', 'Same group:'));
          p.appendChild(document.createTextNode(' ' + names(groups[g].sort(byName), d) + ' are in the same group on our list, ' + lower(g) + '.'));
          sec.appendChild(p);
        });
        sec.appendChild(el('p', 'tiny', 'Each company\u2019s own results and product plans aren\u2019t shared, so they aren\u2019t counted here. Based on moves over the last 6 months. A recent lean, not a forecast.'));
        view.appendChild(sec);
        view.appendChild(el('p', 'note-box', 'My list shows what your stocks share. What if, across your list orders them by how much they swung on past days like a change, not by which is better to own. It doesn\u2019t suggest anything to buy or sell. The list is kept in this browser and in the page link, and isn\u2019t sent to us.'));
      }

      function evLi(name, date, tests, who) {
        var li = el('li');
        var top = el('span', 'ev-top');
        top.appendChild(el('span', 'ev-name', name));
        top.appendChild(el('span', 'ev-date', date));
        li.appendChild(top);
        if (tests) li.appendChild(el('span', 'ev-tests', tests));
        if (who) li.appendChild(el('span', 'ev-who', who));
        return li;
      }
      function renderRail(n, sorted) {
        var sec = el('section', 'panel');
        sec.setAttribute('aria-labelledby', 'h-up');
        var ph = el('div', 'ph');
        var h = el('h3', '', 'Coming up for your list');
        h.id = 'h-up';
        ph.appendChild(h);
        ph.appendChild(el('span', 'src', 'Official data'));
        sec.appendChild(ph);
        var dates = d.dates.map(function (x) {
          return { date: x[0], label: x[1], tests: x[2],
                   who: list.filter(function (t) { return x[2].some(function (k) { return leans(d, t, k); }); }).sort(byName) };
        }).filter(function (x) { return x.who.length; });
        sec.appendChild(el('p', 'kicker', 'Economy dates'));
        var ul = el('ul', 'events');
        dates.forEach(function (x) {
          var whoTxt = x.who.length === n ? (n === 1 ? names(x.who, d) : 'all ' + n + ' of yours')
            : x.who.length + ' of your ' + n + ' \u00b7 ' + (x.who.length <= 3 ? names(x.who, d)
              : 'all but ' + names(list.filter(function (t) { return x.who.indexOf(t) === -1; }).sort(byName), d));
          ul.appendChild(evLi(x.label, niceDate(x.date),
            'Tests ' + x.tests.map(function (k) { return (k === 'dollar' ? 'the ' : '') + dname(k); }).join(' and '), whoTxt));
        });
        if (!dates.length) ul.appendChild(el('li', 'small', 'None of the next economy dates tests a driver your stocks lean on.'));
        sec.appendChild(ul);
        var res = sorted.filter(function (t) { return d.stocks[t].r; })
          .sort(function (a, b) { return d.stocks[a].r < d.stocks[b].r ? -1 : 1; });
        if (res.length) {
          sec.appendChild(el('p', 'kicker', 'Results'));
          var rl = el('ul', 'events');
          res.forEach(function (t) { rl.appendChild(evLi(short(d.stocks[t].n), niceDate(d.stocks[t].r), 'Quarterly results, expected')); });
          sec.appendChild(rl);
          sec.appendChild(el('p', 'tiny', 'Results dates are our estimate from each company\u2019s past filing dates until it announces one.'));
        }
        rail.appendChild(sec);
      }

      function render() {
        var n = list.length;
        view.innerHTML = '';
        rail.innerHTML = '';
        sub.textContent = n ? n + ' of ' + MAX + ' stocks \u00b7 saved in this browser' : '0 of ' + MAX + ' stocks';
        openBtn.hidden = !n || n >= MAX;
        copyBtn.hidden = !n;
        note.textContent = n >= MAX ? 'My list is full at ' + MAX + ' stocks. Remove one to add another.' : '';
        view.parentNode.classList.toggle('is-empty', !n);
        if (!n) { renderEmpty(); return; }
        var sorted = list.slice().sort(byName);
        renderStocks(sorted);
        renderWhatIf(sorted);
        renderMoves(n);
        renderRail(n, sorted);
        if (window.PriceChart) window.PriceChart.renderAll();
      }

      function paintPick() {
        pick.innerHTML = '';
        pickNote.textContent = list.length + ' of ' + MAX + ' on your list. Stocks already on it don\u2019t show here.';
        if (!norm(aq.value)) { pick.appendChild(el('li', 'tiny', 'Type a company name or ticker.')); return; }
        var hits = matches(d.stocks, aq.value, list);
        if (!hits.length) { pick.appendChild(el('li', 'tiny', msg('none', 'No company on our list matches.'))); return; }
        hits.forEach(function (t) {
          var li = el('li');
          var co = el('span', 'co');
          co.appendChild(el('b', '', d.stocks[t].n));
          co.appendChild(el('span', '', t));
          li.appendChild(co);
          var b = addBtn('Add', 'btn sm', function () { setList(list.concat([t])); sheet.close(); });
          b.setAttribute('aria-label', 'Add ' + d.stocks[t].n + ' to My list');
          li.appendChild(b);
          pick.appendChild(li);
        });
      }
      function openSheet() {
        if (list.length >= MAX) return;
        aq.value = '';
        paintPick();
        if (sheet.showModal) sheet.showModal(); else sheet.setAttribute('open', '');
        aq.focus();
      }
      aq.addEventListener('input', paintPick);
      aq.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter') return;
        e.preventDefault();
        var first = pick.querySelector('button');
        if (first) first.click();
      });
      sheet.addEventListener('click', function (e) { if (e.target === sheet) sheet.close(); });
      openBtn.addEventListener('click', openSheet);
      copyBtn.addEventListener('click', function () {
        var label = copyBtn.querySelector('span');
        var done = function (ok) {
          label.textContent = ok ? 'Link copied' : 'Copy the address bar';
          setTimeout(function () { label.textContent = 'Copy link'; }, 2500);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(window.location.href).then(function () { done(true); }, function () { done(false); });
        } else { done(false); }
      });
      window.addEventListener('hashchange', function () { setList(fromHash() || []); });
      setList(list);
    }).catch(function () {
      view.innerHTML = '';
      view.appendChild(el('p', 'small', 'My list couldn\u2019t load just now. Try again in a moment.'));
    });
  }

  // -------------------------------------------------------------- rulers --
  function pct(score) { return Math.max(0, Math.min(100, (Number(score) + 3) / 6 * 100)); }

  function rulers() {
    Array.prototype.forEach.call(document.querySelectorAll('.ruler[data-score]'), function (r) {
      var dot = r.querySelector('.dot');
      var rng = r.querySelector('.rng');
      dot.style.left = pct(r.getAttribute('data-score')) + '%';
      var lo = r.getAttribute('data-low'), hi = r.getAttribute('data-high');
      if (rng && lo !== '' && hi !== '') {
        rng.style.left = pct(lo) + '%';
        rng.style.width = (pct(hi) - pct(lo)) + '%';
      }
      r.classList.add('ready');
    });
  }

  function late() {
    var e = document.querySelector('.late[data-updated]');
    if (!e) return;
    var d = new Date(e.getAttribute('data-updated') + 'T00:00:00Z');
    if (!isNaN(d) && (Date.now() - d.getTime()) / 86400000 > 9) e.hidden = false;
  }

  // Financials period switch (8 quarters, 5 years, Max): shows one of the
  // three server-drawn chart sets and its table.
  function periods() {
    Array.prototype.forEach.call(document.querySelectorAll('.seg [data-period]'), function (b) {
      b.addEventListener('click', function () {
        var part = b.closest('.part');
        var p = b.getAttribute('data-period');
        Array.prototype.forEach.call(part.querySelectorAll('.seg [data-period]'), function (x) {
          x.setAttribute('aria-pressed', x === b ? 'true' : 'false');
        });
        Array.prototype.forEach.call(part.querySelectorAll('.charts[data-period], .fin-table[data-period]'), function (x) {
          x.hidden = x.getAttribute('data-period') !== p;
        });
      });
    });
  }

  // Stock page section bar (professional template, Dec 17): marks the link
  // for the section in view.
  function secbar() {
    var links = document.querySelectorAll('.secbar a[href^="#"], .sb-sec a[href^="#"]');
    if (!links.length || !window.IntersectionObserver) return;
    var byId = {};
    Array.prototype.forEach.call(links, function (a) { byId[a.getAttribute('href').slice(1)] = a; });
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting || !byId[e.target.id]) return;
        Array.prototype.forEach.call(links, function (a) { a.removeAttribute('aria-current'); });
        byId[e.target.id].setAttribute('aria-current', 'true');
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    Object.keys(byId).forEach(function (id) {
      var el = document.getElementById(id);
      if (el) seen.observe(el);
    });
  }

  // Phone header Menu (design approved Dec 30): How it works, Data sources,
  // All companies and My list, which the phone header has no room for.
  function menu() {
    var b = document.querySelector('[data-menu]');
    var p = document.getElementById('site-menu');
    if (!b || !p) return;
    function set(open) { p.hidden = !open; p.classList.toggle('open', open); b.setAttribute('aria-expanded', open ? 'true' : 'false'); }
    b.addEventListener('click', function (e) { e.stopPropagation(); set(p.hidden); });
    document.addEventListener('click', function (e) { if (!p.hidden && !p.contains(e.target) && e.target !== b) set(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !p.hidden) { set(false); b.focus(); } });
  }

  // Start from a what if on home (design approved Dec 30): the chips show one
  // change's panel at a time; every panel is built into the page.
  function whatIfHome() {
    var chips = document.querySelectorAll('[data-whm]');
    Array.prototype.forEach.call(chips, function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-whm');
        Array.prototype.forEach.call(chips, function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        Array.prototype.forEach.call(document.querySelectorAll('[data-whm-p]'), function (p) { p.hidden = p.getAttribute('data-whm-p') !== k; });
      });
    });
  }

  function start() {
    menu();
    whatIfHome();
    Array.prototype.forEach.call(document.querySelectorAll('form[data-search]'), suggest);
    filter();
    rulers();
    late();
    periods();
    secbar();
    showCount(readList());
    addButton();
    myListPage();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
