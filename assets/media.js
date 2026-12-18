// The QSource Media Library (/media/), built by scripts/build_media.py.
// The page works without this: every recording is listed and its play button
// opens it on SoundCloud/YouTube/Vimeo. This adds:
//   - players in the page (loaded only when Play is pressed),
//   - this week's QPoint for the reader's own date,
//   - the catalog filters, kept in the address so a filtered view can be shared.
(function () {
  "use strict";

  // ---------------------------------------------------------- players
  // Only one recording plays at a time: starting one closes the others.
  function stopAll(except) {
    document.querySelectorAll(".m-card.is-playing").forEach(function (c) {
      if (c === except) return;
      var box = c.querySelector(".m-player");
      box.innerHTML = "";
      box.hidden = true;
      c.classList.remove("is-playing");
    });
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest(".m-card .m-art");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button > 0) return;
    var card = a.closest(".m-card");
    if (!card.dataset.src) return;  // no in-page player: open the recording's own page
    e.preventDefault();
    var box = card.querySelector(".m-player");
    stopAll(card);
    if (card.classList.contains("is-playing")) return;
    var title = card.querySelector("h3").textContent;
    var f = document.createElement("iframe");
    f.src = card.dataset.src;
    f.title = "Player: " + title;
    f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    f.setAttribute("allowfullscreen", "");
    f.loading = "lazy";
    box.appendChild(f);
    box.hidden = false;
    card.classList.add("is-playing");
    f.focus();
  });

  // ---------------------------------------------------------- this week
  var week = document.getElementById("this-week");
  if (week) {
    var start = Date.UTC.apply(null, week.dataset.start.split("-").map(function (n, i) { return i === 1 ? n - 1 : +n; }));
    var d = new Date();
    var today = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
    var n = +week.dataset.weeks;
    var i = ((Math.floor((today - start) / 864e5 / 7) % n) + n) % n;
    if (String(i) !== week.dataset.now) {
      var t = week.querySelector('template[data-week="' + i + '"]');
      if (t) {
        var box = document.getElementById("m-week");
        box.innerHTML = "";
        box.appendChild(t.content.cloneNode(true));
      }
    }
  }

  // ---------------------------------------------------------- catalog filters
  var form = document.getElementById("m-filters");
  var list = document.getElementById("m-all");
  if (!form || !list) return;
  var cards = Array.prototype.slice.call(list.children);
  var count = document.getElementById("m-count");
  var empty = document.getElementById("m-empty");
  var KEYS = ["section", "qpoint", "series", "region", "format", "year"];
  form.querySelector(".m-apply").hidden = true;  // filters apply as you choose

  function values() {
    var v = { q: form.elements.q.value.trim().toLowerCase() };
    KEYS.forEach(function (k) { v[k] = form.elements[k].value; });
    return v;
  }
  function has(card, key, want) {
    return !want || (" " + card.dataset[key] + " ").indexOf(" " + want + " ") >= 0;
  }
  function apply(push) {
    var v = values();
    var words = v.q ? v.q.split(/\s+/) : [];
    var shown = 0;
    cards.forEach(function (c) {
      var ok = KEYS.every(function (k) { return has(c, k, v[k]); }) &&
        words.every(function (w) { return c.dataset.text.indexOf(w) >= 0; });
      c.hidden = !ok;
      if (ok) shown++;
    });
    count.textContent = shown === cards.length ? cards.length + " recordings"
      : shown + " of " + cards.length + " recordings";
    empty.hidden = shown > 0;
    if (push) {
      var p = new URLSearchParams();
      if (v.q) p.set("q", form.elements.q.value.trim());
      KEYS.forEach(function (k) { if (v[k]) p.set(k, v[k]); });
      var qs = p.toString();
      history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + "#catalog");
    }
  }
  function load() {
    var p = new URLSearchParams(location.search);
    form.elements.q.value = p.get("q") || "";
    KEYS.forEach(function (k) {
      var el = form.elements[k], want = p.get(k) || "";
      el.value = Array.prototype.some.call(el.options, function (o) { return o.value === want; }) ? want : "";
    });
    apply(false);
  }
  var timer;
  form.addEventListener("input", function (e) {
    clearTimeout(timer);
    timer = setTimeout(function () { apply(true); }, e.target.type === "search" ? 150 : 0);
  });
  form.addEventListener("change", function () { apply(true); });
  form.addEventListener("submit", function (e) { e.preventDefault(); apply(true); });
  function reset() {
    form.reset();
    setTimeout(function () { apply(true); }, 0);
  }
  form.addEventListener("reset", function () { setTimeout(function () { apply(true); }, 0); });
  empty.querySelector(".m-reset-link").addEventListener("click", reset);
  // Links within the page (collections, creators, this week) filter in place.
  document.addEventListener("click", function (e) {
    var a = e.target.closest('a[href^="/media/?"]');
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    history.replaceState(null, "", a.getAttribute("href"));
    load();
    document.getElementById("catalog").scrollIntoView({ behavior: "smooth" });
  });
  load();
})();
