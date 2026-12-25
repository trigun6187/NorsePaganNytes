(function () {
  var input = document.getElementById("search");
  var box = document.getElementById("results");
  if (!input || !box) return;
  var data = window.WIKI_SEARCH || [];

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
    });
  }

  function snippet(text, query) {
    var lower = text.toLowerCase();
    var q = query.toLowerCase();
    var index = lower.indexOf(q);
    if (index < 0) return text.slice(0, 140) + "…";
    var start = Math.max(0, index - 55);
    var end = Math.min(text.length, index + q.length + 110);
    return (start > 0 ? "…" : "") + text.slice(start, end) + (end < text.length ? "…" : "");
  }

  function clear() {
    box.hidden = true;
    box.innerHTML = "";
  }

  function search() {
    var query = input.value.trim();
    if (query.length < 2) {
      clear();
      return;
    }
    var q = query.toLowerCase();
    var matches = data.map(function (item) {
      var title = (item.title || "").toLowerCase();
      var text = (item.text || "").toLowerCase();
      var score = 0;
      if (title === q) score += 100;
      if (title.indexOf(q) >= 0) score += 30;
      var count = text.split(q).length - 1;
      score += Math.min(count, 8);
      return {item: item, score: score, count: count};
    }).filter(function (m) { return m.score > 0; })
      .sort(function (a, b) { return b.score - a.score; })
      .slice(0, 8);

    box.innerHTML = "";
    if (!matches.length) {
      box.innerHTML = '<div class="empty">No results.</div>';
      box.hidden = false;
      return;
    }
    matches.forEach(function (m) {
      var a = document.createElement("a");
      a.href = m.item.slug + ".html";
      a.innerHTML = "<strong>" + escapeHtml(m.item.title) + "</strong><span>" +
        escapeHtml(snippet(m.item.text || "", query)) + "</span>";
      box.appendChild(a);
    });
    box.hidden = false;
  }

  input.addEventListener("input", search);
  input.addEventListener("focus", function () { if (input.value.trim().length >= 2) search(); });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") clear();
    if (event.key === "/" && document.activeElement !== input) {
      event.preventDefault();
      input.focus();
      input.select();
    }
  });
  document.addEventListener("click", function (event) {
    if (!event.target.closest(".search-wrap")) clear();
  });
})();
