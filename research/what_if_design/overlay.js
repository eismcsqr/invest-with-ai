// Design-only overlay (Dec 30 2026): draws the proposed model picker and the
// "Describe it" option onto the What if page as PR 58 builds it, so the
// review screenshots come from the real page in a real browser. Not site code.
window.dzApply = function (state, cfg) {
  var root = document.querySelector("[data-whatif]");
  var left = root.querySelector(".wi-left");
  var mode = left.querySelector(".mode");
  var esc = function (s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;"); };
  function picker() {
    var h = '<section class="dz-mp" aria-labelledby="dz-mp-h"><h2 id="dz-mp-h">How we work it out</h2><p class="src">Each way was tested on later days it never saw.</p>';
    cfg.methods.forEach(function (m) {
      h += '<label class="dz-opt"><input type="radio" name="dz-m" ' + (m.default ? "checked" : "") + '><span class="mn">' + esc(m.name) +
        (m.default ? ' <span class="dft">(standard)</span>' : "") + '</span><span class="md">' + esc(m.desc) + '</span><span class="mt"><span class="tag2 ' + m.tag + '">' + esc(m.tagtext) + "</span>" + esc(m.test) + "</span></label>";
    });
    var r = cfg.recent;
    h += '<label class="dz-rec"><input type="checkbox"><span class="mn">' + esc(r.name) + '</span><span class="md">' + esc(r.desc) + '</span><span class="mt"><span class="tag2 ' + r.tag + '">' + esc(r.tagtext) + "</span>" + esc(r.test) + "</span></label></section>";
    return h;
  }
  function used(name) {
    var past = root.querySelector('[data-res="past"]');
    if (!past || past.hidden || past.querySelector(".dz-used")) return;
    var k = past.querySelector(".res-k");
    var p = document.createElement("p");
    p.className = "dz-used";
    p.innerHTML = "Worked out with: <b>" + esc(name) + '</b><a href="#dz-mp-h">Change</a>';
    k.insertAdjacentElement("afterend", p);
  }
  if (state === "picker") {
    // after the changes, just above the run buttons: set up what changes first, then how
    var bar = left.querySelector(".runbar.desk") || left.querySelector(".runbar");
    var stick = left.querySelector(".stickrun");
    if (bar && bar.offsetParent !== null) bar.insertAdjacentHTML("beforebegin", picker());
    else if (stick) stick.insertAdjacentHTML("beforebegin", picker());
    else left.insertAdjacentHTML("beforeend", picker());
    used(cfg.methods[0].name);
  }
  if (state === "describe" || state === "describe-result") {
    var top = '<div class="dz-top"><span class="ctl-l" id="dz-how">Set it up</span><div class="wseg c2" role="group" aria-labelledby="dz-how"><button type="button" aria-pressed="false">Pick changes</button><button type="button" aria-pressed="true">Describe it</button></div></div>';
    left.insertAdjacentHTML("afterbegin", top);
    left.querySelectorAll('[data-view], .mode, .runbar').forEach(function (el) { el.classList.add("dz-hide"); });
    var d = cfg.describe;
    var h = '<div class="dz-desc"><div class="grp-h"><h2>Describe what happens</h2></div><label for="dz-t" class="vh">Describe what happens</label><textarea id="dz-t">' + esc(d.text) +
      '</textarea><div class="row"><button class="btn ghost" type="button">Read it</button><span class="tiny">An AI model turns your words into the changes we can replay.</span></div>' +
      '<div class="dz-map"><h3>We read this as</h3><p class="tiny">Check these before you run. Change a size or take one out.</p>';
    d.map.forEach(function (m, i) {
      h += '<div class="dz-mr"><span class="nm">' + esc(m.name) + '</span><span class="sz"><label class="vh" for="dz-s' + i + '">How hard</label><select id="dz-s' + i + '">' +
        m.sizes.map(function (s) { return "<option" + (s === m.size ? " selected" : "") + ">" + esc(s) + "</option>"; }).join("") +
        '</select><button class="rm" type="button" aria-label="Take out ' + esc(m.name) + '">Take out</button></span></div>';
    });
    h += '<div class="dz-nc"><b>Not covered</b>' + esc(d.nc) + "</div></div>" +
      '<div class="row dz-run" style="margin-top:14px"><button class="btn" type="button">Run 10,000 replays</button><span class="tiny">' + esc(d.runnote) + "</span></div></div>";
    var st2 = left.querySelector(".stickrun");
    if (st2 && st2.offsetParent !== null) { st2.insertAdjacentHTML("beforebegin", h); left.querySelector(".dz-run").classList.add("dz-hide"); }
    else left.insertAdjacentHTML("beforeend", h);
    if (state === "describe-result") {
      used(cfg.methods[0].name);
      var past = root.querySelector('[data-res="past"]');
      var cells = past.querySelectorAll(".pair .you, .pair .ord");
      var vals = Array.prototype.map.call(cells, function (c) { return c.textContent.trim(); });
      var txt = d.plain.replace("{mid}", vals[0]).replace("{range}", vals[2]).replace("{ord_range}", vals[3]).replace("{fell}", vals[6]);
      var box = '<div class="res dz-plain"><p class="res-k">In plain words</p><p class="res-p">' + esc(txt) +
        '</p><p class="by">Written by an AI model from the replay numbers below. It only gets those numbers and can\'t add its own. Not a forecast.</p></div>';
      past.insertAdjacentHTML("beforebegin", box);
    }
  }
};
