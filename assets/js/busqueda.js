/* Buscador de la edición. Los datos (assets/data/busqueda.json, generados por
   TEI/build_edition.py) se descargan recién cuando alguien va a buscar. */
(function () {
  "use strict";

  var input = document.getElementById("buscar");
  var results = document.getElementById("buscar-resultados");
  var status = document.getElementById("buscar-estado");
  var base = input.dataset.base;
  var hint = status.textContent;
  var kinds = { figura: "Figura", obra: "Obra", lugar: "Lugar" };
  var loading = null;
  var data = null;
  var timer;

  function plain(s) {
    return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }
  function esc(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function count(n, one, many) { return n + " " + (n === 1 ? one : many); }

  function load() {
    if (loading) return loading;
    status.textContent = "Cargando los textos…";
    loading = fetch(base + "/assets/data/busqueda.json")
      .then(function (res) {
        if (!res.ok) throw new Error(res.status);
        return res.json();
      })
      .then(function (json) {
        json.parrafos.forEach(function (p) {
          // El texto sin tildes tiene que medir lo mismo, para poder marcarlo.
          p[2] = p[2].normalize("NFC");
          p[3] = plain(p[2]);
          if (p[3].length !== p[2].length) p[3] = p[2].toLowerCase();
        });
        json.fichas.forEach(function (f) { f[3] = plain(f[1]); });
        data = json;
        status.textContent = hint;
      })
      .catch(function () {
        loading = null;
        status.textContent = "No se pudieron cargar los textos. Probá de nuevo en un momento.";
      });
    return loading;
  }

  function snippet(text, start, length) {
    var end = start + length;
    var from = start > 110 ? text.indexOf(" ", start - 110) + 1 : 0;
    var to = text.length > end + 130 ? text.lastIndexOf(" ", end + 130) : text.length;
    if (from > start) from = start;
    if (to < end) to = end;
    return (from ? "…" : "") + esc(text.slice(from, start)) +
      "<mark>" + esc(text.slice(start, end)) + "</mark>" +
      esc(text.slice(end, to)) + (to < text.length ? "…" : "");
  }

  function search() {
    var query = plain(input.value.trim().replace(/\s+/g, " "));
    history.replaceState(null, "", query ? "?q=" + encodeURIComponent(input.value.trim()) : location.pathname);
    if (query.length < 3) { results.innerHTML = ""; return; }
    if (!data) { load().then(function () { if (data) search(); }); return; }

    var html = "";
    var fichas = data.fichas.filter(function (f) { return f[3].indexOf(query) >= 0; });
    if (fichas.length) {
      html += "<h2>Fichas</h2><div class=\"ficha-chips\">" + fichas.slice(0, 16).map(function (f) {
        return '<a href="' + base + "/" + f[0] + '">' + esc(f[1]) + " <b>" + kinds[f[2]] + "</b></a>";
      }).join("") + "</div>";
    }

    var groups = {};
    var total = 0;
    data.parrafos.forEach(function (p) {
      var at = p[3].indexOf(query);
      if (at < 0) return;
      total++;
      (groups[p[0]] = groups[p[0]] || []).push([p, at]);
    });
    var keys = Object.keys(groups).sort(function (a, b) { return groups[b].length - groups[a].length || a - b; });
    html += "<h2>" + count(total, "párrafo", "párrafos") + " en " + count(keys.length, "texto", "textos") + "</h2>";
    keys.forEach(function (key) {
      var text = data.textos[key];
      var url = base + "/ed/" + text[0] + "/";
      var items = groups[key].map(function (hit) {
        return '<p><a href="' + url + (hit[0][1] ? "#" + hit[0][1] : "") + '">' +
          snippet(hit[0][2], hit[1], query.length) + "</a></p>";
      });
      html += '<section class="pasajes"><h3><a href="' + url + '">' + esc(text[1]) + "</a> <span>&middot; " +
        (text[2] ? esc(text[2]) + " &middot; " : "") + text[3] + " &middot; " + items.length + "</span></h3>" +
        items.slice(0, 3).join("") +
        (items.length > 3 ? "<details><summary>Ver " + (items.length - 3) + " más</summary>" +
          items.slice(3).join("") + "</details>" : "") + "</section>";
    });
    results.innerHTML = html;
  }

  input.addEventListener("focus", load);
  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(search, 180);
  });

  var initial = new URLSearchParams(location.search).get("q");
  if (initial) { input.value = initial; search(); }
})();
