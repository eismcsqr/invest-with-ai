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
      dataP = fetch(root + 'assets/stocks.json', { credentials: 'same-origin' })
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

  function addButton() {
    var b = document.querySelector('[data-add]');
    if (!b) return;
    var t = b.getAttribute('data-add');
    var msg = el('p', 'tiny list-msg');
    msg.setAttribute('aria-live', 'polite');
    b.parentNode.insertBefore(msg, b.nextSibling);
    function paint() {
      var on = readList().indexOf(t) !== -1;
      b.setAttribute('aria-pressed', String(on));
      b.textContent = on ? 'On my list ✓' : 'Add to my list';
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
  function lower(s) { return s.charAt(0).toLowerCase() + s.slice(1); }
  function names(ts, d) {
    var n = ts.map(function (t) { return d.stocks[t].n; });
    return n.length < 2 ? n.join('') : n.slice(0, -1).join(', ') + ' and ' + n[n.length - 1];
  }
  function nowWord(s) { return s > 0 ? 'helping now' : s < 0 ? 'weighing now' : 'no clear pull now'; }
  function niceDate(iso) {
    var p = iso.split('-');
    var m = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][Number(p[1]) - 1];
    return m + ' ' + Number(p[2]);
  }
  function leans(d, t, k) { return d.stocks[t].e[k] && d.stocks[t].e[k][0] !== 0; }

  function myListPage() {
    var view = document.querySelector('[data-list-view]');
    if (!view) return;
    var chips = document.querySelector('[data-chips]');
    var sheet = document.querySelector('[data-add-sheet]');
    var openBtn = document.querySelector('[data-open-add]');
    var aq = document.getElementById('aq');
    var pick = document.querySelector('[data-pick]');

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

      function render() {
        chips.innerHTML = '';
        list.forEach(function (t) {
          var li = el('li', 'chip');
          var a = el('a', '', t);
          a.href = stockHref(t);
          a.title = d.stocks[t].n;
          var x = el('button', 'x', '×');
          x.type = 'button';
          x.setAttribute('aria-label', 'Remove ' + d.stocks[t].n);
          x.addEventListener('click', function () { setList(list.filter(function (y) { return y !== t; })); });
          li.appendChild(a);
          li.appendChild(x);
          chips.appendChild(li);
        });
        openBtn.hidden = list.length >= MAX;
        view.innerHTML = '';
        if (!list.length) {
          var empty = el('section', 'card');
          empty.appendChild(el('h2', '', 'Start with the stocks you own or follow'));
          empty.appendChild(el('p', 'small', 'Add two or more to see which economy drivers they share and which dates test several of them at once.'));
          var b = el('button', 'btn', 'Add a stock');
          b.type = 'button';
          b.addEventListener('click', openSheet);
          empty.appendChild(b);
          view.appendChild(empty);
          return;
        }
        var n = list.length;
        var rows = Object.keys(d.drivers).map(function (k) {
          return { k: k, who: list.filter(function (t) { return leans(d, t, k); }) };
        }).filter(function (r) { return r.who.length; })
          .sort(function (a, b) { return b.who.length - a.who.length; });

        // The headline: the driver most of the list leans on.
        var call = el('section', 'call');
        var top = rows[0];
        if (n === 1) {
          call.appendChild(el('h2', '', 'Add one more to compare'));
          call.appendChild(el('p', 'small', 'With two or more stocks, this shows which drivers they share.'));
        } else if (top && top.who.length >= 2) {
          call.appendChild(el('h2', '', top.who.length + ' of ' + n + ' lean on ' + lower(d.drivers[top.k])));
          call.appendChild(el('p', 'small', names(top.who, d) + ' are in groups that have tended to react to ' +
            lower(d.drivers[top.k]) + '. A shift in it could move them together.'));
        } else {
          call.appendChild(el('h2', '', 'No economy driver is shared'));
          call.appendChild(el('p', 'small', 'None of the drivers we test moves two or more of these stocks.'));
        }
        view.appendChild(call);

        // Shared drivers.
        var box = el('section', 'card');
        box.appendChild(el('h2', '', 'Shared drivers'));
        box.appendChild(el('p', 'small', 'How many of your stocks each economy driver has tended to move. Open one to see which way it leans for each.'));
        var ul = el('ul', 'shared');
        rows.forEach(function (r) {
          var li = el('li');
          var det = el('details');
          var sum = el('summary');
          var head = el('span', 'row');
          head.appendChild(el('span', 'name', d.drivers[r.k]));
          head.appendChild(el('span', 'tiny', r.who.length + ' of ' + n));
          sum.appendChild(head);
          var met = el('span', 'met');
          var fill = el('i');
          fill.style.width = (r.who.length / n * 100) + '%';
          met.appendChild(fill);
          sum.appendChild(met);
          det.appendChild(sum);
          var inner = el('ul', 'whos');
          r.who.forEach(function (t) {
            var w = el('li');
            var a = el('a', '', d.stocks[t].n);
            a.href = stockHref(t);
            w.appendChild(a);
            w.appendChild(el('span', 'tiny', nowWord(d.stocks[t].e[r.k][1])));
            inner.appendChild(w);
          });
          det.appendChild(inner);
          li.appendChild(det);
          ul.appendChild(li);
        });
        if (!rows.length) ul.appendChild(el('li', 'small', 'None of the economy drivers we test moves these stocks clearly.'));
        box.appendChild(ul);
        var groups = {};
        list.forEach(function (t) { var g = d.stocks[t].g; (groups[g] = groups[g] || []).push(t); });
        Object.keys(groups).filter(function (g) { return groups[g].length >= 2; }).forEach(function (g) {
          box.appendChild(el('p', 'small', 'Same industry group, ' + lower(g) + ': ' + names(groups[g], d) +
            ' (' + groups[g].length + ' of ' + n + '). They share one industry reading.'));
        });
        box.appendChild(el('p', 'tiny', 'Company readings are each company\'s own, so they aren\'t counted as shared.'));
        view.appendChild(box);

        // Dates that test several at once.
        var dates = d.dates.map(function (x) {
          return { date: x[0], label: x[1], tests: x[2],
                   who: list.filter(function (t) { return x[2].some(function (k) { return leans(d, t, k); }); }) };
        }).filter(function (x) { return x.who.length; });
        if (dates.length) {
          var dbox = el('section', 'card');
          dbox.appendChild(el('h2', '', 'Dates that test several at once'));
          var dl = el('ul', 'events');
          dates.forEach(function (x) {
            var li = el('li');
            var top2 = el('span', 'ev-top');
            top2.appendChild(el('span', 'ev-name', x.label));
            top2.appendChild(el('span', 'ev-date', niceDate(x.date)));
            li.appendChild(top2);
            li.appendChild(el('span', 'ev-tests', 'Tests ' + x.tests.map(function (k) { return lower(d.drivers[k]); }).join(' and ') +
              ' · ' + x.who.length + ' of your ' + n));
            dl.appendChild(li);
          });
          dbox.appendChild(dl);
          view.appendChild(dbox);
        }
      }

      function paintPick() {
        pick.innerHTML = '';
        if (!norm(aq.value)) { pick.appendChild(el('li', 'tiny', 'Type a company name or ticker.')); return; }
        var hits = matches(d.stocks, aq.value, list);
        if (!hits.length) { pick.appendChild(el('li', 'tiny', msg('none', 'No S&P 500 company matches.'))); return; }
        hits.forEach(function (t) {
          var li = el('li');
          var b = el('button', 'pick-b');
          b.type = 'button';
          b.appendChild(el('span', '', d.stocks[t].n));
          b.appendChild(el('span', 'tk', t));
          b.addEventListener('click', function () { setList(list.concat([t])); sheet.close(); });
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
      window.addEventListener('hashchange', function () { setList(fromHash() || []); });
      setList(list);
    }).catch(function () {
      view.innerHTML = '';
      view.appendChild(el('p', 'small', 'My list couldn\'t load just now. Try again in a moment.'));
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
    var links = document.querySelectorAll('.secbar a[href^="#"]');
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

  function start() {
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
