/* What if (design approved Dec 30, 2026; longer windows Dec 30). Replays real past days like the
   changes a person picks, 10,000 times, next to ordinary days; does the math
   on their own numbers; re-ranks sales growth against peers. The peer
   re-rank and the math mirror scripts/what_if_view.py (rerank, your_math),
   and tests/what_if_flow.py checks them against it in a browser. */
(function () {
  "use strict";
  var root = document.querySelector("[data-whatif]");
  var raw = document.getElementById("wi-data");
  if (!root || !raw) return;
  var D = JSON.parse(raw.textContent);
  var N = 10000;
  var DAYS = { rates: 1, inflation: 1, tariffs: 2, oil: 2, war: 2 };
  var BASE_DIR = { rates: "up", inflation: "hot", tariffs: "new", oil: "jump", war: "shock" };
  var STEP_WORD = { little: "A little", lot: "A lot", extreme: "Extreme", custom: "Custom" };
  var NAMES = { rates: "Interest rates", inflation: "Inflation", tariffs: "Tariff action", oil: "Oil price shock", war: "War or major attack" };
  var DIR_WORD = { up: "up", down: "down", hot: "hotter", cool: "cooler", "new": "new tariffs", deal: "trade deal", jump: "jump", drop: "drop", shock: "" };
  var KIND = { rates: "Fed days", inflation: "inflation reports", tariffs: "tariff actions", oil: "oil price moves", war: "war or attack days" };
  var BANDS = [[80, 1.0], [60, 0.5], [40, 0.0], [20, -0.5], [-1, -1.0]];
  var PEER_BANDS = [[2.25, "Well above peers"], [0.75, "Above peers"], [-0.75, "In line with peers"], [-2.25, "Below peers"], [-99, "Well below peers"]];
  // How long after the news (Kshitij, Dec 30: "1 and 2"). The day of the
  // news replays one past day per change and adds them up; 1 month and 3
  // months follow each past day for 21 or 63 trading days, and with more than
  // one change on, each run starts on a past day of one of them (so no stretch
  // is counted twice). 3 months is always marked not checked.
  var WIN = "day";
  // How we work it out (approved Dec 30): the stock's own past days (the
  // standard), Similar stocks or the Learning model. The two tested ways are
  // for the day of the news only; a longer window always uses the standard.
  var METHOD = "own";
  var METHODS = { own: "This stock's past days", similar: "Similar stocks", model: "Learning model" };
  var WINS = {
    day: { tab: "Day of the news", ord: "Ordinary days", vs: "usual", bin: 1 },
    "1m": { tab: "1 month", you: "Month after the news", ord: "Ordinary months", vs: "an ordinary month", span: "month", days: 21, bin: 3 },
    "3m": { tab: "3 months", you: "3 months after", ord: "Ordinary 3 months", vs: "an ordinary 3 months", span: "3 months", days: 63, bin: 6 }
  };
  var FACTOR_WORDS = { "1": "Well above peers", "0.5": "Above peers", "0": "In line with peers", "-0.5": "Below peers", "-1": "Well below peers" };

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  // A result that rounds to zero shows as 0.0%, never "\u22120.0%" or "+0.0%".
  function pct(x, nd) {
    nd = nd == null ? 1 : nd;
    var s = (x * 100).toFixed(nd);
    if (Number(s) === 0) return (0).toFixed(nd) + "%";
    return (Number(s) > 0 ? "+" + s : s.replace("-", "\u2212")) + "%";
  }
  function money(x) {
    var a = Math.abs(x), s = a >= 1e12 ? (a / 1e12).toFixed(2) + "T" : a >= 1e9 ? (a / 1e9).toFixed(1) + "B" : (a / 1e6).toFixed(0) + "M";
    return (x < 0 ? "\u2212$" : "$") + s;
  }
  // Seeded, so the same picks give the same numbers every time.
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function q(sorted, p) { return sorted[Math.max(0, Math.min(sorted.length - 1, Math.round(p * (sorted.length - 1))))]; }
  function stats(xs) {
    var s = xs.slice().sort(function (a, b) { return a - b; });
    var fell = 0; for (var i = 0; i < s.length; i++) if (s[i] < 0) fell++;
    return { mid: q(s, 0.5), lo: q(s, 0.1), hi: q(s, 0.9), bad: q(s, 0.05), fell: fell / s.length, sorted: s };
  }

  // ---- peers and math (mirror of what_if_view.py) ----
  function percentile(v, peers) {
    var lo = 0, hi = peers.length, a, b;
    a = lo; b = hi; while (a < b) { var m = (a + b) >> 1; if (peers[m] < v) a = m + 1; else b = m; } lo = a;
    a = lo; b = peers.length; while (a < b) { var m2 = (a + b) >> 1; if (peers[m2] <= v) a = m2 + 1; else b = m2; } hi = a;
    return 100 * (lo + 0.5 * (hi - lo)) / Math.max(1, peers.length);
  }
  function band(p) { for (var i = 0; i < BANDS.length; i++) if (p >= BANDS[i][0]) return BANDS[i][1]; return -1; }
  function peerLabel(s) { for (var i = 0; i < PEER_BANDS.length; i++) if (s >= PEER_BANDS[i][0]) return PEER_BANDS[i][1]; return PEER_BANDS[PEER_BANDS.length - 1][1]; }
  function rerank(pin, gNew) {
    if (!pin || pin.score == null || pin.counts.indexOf("growth") < 0) return null;
    var gm = {}, k;
    for (k in pin.growth) gm[k] = pin.growth[k].pct;
    var rg = pin.growth.rev_growth;
    if (gNew != null && rg) {
      gm.rev_growth = percentile(gNew, pin.rev_growth_peers);
      var ra = pin.growth.rev_accel;
      if (ra) gm.rev_accel = percentile(ra.value + (gNew - rg.value), pin.rev_accel_peers);
    }
    var keys = Object.keys(gm); if (!keys.length) return null;
    var sum = 0; keys.forEach(function (x) { sum += gm[x]; });
    var reading = band(sum / keys.length);
    var reads = {}; for (k in pin.factors) reads[k] = pin.factors[k];
    reads.growth = reading;
    var sw = 0, tot = 0;
    pin.counts.forEach(function (f) { sw += pin.weights[f]; tot += pin.weights[f] * reads[f]; });
    var score = 3 * tot / sw;
    return { growth: FACTOR_WORDS[String(reading)], label: peerLabel(score), score: Math.round(score * 1e4) / 1e4 };
  }
  function yourMath(val, gNow, gPick, pePick) {
    if (!val || !val.pe_now || gNow == null) return null;
    var g = gPick == null ? gNow : gPick, pe = pePick == null ? val.pe_now : pePick;
    var earn = val.revenue_ttm * (1 + g) * val.net_margin;
    var value = earn * pe;
    return { earnings: earn, revenue: val.revenue_ttm * (1 + g), pe: pe, value: value, pct: value / val.market_value - 1 };
  }

  // ---- reading the controls ----
  function view() { return root.querySelector('[data-mode] [aria-pressed="true"]').getAttribute("data-v"); }
  function box() { return root.querySelector('[data-view="' + view() + '"]'); }
  function segVal(scope, name) { var b = scope.querySelector('[data-seg="' + name + '"] [aria-pressed="true"]'); return b ? b.getAttribute("data-v") : null; }
  function picks() {
    var b = box(), out = { market: [], growth: null, pe: null, missing: [], win: WIN };
    b.querySelectorAll("[data-lever]").forEach(function (lv) {
      var key = lv.getAttribute("data-lever"), sw = lv.querySelector("[data-sw]");
      if (!sw || sw.getAttribute("aria-pressed") !== "true") return;
      var step = segVal(lv, key + "-step");
      if (key === "growth" || key === "pe") {
        var v = null;
        if (step === "custom") { var inp = lv.querySelector("input"); var n = parseFloat(inp && inp.value); if (!isNaN(n)) v = key === "growth" ? n / 100 : n; }
        else if (key === "growth" && D.growth) v = D.growth.steps[step];
        else if (key === "pe" && D.val && D.val.pe_steps) v = D.val.pe_steps[step];
        if (v != null && !(key === "pe" && v <= 0)) out[key] = { step: step, v: v };
        return;
      }
      var dir = segVal(lv, key + "-dir") || BASE_DIR[key];
      var ch = D.changes[key] && D.changes[key][dir];
      var tab = ch && (WIN === "day" ? ch : ch.w && ch.w[WIN]);
      var info = tab && tab.steps[step];
      if (info) out.market.push({ key: key, dir: dir, step: step, info: info, check: tab.check, gcheck: tab.gcheck });
      else if (ch && ch.steps[step]) out.missing.push(key);
    });
    // A tested way in place of the standard (day of the news only).
    out.method = METHOD !== "own" && WIN === "day" && D.models && D.models[METHOD] ? METHOD : "own";
    out.methodAsked = METHOD;
    if (out.method !== "own") {
      var MC = D.models[out.method].changes;
      out.market.forEach(function (c) {
        var t2 = MC[c.key] && MC[c.key][c.dir];
        if (t2 && t2.steps[c.step]) { c.info = t2.steps[c.step]; c.check = t2.check; c.gcheck = null; }
      });
      out.own = !!D.own;
      out.ordinary = D.own ? D.ordinary : (D.gordinary || D.ordinary);
      return out;
    }
    // One source for the whole run: the stock's own days only when every
    // change has them, else the group's for every change and for ordinary days.
    out.own = D.own && out.market.length > 0 && out.market.every(function (c) { return c.info.src === "own"; });
    if (!out.own) out.market.forEach(function (c) { if (c.info.g) { c.info = c.info.g; c.check = c.gcheck || c.check; } });
    out.ordinary = WIN === "day" ? (out.own ? D.ordinary : (D.gordinary || D.ordinary))
      : (out.own ? D.ordw[WIN] : (D.gordw[WIN] || D.ordw[WIN]));
    return out;
  }

  // ---- the run ----
  function run(p) {
    var r = rng(20261230), scen = new Array(N), ord = new Array(N), k = 0, i, j;
    if (p.win !== "day") {
      // Longer windows: each run picks one of the changes that are on, then
      // one of its past days followed for the window; ordinary stretches of
      // the same length beside it.
      for (i = 0; i < N; i++) {
        var mm = p.market[Math.floor(r() * p.market.length)].info.m;
        scen[i] = mm[Math.floor(r() * mm.length)];
        ord[i] = p.ordinary[Math.floor(r() * p.ordinary.length)];
      }
      return { you: stats(scen), ord: stats(ord), days: WINS[p.win].days };
    }
    p.market.forEach(function (c) { k += DAYS[c.key]; });
    for (i = 0; i < N; i++) {
      var tot = 1;
      for (j = 0; j < p.market.length; j++) { var m = p.market[j].info.m; tot *= 1 + m[Math.floor(r() * m.length)]; }
      scen[i] = tot - 1;
      var o = 1;
      for (j = 0; j < k; j++) o *= 1 + p.ordinary[Math.floor(r() * p.ordinary.length)];
      ord[i] = o - 1;
    }
    return { you: stats(scen), ord: stats(ord), days: k };
  }

  function curve(a, b, binW) {
    binW = binW || 1;
    var W = root.clientWidth < 700 ? 330 : 560, H = W > 400 ? 190 : 200, L = W > 400 ? 36 : 20, R = W - (W > 400 ? 12 : 8), T = 14, B = W > 400 ? 150 : 156;
    function hist(s) { var h = {}, v; for (v = -7; v <= 7; v++) h[v] = 0; s.forEach(function (x) { var bin = Math.round(x * 100 / binW); if (bin >= -7 && bin <= 7) h[bin]++; }); return h; }
    var ha = hist(a.sorted), hb = hist(b.sorted), mx = 1, v;
    for (v = -7; v <= 7; v++) mx = Math.max(mx, ha[v], hb[v]);
    function X(v) { return L + (v + 7) * (R - L) / 14; }
    function Y(c) { return B - (c / mx) * (B - T); }
    var pa = [], pb = [];
    for (v = -7; v <= 7; v++) { pa.push(X(v).toFixed(0) + "," + Y(ha[v]).toFixed(0)); pb.push(X(v).toFixed(0) + "," + Y(hb[v]).toFixed(0)); }
    var ticks = "";
    [-6, -4, -2, 0, 2, 4, 6].forEach(function (t) {
      ticks += '<line x1="' + X(t) + '" y1="' + B + '" x2="' + X(t) + '" y2="' + (B + 4) + '" stroke="#C5CDD6"></line>' +
        '<text x="' + X(t) + '" y="' + (B + 18) + '" font-size="11" text-anchor="middle" fill="#586577">' + (t > 0 ? "+" + t * binW : String(t * binW).replace("-", "\u2212")) + '%</text>';
    });
    return '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="How often each move came up in 10,000 replays, your what if next to ordinary stretches of the same length">' +
      '<line x1="' + X(0) + '" y1="' + (T - 6) + '" x2="' + X(0) + '" y2="' + B + '" stroke="#0E1A2B" stroke-dasharray="2 3"></line>' +
      '<polygon points="' + X(-7) + "," + B + " " + pa.join(" ") + " " + X(7) + "," + B + '" fill="#1D4ED8" fill-opacity=".10"></polygon>' +
      '<polyline points="' + pb.join(" ") + '" fill="none" stroke="#8A96A6" stroke-width="2" stroke-dasharray="5 4"></polyline>' +
      '<polyline points="' + pa.join(" ") + '" fill="none" stroke="#1D4ED8" stroke-width="2.5"></polyline>' +
      '<line x1="' + L + '" y1="' + B + '" x2="' + R + '" y2="' + B + '" stroke="#C5CDD6"></line>' + ticks +
      '<text x="' + ((L + R) / 2) + '" y="' + (H - 2) + '" font-size="11" fill="#586577" text-anchor="middle">Move over the ' + daysWord(LAST.days) + (LAST.win && LAST.win !== "day" ? " after the news" : "") + "</text></svg>";
  }

  var LAST = {};
  function daysWord(n) { return n === 1 ? "1 trading day" : n + " trading days"; }
  function niceDate(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ""); if (!m) return iso || "";
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][+m[2] - 1] + " " + (+m[3]) + ", " + m[1];
  }
  function changeName(c) { var d = DIR_WORD[c.dir]; return NAMES[c.key] + (d && c.key !== "tariffs" ? " " + d : c.key === "tariffs" ? ", " + d : ""); }

  function render(p) {
    var show = function (sel, on) { var el = root.querySelector(sel); if (el) el.hidden = !on; return el; };
    show("[data-empty]", false);
    show("[data-actions]", true);
    LAST = { picks: p };
    // Past days like this
    var past = root.querySelector('[data-res="past"]');
    LAST.win = p.win;
    var Wn = WINS[p.win], isLong = p.win !== "day";
    var winSwitch = '<div class="wwin"><span class="ctl-l" id="win-l">How long after the news</span><div class="wseg c3" role="group" aria-labelledby="win-l" data-win>' +
      ["day", "1m", "3m"].map(function (w) { return '<button type="button" data-w="' + w + '" aria-pressed="' + (w === p.win ? "true" : "false") + '">' + WINS[w].tab + "</button>"; }).join("") + "</div></div>";
    if (p.market.length) {
      var res = run(p); LAST.days = res.days; LAST.past = { mid: res.you.mid, lo: res.you.lo, hi: res.you.hi, bad: res.you.bad, fell: res.you.fell,
        omid: res.ord.mid, olo: res.ord.lo, ohi: res.ord.hi, obad: res.ord.bad, ofell: res.ord.fell };
      var ratio = (res.you.hi - res.you.lo) / Math.max(1e-9, res.ord.hi - res.ord.lo);
      var swings = ratio > 1.15 ? "Wider swings than " + Wn.vs : ratio < 0.87 ? "Calmer than " + Wn.vs : "Swings about like " + Wn.vs;
      var leanOk = p.win !== "3m" && p.market.every(function (c) { return c.check.lean; });
      var gap = res.you.mid - res.ord.mid;
      var lean = leanOk && Math.abs(gap) > 0.002 ? (gap < 0 ? ", leaning down" : ", leaning up") : ", with no clear direction";
      var who = D.own && p.market.every(function (c) { return c.info.src === "own"; }) ? D.name : null;
      var counts = p.market.map(function (c) { return c.info.n + " " + KIND[c.key]; });
      var mixed = p.market.some(function (c) { return c.info.src === "own"; }) && !who;
      var big = { similar: "Moves of every large US stock (worth $1 billion or more at the time) on ", model: "A model trained on large US stocks' moves on " }[p.method];
      var src = big ? big + counts.join(", ") + (p.method === "similar" ? " since " + (D.models_since || 1998) + ", each in its own usual swing, scaled to how much " + D.name + " swings going into today." : " since " + (D.models_since || 1998) + ", applied to " + D.name + "'s traits today.") :
        ((who ? D.name + "'s own moves" : mixed ? "Moves of " + D.name + " where it has enough days, else of " + D.group_name : "Moves of " + D.group_name + " (Kenneth French's industry groups)") +
        (isLong ? " over the " + Wn.span + " after each of " : " on ") + counts.join(", ") + " since 1994." +
        (isLong ? " Other news in that time is in these moves too." + (p.market.length > 1 ? " With more than one change on, each run starts on a past day of one of them." : "") : "")) +
        (isLong && p.methodAsked !== "own" ? " " + METHODS[p.methodAsked] + " is tested for the day of the news only, so this window uses " + D.name + "'s past days." : "");
      var allRange = p.market.every(function (c) { return c.check.range; });
      var notChecked = p.market.filter(function (c) { return !c.check.range; }).map(function (c) { return NAMES[c.key].toLowerCase(); });
      var insides = p.market.map(function (c) { return c.check.inside; }).filter(function (x) { return x != null; });
      var later = p.win === "1m" ? "later months" : "later days";
      var built = p.win === "1m" ? "Built from the months after news before " : "Built from days before ";
      var sure = p.win === "3m"
        ? '<p><span class="tag2 no">Not checked</span>The ranges. In our test, 3-month ranges held up for few changes (11 of 28), so we don\'t check them. Read them loosely.</p>'
        : allRange
        ? '<p><span class="tag2 ok">Checked</span>The ranges. ' + built + D.split + ", they held " + Math.round(Math.min.apply(null, insides) * 100) + "% or more of " + later + " for each change (we aim for 75 to 90%).</p>"
        : '<p><span class="tag2 no">Not checked</span>The ranges for ' + esc(notChecked.join(", ")) + ": " + built.charAt(0).toLowerCase() + built.slice(1) + D.split + ", they didn't hold 75 to 90% of " + later + ", or there are too few " + later + ". Read them loosely.</p>";
      sure += leanOk ? '<p><span class="tag2 ok">Checked</span>The lean. Each change\'s middle result kept its sign on ' + later + ".</p>"
        : p.win === "3m" ? '<p><span class="tag2 no">Not proven</span>The lean. By 3 months other news drives most of the move, so read ' + pct(res.you.mid) + " as no clear direction.</p>"
        : '<p><span class="tag2 no">Not proven</span>The lean. Middle results haven\'t held up on ' + later + ", so read " + pct(res.you.mid) + " as no clear direction.</p>";
      if (p.missing.length) sure += '<p class="tiny">Not enough past days for ' + esc(p.missing.map(function (k) { return NAMES[k].toLowerCase(); }).join(", ")) + " over this window, so it's left out of this run.</p>";
      var pooled = p.market.filter(function (c) { return c.info.pooled; }).map(function (c) { return NAMES[c.key].toLowerCase(); });
      if (pooled.length) sure += '<p class="tiny">Too few past days at that size for ' + esc(pooled.join(", ")) + ", so the run also uses the next size down.</p>";
      var desc = p.market.map(function (c) { return changeName(c).toLowerCase() + ", " + STEP_WORD[c.step].toLowerCase(); }).join("; ");
      var youH = isLong ? Wn.you : res.days === 1 ? "The day of the news" : "Days of the news";
      var ordLine = isLong ? Wn.ord + ": any " + daysWord(res.days) + " in a row since 1994." : res.days === 1 ? "Ordinary days: any single trading day since 1994." : "Ordinary days: " + res.days + " trading days picked at random since 1994.";
      var usedLine = '<p class="mused">Worked out with: <b>' + esc(METHODS[p.method]) + '</b> <a href="#wi-mp-h" data-method-link>Change</a></p>';
      past.innerHTML = '<p class="res-k">Past days like this</p>' + usedLine + winSwitch + '<p class="res-h mt12">' + swings + lean + "</p>" +
        '<p class="res-p">' + esc(desc.charAt(0).toUpperCase() + desc.slice(1)) + ". Replayed 10,000 times over <b>" + daysWord(res.days) + "</b>" + (isLong ? " after the news" : "") + ".</p>" +
        '<div class="pair" role="table" aria-label="' + youH + ' next to ' + Wn.ord.toLowerCase() + '">' +
        '<div class="ph2 rl" role="columnheader"></div><div class="ph2" role="columnheader">' + youH + '</div><div class="ph2" role="columnheader">' + Wn.ord + "</div>" +
        '<div class="rl" role="rowheader">Middle run</div><div class="you" role="cell">' + pct(res.you.mid) + '</div><div class="ord" role="cell">' + pct(res.ord.mid) + "</div>" +
        '<div class="rl" role="rowheader">8 in 10 runs</div><div class="you" role="cell">' + pct(res.you.lo) + " to " + pct(res.you.hi) + '</div><div class="ord" role="cell">' + pct(res.ord.lo) + " to " + pct(res.ord.hi) + "</div>" +
        '<div class="rl" role="rowheader">Bad case, 1 in 20</div><div class="you" role="cell">' + pct(res.you.bad) + ' or worse</div><div class="ord" role="cell">' + pct(res.ord.bad) + " or worse</div>" +
        '<div class="rl" role="rowheader">Runs that fell</div><div class="you" role="cell">' + Math.round(res.you.fell * 100) + '%</div><div class="ord" role="cell">' + Math.round(res.ord.fell * 100) + "%</div></div>" +
        '<p class="tiny mt6">' + ordLine + "</p>" +
        '<div class="curve">' + curve(res.you, res.ord, Wn.bin) + '<div class="leg"><span><i aria-hidden="true"></i>Your what if</span><span><i class="o" aria-hidden="true"></i>' + Wn.ord + "</span></div></div>" +
        '<div class="sure">' + sure + '<p class="tiny">' + esc(src) + "</p></div>";
      past.hidden = false;
    } else if (p.missing.length) {
      var usedLine = '<p class="mused">Worked out with: <b>' + esc(METHODS[p.method]) + '</b> <a href="#wi-mp-h" data-method-link>Change</a></p>';
      past.innerHTML = '<p class="res-k">Past days like this</p>' + usedLine + winSwitch + '<p class="res-h mt12">Not enough past days</p><p class="res-p">There aren\'t enough past days for ' +
        esc(p.missing.map(function (k) { return NAMES[k].toLowerCase(); }).join(", ")) + " to follow them for " + Wn.tab.toLowerCase() + ". Pick another window.</p>";
      past.hidden = false; LAST.past = null;
    } else { past.hidden = true; LAST.past = null; }
    // Your math
    var mathBox = root.querySelector('[data-res="math"]');
    if (p.growth || p.pe) {
      var gNow = D.growth ? D.growth.now : null;
      var m = yourMath(D.val, gNow, p.growth ? p.growth.v : null, p.pe ? p.pe.v : null);
      LAST.math = m;
      var head = p.growth && p.pe ? "Slower sales growth and a cheaper stock come to" : p.growth ? "Slower sales growth comes to" : "A cheaper stock comes to";
      mathBox.innerHTML = m
        ? '<p class="res-k">Your math \u00b7 next year</p><p class="res-h">' + head + '</p><p class="big2">' + pct(m.pct, 0) + ' <span class="small w500">from today\'s price</span></p>' +
          '<div class="math"><span>Earnings next year</span><b>' + money(m.earnings) + "</b><span>(revenue " + money(m.revenue) + " \u00d7 net margin " + (D.val.net_margin * 100).toFixed(0) + "%)</span><span>\u00d7 price to earnings</span><b>" + m.pe.toFixed(0) + "</b><span>=</span><b>" + money(m.value) + "</b><span>vs " + money(D.val.market_value) + " market value today</span></div>" +
          '<p class="res-p mt10">Math on the numbers you picked. Not a forecast, a price target or our view. Prices as of ' + esc(niceDate(D.val.price_date)) + ".</p>"
        : '<p class="res-k">Your math</p><p class="res-h">Not available this week</p><p class="res-p">It needs ' + esc(D.name) + "'s price and profit, which we couldn't get this week" + (D.val && !D.val.pe_now ? " (it has no profit to price)" : "") + ".</p>";
      mathBox.hidden = false;
    } else { mathBox.hidden = true; LAST.math = null; }
    // Against peers
    var peersBox = root.querySelector('[data-res="peers"]');
    var today = rerank(D.peers, null), now = p.growth ? rerank(D.peers, p.growth.v) : null;
    LAST.peers = now; LAST.peersToday = today;
    if (p.growth && today && now) {
      var fw = function (f) { var r = D.peers.factors[f]; return r == null ? "Not scored" : FACTOR_WORDS[String(r)]; };
      var hd = now.growth === today.growth ? "Growth would still read " + today.growth.toLowerCase() : "Growth would move from " + today.growth.toLowerCase() + " to " + now.growth.toLowerCase();
      peersBox.innerHTML = '<p class="res-k">Against peers</p><p class="res-h">' + esc(hd) + "</p>" +
        '<table class="peer"><thead><tr><th scope="col">Measure</th><th scope="col">Today</th><th scope="col">In your what if</th></tr></thead><tbody>' +
        '<tr><th scope="row">Growth</th><td class="n">' + today.growth + '</td><td class="n">' + now.growth + "</td></tr>" +
        '<tr><th scope="row">Profitability</th><td class="n">' + fw("profitability") + '</td><td class="n">Same</td></tr>' +
        '<tr><th scope="row">Use of cash</th><td class="n">' + fw("capital") + '</td><td class="n">Same</td></tr>' +
        '<tr><th scope="row">Our read of the business</th><td class="n">' + today.label + '</td><td class="n">' + now.label + "</td></tr></tbody></table>" +
        '<p class="tiny mt8">Ranked against ' + D.peers.rev_growth_peers.length + " similar companies, the same way as Our read. Price to earnings isn't part of Our read, so it doesn't move it.</p>";
      peersBox.hidden = false;
    } else if (p.growth) {
      peersBox.innerHTML = '<p class="res-k">Against peers</p><p class="res-h">Not compared</p><p class="res-p">' + esc(D.name) + " isn't compared with peers on growth yet, so there's nothing to move.</p>";
      peersBox.hidden = false;
    } else peersBox.hidden = true;
    // Each change on its own (Advanced)
    var each = root.querySelector('[data-res="each"]');
    var rows = p.market.map(function (c) {
      return '<tr><th scope="row">' + esc(changeName(c)) + ", " + STEP_WORD[c.step].toLowerCase() + '</th><td class="n">' + pct(c.info.mid) + '</td><td class="n">' + pct(c.info.lo) + " to " + pct(c.info.hi) + "</td><td>" + c.info.n + "</td></tr>";
    });
    if (LAST.math) rows.push('<tr><th scope="row">Growth and price to earnings</th><td class="n" colspan="3">In Your math above: ' + pct(LAST.math.pct, 0) + "</td></tr>");
    var eachK = isLong ? "Each change on its own \u00b7 " + Wn.you.toLowerCase() : "Each change on its own \u00b7 " + (p.market.some(function (c) { return DAYS[c.key] > 1; }) ? "days of the news" : "the day of the news");
    each.innerHTML = '<p class="res-k">' + eachK + '</p><table class="peer"><thead><tr><th scope="col">Change</th><th scope="col">Middle</th><th scope="col">8 in 10</th><th scope="col">Days</th></tr></thead><tbody>' + rows.join("") + "</tbody></table>" +
      '<p class="tiny mt8">' + (isLong ? "Each change over the " + daysWord(Wn.days) + " after the news." : "Rates and inflation are the day of the news; tariffs, oil and war the day and the next.") + "</p>";
    each.hidden = view() !== "adv" || !rows.length;
    window.__whatIf = LAST;
  }

  // ---- state in the link and on this device ----
  function stateOf() {
    var b = box(), parts = ["v=" + view()];
    if (WIN !== "day") parts.push("w=" + WIN);
    if (METHOD !== "own") parts.push("m=" + METHOD);
    b.querySelectorAll("[data-lever]").forEach(function (lv) {
      var key = lv.getAttribute("data-lever"), sw = lv.querySelector("[data-sw]");
      if (!sw || sw.getAttribute("aria-pressed") !== "true") return;
      var s = segVal(lv, key + "-step"), d = segVal(lv, key + "-dir"), inp = lv.querySelector("input");
      parts.push(key + "=" + (d ? d + "." : "") + s + (s === "custom" && inp ? ":" + inp.value : ""));
    });
    return parts.join("&");
  }
  function setSeg(scope, name, v) {
    var g = scope.querySelector('[data-seg="' + name + '"]'); if (!g) return;
    var btn = g.querySelector('[data-v="' + v + '"]'); if (!btn) return;
    g.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x === btn ? "true" : "false"); });
  }
  function setOn(lv, on) {
    var sw = lv.querySelector("[data-sw]"); if (!sw) return;
    sw.setAttribute("aria-pressed", on ? "true" : "false");
    sw.querySelector("span").textContent = on ? "On" : "Off";
    lv.classList.toggle("off", !on);
    var body = lv.querySelector(".lv-body"); if (body) body.hidden = !on;
  }
  function syncLines(lv) {
    var key = lv.getAttribute("data-lever"), s = segVal(lv, key + "-step"), d = segVal(lv, key + "-dir") || BASE_DIR[key];
    lv.querySelectorAll("[data-line]").forEach(function (p) {
      var id = p.getAttribute("data-line");
      p.hidden = !(id === key + "." + s || id === key + "." + d + "." + s);
    });
    var c = lv.querySelector("[data-custom]"); if (c) c.hidden = s !== "custom";
    // A direction with fewer steps (a trade deal has one): keep a step it has.
    if (D.changes[key] && d && D.changes[key][d]) {
      var have = D.changes[key][d].steps;
      lv.querySelectorAll('[data-seg="' + key + '-step"] button').forEach(function (b) { b.disabled = !have[b.getAttribute("data-v")]; });
      if (!have[s]) { var first = Object.keys(have)[0]; if (first) { setSeg(lv, key + "-step", first); syncLines(lv); } }
    }
  }
  function setMethod(m) {
    METHOD = m;
    root.querySelectorAll("[data-method]").forEach(function (x) { x.checked = x.getAttribute("data-method") === m; });
  }
  function setMode(v) {
    root.querySelectorAll("[data-mode] button").forEach(function (x) { x.setAttribute("aria-pressed", x.getAttribute("data-v") === v ? "true" : "false"); });
    root.querySelectorAll(".basic-only").forEach(function (el) { el.hidden = v !== "basic"; });
    root.querySelectorAll(".adv-only").forEach(function (el) { el.hidden = v !== "adv"; });
    var each = root.querySelector('[data-res="each"]'); if (each && !LAST.picks) each.hidden = true;
    note();
  }
  function applyState(str) {
    var kv = {}; str.split("&").forEach(function (x) { var i = x.indexOf("="); if (i > 0) kv[x.slice(0, i)] = decodeURIComponent(x.slice(i + 1)); });
    if (kv.v !== "basic" && kv.v !== "adv") return false;
    WIN = WINS[kv.w] ? kv.w : "day";
    setMethod(METHODS[kv.m] && (kv.m === "own" || (D.models && D.models[kv.m])) ? kv.m : "own");
    setMode(kv.v);
    box().querySelectorAll("[data-lever]").forEach(function (lv) {
      var key = lv.getAttribute("data-lever"), val = kv[key];
      setOn(lv, !!val);
      if (!val) return;
      var custom = null, i = val.indexOf(":"); if (i > 0) { custom = val.slice(i + 1); val = val.slice(0, i); }
      var bits = val.split("."); var s = bits.pop(); if (bits.length) setSeg(lv, key + "-dir", bits[0]);
      setSeg(lv, key + "-step", s);
      if (custom != null) { var inp = lv.querySelector("input"); if (inp) inp.value = custom; }
      syncLines(lv);
    });
    return true;
  }
  function note() {
    var n = picks(), k = n.market.length + (n.growth ? 1 : 0) + (n.pe ? 1 : 0);
    var kw = k === 1 ? "1 change" : k + " changes";
    var t = k ? (view() === "adv" ? kw + " on. Each run replays one past day for every change and adds them up."
                                  : kw + " on. Need exact sizes, which way, or more measures? Switch to Advanced.") : "Turn on at least one change to run.";
    root.querySelectorAll("[data-runnote]").forEach(function (el) { el.textContent = t; });
    root.querySelectorAll("[data-runnote-short]").forEach(function (el) { el.textContent = k ? (k === 1 ? "1 change on" : k + " changes on") : "Nothing on yet"; });
    root.querySelectorAll("[data-run]").forEach(function (b) { b.disabled = !k; b.textContent = LAST.picks ? "Run again" : "Run 10,000 replays"; });
  }

  // ---- events ----
  root.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b || !root.contains(b)) return;
    var g = b.closest("[data-seg]"), lv = b.closest("[data-lever]");
    if (b.closest("[data-mode]")) { setMode(b.getAttribute("data-v")); return; }
    if (b.closest("[data-win]")) { WIN = b.getAttribute("data-w"); var pw = picks(); if (pw.market.length || pw.growth || pw.pe) render(pw); note(); var nb = root.querySelector('[data-win] [data-w="' + WIN + '"]'); if (nb) nb.focus(); return; }
    if (g) { setSeg(g.parentNode, g.getAttribute("data-seg"), b.getAttribute("data-v")); if (lv) syncLines(lv); note(); return; }
    if (b.hasAttribute("data-sw")) { setOn(lv, b.getAttribute("aria-pressed") !== "true"); if (lv) syncLines(lv); note(); return; }
    if (b.hasAttribute("data-run")) { var p = picks(); if (p.market.length || p.growth || p.pe) { render(p); note(); if (root.clientWidth < 700) root.querySelector(".wi-right").scrollIntoView({ block: "start" }); } return; }
    if (b.hasAttribute("data-reset")) { WIN = "day"; location.hash = ""; try { localStorage.removeItem("whatif:" + D.t); } catch (x) { /* private mode */ } location.reload(); return; }
    if (b.hasAttribute("data-copy")) {
      var url = location.href.split("#")[0] + "#" + stateOf();
      history.replaceState(null, "", url);
      var done = function () { var c = root.querySelector("[data-copied]"); c.textContent = "Link copied"; c.hidden = false; };
      if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, done); else done();
      return;
    }
    if (b.hasAttribute("data-save")) {
      try { localStorage.setItem("whatif:" + D.t, stateOf()); } catch (x) { /* private mode */ }
      var c2 = root.querySelector("[data-copied]"); c2.textContent = "Saved on this device"; c2.hidden = false;
    }
  });
  root.addEventListener("input", function () { note(); });
  root.addEventListener("change", function (e) {
    var r = e.target.closest && e.target.closest("[data-method]");
    if (!r || !r.checked) return;
    setMethod(r.getAttribute("data-method"));
    if (LAST.picks) { var pm = picks(); if (pm.market.length || pm.growth || pm.pe) render(pm); }
    note();
  });

  // Start: the link's what if, else this device's, else a quick start, else rates and growth.
  var start = location.hash.slice(1), saved = null;
  try { saved = localStorage.getItem("whatif:" + D.t); } catch (x) { saved = null; }
  var tryIt = (location.search.match(/[?&]try=(\w+)/) || [])[1];
  if (!(start && applyState(start)) && !(saved && applyState(saved))) {
    if (tryIt === "rates") applyState("v=basic&rates=lot");
    else if (tryIt === "inflation") applyState("v=basic&inflation=lot");
    else if (tryIt === "growth") applyState("v=basic&growth=lot");
  }
  root.querySelectorAll("[data-lever]").forEach(syncLines);
  note();
})();
