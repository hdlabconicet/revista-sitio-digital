/* Fichas e índices de la edición: filtro de pasajes por quien cita, y filtro
   y orden de los índices de figuras, obras y lugares. */
(function () {
  "use strict";

  function plain(s) {
    return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }
  function all(selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  }

  // --- Ficha: pasajes por quien cita (#de-<id> llega desde la red) ---
  var who = document.getElementById("ficha-quien");
  if (who) {
    var filterPassages = function () {
      all(".pasajes").forEach(function (section) {
        section.hidden = !!who.value && section.dataset.by.split(" ").indexOf(who.value) < 0;
      });
    };
    var fromHash = function () {
      var match = location.hash.match(/^#de-(.+)$/);
      if (!match) return;
      who.value = decodeURIComponent(match[1]);
      if (who.selectedIndex < 0) who.value = "";
      filterPassages();
      document.getElementById("pasajes").scrollIntoView();
    };
    who.addEventListener("change", filterPassages);
    window.addEventListener("hashchange", fromHash);
    filterPassages();
    fromHash();
  } else if (/^#de-/.test(location.hash) && document.getElementById("pasajes")) {
    document.getElementById("pasajes").scrollIntoView();
  }

  // --- Índices ---
  var list = document.getElementById("indice-lista");
  if (list) {
    var input = document.getElementById("indice-filtro");
    var order = document.getElementById("indice-orden");
    var original = Array.prototype.slice.call(list.children);
    var rows = all(".ficha-fila", list);
    var texts = rows.map(function (row) { return plain(row.textContent); });

    var filterRows = function () {
      var query = plain(input.value.trim());
      rows.forEach(function (row, i) { row.hidden = !!query && texts[i].indexOf(query) < 0; });
      all(".indice-letra", list).forEach(function (letter) {
        letter.hidden = !!query || order.checked;
      });
    };
    var sortRows = function () {
      var sorted = order.checked
        ? rows.slice().sort(function (a, b) { return b.dataset.n - a.dataset.n; })
        : original;
      sorted.forEach(function (el) { list.appendChild(el); });
      filterRows();
    };
    input.addEventListener("input", filterRows);
    order.addEventListener("change", sortRows);
    sortRows();
  }
})();
