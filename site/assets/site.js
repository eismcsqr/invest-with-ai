/* Invest with AI, Basic site: search on the home page, score rulers and the
   "update is late" line. No data leaves the page; nothing is stored. */
(function () {
  'use strict';

  function norm(s) { return (s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }

  function search() {
    var box = document.getElementById('q');
    var items = document.querySelectorAll('.stock-list li');
    var count = document.getElementById('q-count');
    if (!box || !items.length) return;
    function run() {
      var q = norm(box.value);
      var shown = 0;
      Array.prototype.forEach.call(items, function (li) {
        var hay = li.getAttribute('data-k') || '';
        var hit = !q || hay.indexOf(q) !== -1;
        li.hidden = !hit;
        if (hit) shown += 1;
      });
      if (count) count.textContent = q ? shown + (shown === 1 ? ' match' : ' matches') : '';
    }
    box.addEventListener('input', run);
    box.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter') return;
      var first = document.querySelector('.stock-list li:not([hidden]) a');
      if (first) { e.preventDefault(); window.location.href = first.getAttribute('href'); }
    });
    run();
  }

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
    var el = document.querySelector('.late[data-updated]');
    if (!el) return;
    var d = new Date(el.getAttribute('data-updated') + 'T00:00:00Z');
    if (!isNaN(d) && (Date.now() - d.getTime()) / 86400000 > 9) el.hidden = false;
  }

  function start() { search(); rulers(); late(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
