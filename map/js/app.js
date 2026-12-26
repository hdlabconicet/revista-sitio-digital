(function () {
  "use strict";

  // En pantallas angostas, la barra se desliza hasta la sección actual.
  var nav = document.getElementById("sitio-nav");
  var current = nav.querySelector(".active");
  nav.scrollLeft = current.offsetLeft - (nav.clientWidth - current.offsetWidth) / 2;

  var REGION_COLORS = {
    "Western Europe": "#a9d3b0", "Latin America": "#9fcfd6",
    "North America": "#edb4c6", "Eastern Europe": "#f2d98f",
    "Southern Europe / Classical": "#e9a79c", "Other/Unknown": "#c9c5bf",
    "Scandinavia": "#a9bfe6", "Asia": "#f3bf93", "Middle East": "#d8c3a0",
  };

  function esc(str) {
    if (!str) return "";
    return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  fetch("data/communities_data.json")
    .then(function (r) { return r.json(); })
    .then(function (data) { renderCards(data.communities); })
    .catch(function (err) { console.error("Error al cargar las comunidades:", err); });

  function renderCards(communities) {
    var container = document.getElementById("cards-container");

    communities.forEach(function (comm) {
      var card = document.createElement("div");
      card.className = "comm-card";
      card.addEventListener("click", function () { card.classList.toggle("expanded"); });

      // Subtitle: top 3-4 recognizable names (sorted by name length desc as proxy for notability)
      var topNames = comm.members.slice(0, 4).map(function (m) { return esc(m.name); }).join(", ");

      // Period + median as secondary info
      var periodInfo = ETIQUETAS.PERIODS[comm.top_period] || comm.top_period;
      if (comm.median_birth_year) periodInfo += ' · mediana de nacimiento: ' + comm.median_birth_year;

      card.innerHTML =
        '<div class="comm-header">' +
          '<div class="comm-color" style="background:' + comm.color + '"></div>' +
          '<div class="comm-title">' +
            '<h3>Comunidad ' + comm.id + '</h3>' +
            '<div class="comm-subtitle">' + topNames + (comm.size > 4 ? '...' : '') + '</div>' +
          '</div>' +
          '<div class="comm-size">' + comm.size + ' <span>miembros</span></div>' +
        '</div>' +
        '<div class="comm-bars">' +
          buildRegionBar(comm.regions) +
          '<div class="comm-period-label">' + esc(periodInfo) + '</div>' +
        '</div>' +
        '<div class="comm-details">' +
          '<h4>Quiénes citan esta comunidad en SITIO</h4>' +
          buildContributors(comm.top_contributors) +
          '<h4>Todos los miembros (' + comm.size + ')</h4>' +
          buildMemberList(comm.members) +
        '</div>';

      container.appendChild(card);
    });
  }

  function buildRegionBar(regions) {
    var total = 0;
    Object.keys(regions).forEach(function (k) { total += regions[k]; });
    if (!total) return "";

    var html = '<div class="region-bar">';
    Object.keys(regions).forEach(function (r) {
      var pct = regions[r] / total * 100;
      if (pct < 2) return;
      var color = REGION_COLORS[r] || "#c9c5bf";
      html += '<div class="region-segment" style="width:' + pct +
        '%;background:' + color + '" data-label="' + (ETIQUETAS.REGIONS[r] || r) + ': ' + Math.round(pct) + '%"></div>';
    });
    html += '</div>';
    return html;
  }

  function buildContributors(contributors) {
    if (!contributors.length) return '<div style="color:#6b655f;font-size:12px">Ninguno</div>';
    var html = '';
    contributors.forEach(function (c) {
      html += '<div class="contributor-row"><span>' + esc(c.name) + '</span><span class="count">' + c.count + ' citas</span></div>';
    });
    return html;
  }

  function buildMemberList(members) {
    var html = '<div class="member-list">';
    members.forEach(function (m) {
      html += '<span class="member-chip">' + esc(m.name) + '</span>';
    });
    html += '</div>';
    return html;
  }
})();
