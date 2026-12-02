(function () {
  "use strict";
  var cache = {};
  function load(iso) {
    if (!cache[iso]) cache[iso] = fetch((window.PT_BASE || "") + "/data/" + iso + ".json").then(function (r) { return r.json(); });
    return cache[iso];
  }
  function money(c, v) {
    var d = Math.abs(v) >= 1000 || (Math.abs(v) >= 1 && v % 1 === 0) ? 0 : 2;
    if (Math.abs(v) > 0 && Math.abs(v) < 0.01) d = 6;
    var s = v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
    if (!c.sym) return s + " " + c.cur[1];
    return (c.sym.length <= 2 || c.sym === "C$" || c.sym === "A$" || c.sym === "R$") ? c.sym + s : c.sym + " " + s;
  }
  function fill(sel, years, val) {
    sel.innerHTML = years.map(function (y) {
      return "<option" + (String(y) === String(val) ? " selected" : "") + ">" + y + "</option>";
    }).join("");
  }
  function setup(form) {
    var q = new URLSearchParams(location.search);
    var f = form.elements, ans = form.querySelector(".answer"), sub = form.querySelector(".sub");
    var state = { iso: form.dataset.country, from: form.dataset.from, to: form.dataset.to };
    if (document.body.classList.contains("widget") && q.get("c")) {
      state.iso = q.get("c").toUpperCase(); state.from = ""; state.to = "";
      f.country.value = state.iso;
    }
    function run() {
      load(state.iso).then(function (c) {
        var years = Object.keys(c.cpi);
        var last = years[years.length - 1];
        if (!c.cpi[state.from]) state.from = c.cpi["1970"] ? "1970" : years[0];
        if (!c.cpi[state.to]) state.to = last;
        fill(f.from, years, state.from);
        fill(f.to, years, state.to);
        var amt = parseFloat(f.amount.value);
        if (!(amt >= 0)) { ans.textContent = "Enter an amount."; sub.textContent = ""; return; }
        var a = +state.from, b = +state.to, r = c.cpi[b] / c.cpi[a], L = c.legacy;
        function old(y) { return L && y < L.switch && y >= (L.since || 0); }
        function fmt(v, y) {
          if (!old(y)) return money(c, v);
          return v.toLocaleString("en-US", { maximumFractionDigits: v >= 100 ? 0 : 2 }) + " " + L.name;
        }
        var conv = (old(b) ? L.rate : 1) / (old(a) ? L.rate : 1);
        var verb = b >= a ? "is worth" : "was worth";
        ans.innerHTML = fmt(amt, a) + " in " + a + " " + verb + " <b>" + fmt(amt * r * conv, b) + "</b> in " + b + ".";
        var chg = (r - 1) * 100, yrs = Math.abs(b - a);
        var line = yrs ? "Prices " + (chg >= 0 ? "rose " : "fell ") + Math.abs(chg).toLocaleString("en-US", { maximumFractionDigits: 1 }) +
          "% over " + yrs + " years (" + ((Math.pow(r, 1 / (b - a)) - 1) * 100).toFixed(2) + "% a year)." : "";
        if (old(a) !== old(b)) {
          line += " Includes the currency change of " + L.switch + ": " + L.rate.toLocaleString("en-US") + " " + L.name + " = " + money(c, 1) + ".";
        }
        sub.textContent = line;
      }).catch(function () { ans.textContent = "Could not load data. Please reload."; });
    }
    f.country.addEventListener("change", function () { state.iso = f.country.value; run(); });
    f.from.addEventListener("change", function () { state.from = f.from.value; run(); });
    f.to.addEventListener("change", function () { state.to = f.to.value; run(); });
    f.amount.addEventListener("input", run);
    run();
  }
  document.querySelectorAll("form.calc").forEach(setup);

  document.querySelectorAll("table.sortable th").forEach(function (th, i) {
    th.addEventListener("click", function () {
      var tb = th.closest("table").tBodies[0], rows = Array.prototype.slice.call(tb.rows);
      var dir = th.dataset.dir === "asc" ? -1 : 1; th.dataset.dir = dir === 1 ? "asc" : "desc";
      function v(r) { var t = r.cells[i].textContent.replace(/[,%×]/g, ""); var n = parseFloat(t); return isNaN(n) ? t : n; }
      rows.sort(function (x, y) { var a = v(x), b = v(y); return (a > b ? 1 : a < b ? -1 : 0) * dir; });
      rows.forEach(function (r) { tb.appendChild(r); });
    });
  });
})();
