// Your score (stock page rethink, design approved Dec 30, 2026): the experts
// you pick, each with a weight, saved in this browser and used on every stock
// page. Each picked expert's latest call on this stock counts +1 positive,
// 0 neutral or -1 negative, times the weight (Low 1, Med 2, High 3); calls
// over a year old don't count. The average shows from -100 to +100.
(function () {
  'use strict';
  var KEY = 'experts:picks';
  var root = document.querySelector('[data-experts]');
  var src = document.getElementById('ex-data');
  if (!root || !src) return;
  var data;
  try { data = JSON.parse(src.textContent); } catch (e) { return; }
  var asof = new Date(data.asof + 'T00:00:00Z');

  function read() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || '{}');
      var out = {};
      if (v && typeof v === 'object' && !Array.isArray(v)) {
        Object.keys(v).forEach(function (k) { var w = +v[k]; if (w === 1 || w === 2 || w === 3) out[k] = w; });
      }
      return out;
    } catch (e) { return {}; }
  }
  function save(p) { try { localStorage.setItem(KEY, JSON.stringify(p)); } catch (e) { /* private mode */ } }

  function band(x) {
    if (x >= 60) return 'Strongly positive';
    if (x >= 20) return 'Leans positive';
    if (x > -20) return 'Mixed';
    if (x > -60) return 'Leans negative';
    return 'Strongly negative';
  }
  function signed(x) { return x > 0 ? '+' + x : x < 0 ? '\u2212' + Math.abs(x) : '0'; }

  // The score from the picks: {score, used, picked} or score null.
  function score(p) {
    var num = 0, den = 0, used = 0, picked = 0;
    data.voices.forEach(function (v) {
      var w = p[v.k];
      if (!w) return;
      picked += 1;
      if (v.s === null || v.s === undefined || !v.d) return;
      var age = (asof - new Date(v.d + 'T00:00:00Z')) / 86400000;
      if (age > data.old) return;
      num += w * v.s; den += w; used += 1;
    });
    return { score: den ? Math.round(num / den * 100) : null, used: used, picked: picked };
  }

  function paint() {
    var p = read();
    var r = score(p);
    var tile = document.querySelector('[data-myscore]');
    var box = root.querySelector('[data-msbox]');
    var name = (document.querySelector('h1') || {}).textContent || 'this stock';
    var of = r.used + ' of your ' + r.picked + ' expert' + (r.picked === 1 ? '' : 's');
    if (tile) {
      var g = tile.querySelector('[data-ms-g]'), d = tile.querySelector('[data-ms-d]');
      var mark = tile.querySelector('[data-ms-mark]'), sc = tile.querySelector('[data-ms-scale]');
      tile.classList.toggle('none', r.score === null);
      if (r.score === null) {
        g.textContent = 'No score yet';
        d.innerHTML = '';
        d.appendChild(document.createTextNode(r.picked ? 'None of your ' + r.picked + ' experts has a call on ' + name + ' from the past year. ' : 'Pick experts below to build your own score. '));
        var a = document.createElement('a'); a.href = '#experts'; a.textContent = r.picked ? 'Change picks' : 'Pick experts';
        d.appendChild(a);
        if (mark) mark.setAttribute('hidden', '');
        if (sc) sc.setAttribute('aria-label', 'No score yet');
      } else {
        g.textContent = band(r.score) + ' ';
        var b = document.createElement('b'); b.textContent = signed(r.score); g.appendChild(b);
        d.innerHTML = '';
        d.appendChild(document.createTextNode('From ' + of + (r.used <= 2 ? ', so read it lightly' : '') + ' \u00b7 '));
        var l = document.createElement('a'); l.href = '#experts'; l.textContent = 'See their calls and change picks';
        d.appendChild(l);
        if (mark) { mark.removeAttribute('hidden'); mark.setAttribute('x', String(98 + r.score * 0.98)); }
        if (sc) sc.setAttribute('aria-label', 'Your score ' + signed(r.score) + ' on a scale from minus 100 to plus 100');
      }
    }
    if (box) {
      var t = r.score === null
        ? (r.picked ? 'No score yet: none of your ' + r.picked + ' experts has a call on ' + name + ' from the past year.' : 'No score yet. Tick experts below and give each one Low, Med or High.')
        : 'Your score: ' + band(r.score) + ' ' + signed(r.score) + ', from ' + of + (r.used <= 2 ? ', so read it lightly' : '') + '. It sits at the top of the page and changes as soon as you tick an expert or change a weight.';
      box.textContent = '';
      var para = document.createElement('p'); para.textContent = t; box.appendChild(para);
      box.classList.toggle('on', r.score !== null);
    }
    Array.prototype.forEach.call(document.querySelectorAll('[data-pick]'), function (c) {
      var k = c.getAttribute('data-pick');
      c.checked = !!p[k];
      var row = c.closest('tr'); if (row) row.classList.toggle('picked', !!p[k]);
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-weight]'), function (g) {
      var w = p[g.getAttribute('data-weight')] || 0;
      Array.prototype.forEach.call(g.querySelectorAll('[data-w]'), function (b) {
        b.setAttribute('aria-pressed', +b.getAttribute('data-w') === w ? 'true' : 'false');
      });
    });
    var mine = root.querySelector('[data-filter="mine"]');
    if (mine) mine.textContent = 'Your experts ' + Object.keys(p).filter(function (k) { return k !== 'ceo'; }).length;
    filter(current);
  }

  var current = 'all';
  function filter(f) {
    current = f;
    var p = read();
    Array.prototype.forEach.call(root.querySelectorAll('.vt:not(.ceo-t) tbody tr'), function (tr) {
      var k = tr.getAttribute('data-row'), kind = tr.getAttribute('data-kind');
      tr.hidden = !(f === 'all' || (f === 'mine' && p[k]) || f === kind);
    });
    Array.prototype.forEach.call(root.querySelectorAll('[data-filter]'), function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-filter') === f ? 'true' : 'false');
    });
  }

  root.addEventListener('change', function (e) {
    var c = e.target.closest('[data-pick]');
    if (!c) return;
    var p = read(), k = c.getAttribute('data-pick');
    if (c.checked) p[k] = p[k] || 2; else delete p[k];
    save(p); paint();
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-w]');
    if (b) {
      var g = b.closest('[data-weight]'), p = read();
      p[g.getAttribute('data-weight')] = +b.getAttribute('data-w');
      save(p); paint();
      return;
    }
    var f = e.target.closest('[data-filter]');
    if (f) filter(f.getAttribute('data-filter'));
  });
  window.addEventListener('storage', function (e) { if (e.key === KEY) paint(); });
  paint();
})();
