/**
 * Revista SITIO — Sigma.js Citation Network Explorer
 *
 * Loads pre-built sigma_graph.json; red.js draws it on top of Sigma.js v2.
 * Features: color toggle, issue filter, search, detail panel, hover highlight.
 */

(function () {
  "use strict";

  function esc(str) {
    if (!str) return "";
    return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  var ISSUES = {
    "issue_1": "1 (1981)", "issue_2": "2 (1982)", "issue_3": "3 (1983)",
    "issue_4-5": "4-5 (1985)", "issue_6": "6 (1987)",
  };

  var ROLES = {
    contributor: "Colaborador/a de SITIO",
    reprinted: "Autor/a traducido/a o reproducido/a en SITIO",
    cited: "Figura citada",
  };

  var PERIODS = ETIQUETAS.PERIODS;
  var COUNTRIES = ETIQUETAS.COUNTRIES;

  var MODES = {
    community: { title: "Comunidades", name: function (c) { return communityNames[c] || "Comunidad " + c; } },
    region: { title: "Regiones", name: function (r) { return ETIQUETAS.REGIONS[r] || r; } },
    period: {
      title: "Períodos, según el nacimiento",
      name: function (p) { return PERIODS[p] || p; },
      order: Object.keys(PERIODS),
    },
  };

  // Celulares: el mismo corte está en css/style.css.
  var COMPACT = window.matchMedia("(max-width: 640px), (pointer: coarse) and (max-height: 440px)");
  var UPRIGHT = window.matchMedia("(orientation: portrait)");
  // Distancia, en píxeles, a la que un toque alcanza a la figura más cercana.
  var TOUCH_RADIUS = 22;

  var renderer = null;
  var graph = null;
  var graphData = null;
  var colorMode = "community";
  // Categoría destacada desde las referencias: la fijada con un clic o la señalada.
  var pinnedGroup = null;
  var hoveredGroup = null;
  var communityNames = {};
  var hoveredNode = null;
  var selectedNode = null;
  var focusNeighbors = new Set();
  var upright = false;
  var activeIssues = new Set();
  var minDegree = 1;
  var nodeLabels = [];
  // Pasajes de la edición: { fichas: {id: n}, pasajes: {citado: {quien cita: n}} }
  var passages = { fichas: {}, pasajes: {} };

  // Sin este archivo la red funciona igual, solo que sin enlaces a los textos.
  var passagesReady = fetch("data/pasajes.json")
    .then(function (res) { return res.json(); })
    .then(function (data) { passages = data; })
    .catch(function () {});

  // Cada comunidad se nombra por sus dos primeras figuras, como en «Comunidades».
  var namesReady = fetch("../map/data/communities_data.json")
    .then(function (res) { return res.json(); })
    .then(function (data) {
      data.communities.forEach(function (c) {
        communityNames[c.id] = c.id + " · " + c.members.slice(0, 2).map(function (m) { return m.name; }).join(", ");
      });
    })
    .catch(function () {});

  fetch("data/sigma_graph.json")
    .then(function (res) { return res.json(); })
    .then(function (data) { return namesReady.then(function () { return data; }); })
    .then(function (data) { return passagesReady.then(function () { return data; }); })
    .then(function (data) { return containerReady().then(function () { return data; }); })
    .then(function (data) {
      graphData = data;
      initGraph(data);
      initUI(data);
      renderLegend();
      updateStats();
      applyDeepLink();
    })
    .catch(function (err) {
      console.error("Failed to load graph data:", err);
      document.getElementById("sigma-container").textContent =
        "Error al cargar los datos del grafo. Asegurate de que sigma_graph.json existe en data/.";
    });

  /** Sigma falla si el iframe de la portada todavía no tiene tamaño. */
  function containerReady() {
    var container = document.getElementById("sigma-container");
    return new Promise(function (resolve) {
      (function check() {
        if (container.clientWidth && container.clientHeight) resolve();
        else setTimeout(check, 100);
      })();
    });
  }

  function initGraph(data) {
    graph = new graphology.Graph();

    data.nodes.forEach(function (n) {
      graph.addNode(n.key, Object.assign({}, n.attributes, {
        color: n.attributes["color_" + colorMode],
      }));
    });

    data.edges.forEach(function (e) {
      if (graph.hasNode(e.source) && graph.hasNode(e.target)) {
        if (!graph.hasEdge(e.source, e.target)) {
          graph.addEdge(e.source, e.target, e.attributes || {});
        }
      }
    });

    turnGraph();
    renderer = RedSitio.create(graph, {
      upright: function () { return upright; },
      container: document.getElementById("sigma-container"),
      nodeReducer: nodeReducer,
      edgeReducer: edgeReducer,
    });

    renderer.on("enterNode", function (e) {
      hoveredNode = e.node;
      updateFocus();
    });

    renderer.on("leaveNode", function () {
      hoveredNode = null;
      updateFocus();
    });

    [COMPACT, UPRIGHT].forEach(function (query) {
      query.addEventListener("change", function () {
        containerReady().then(function () {
          turnGraph();
          updateFocus();
        });
      });
    });

    renderer.on("clickNode", function (e) {
      if (COMPACT.matches) return selectSearchResult(e.node);
      selectedNode = e.node;
      showDetailPanel(e.node);
      history.replaceState(null, "", "?node=" + encodeURIComponent(e.node));
      renderer.refresh();
    });

    renderer.on("clickStage", function (e) {
      var near = COMPACT.matches && nearestNode(e.event.x, e.event.y);
      if (near) return selectSearchResult(near);
      closeDetail();
      history.replaceState(null, "", window.location.pathname);
    });

    nodeLabels = [];
    graph.forEachNode(function (key, attrs) {
      nodeLabels.push({ key: key, label: attrs.label || key });
    });
    nodeLabels.sort(function (a, b) { return a.label.localeCompare(b.label); });
  }

  /** En una pantalla vertical el grafo, que es apaisado, se gira un cuarto. */
  function turnGraph() {
    var turn = COMPACT.matches && UPRIGHT.matches;
    if (turn === upright) return;
    upright = turn;
    graph.forEachNode(function (key, a) {
      graph.mergeNodeAttributes(key, turn ? { x: a.y, y: -a.x } : { x: -a.y, y: a.x });
    });
  }

  /** Sin mouse no hay figura señalada: en celulares se destaca la elegida. */
  function focusNode() {
    return COMPACT.matches ? selectedNode : hoveredNode;
  }

  function updateFocus() {
    var node = focusNode();
    focusNeighbors = new Set(node ? graph.neighbors(node) : []);
    renderer.refresh();
  }

  function nearestNode(x, y) {
    var best = null, min = TOUCH_RADIUS;
    graph.forEachNode(function (key, a) {
      if (isNodeHidden(key)) return;
      var p = renderer.graphToViewport({ x: a.x, y: a.y });
      var d = Math.hypot(p.x - x, p.y - y);
      if (d < min) { min = d; best = key; }
    });
    return best;
  }

  function closeDetail() {
    // En celulares, al cerrar la ficha se vuelve a la vista completa.
    if (COMPACT.matches && selectedNode) {
      renderer.getCamera().animatedReset({ duration: 400 });
      document.getElementById("search-input").value = "";
    }
    selectedNode = null;
    hideDetailPanel();
    updateFocus();
  }

  function nodeReducer(node, data) {
    if (isNodeHidden(node)) return { hidden: true };
    var focus = focusNode();
    var dimmed = focus
      ? focus !== node && !focusNeighbors.has(node)
      : !inActiveGroup(node);
    return {
      color: dimmed ? "#ebe8e4" : data.color,
      dimmed: dimmed,
      highlighted: selectedNode === node,
    };
  }

  function edgeReducer(edge) {
    var source = graph.source(edge);
    var target = graph.target(edge);
    if (isNodeHidden(source) || isNodeHidden(target)) return { hidden: true };
    var focus = focusNode();
    if (!focus) return { hidden: !inActiveGroup(source) && !inActiveGroup(target) };
    var focused = source === focus || target === focus;
    return { hidden: !focused, focused: focused };
  }

  function isNodeHidden(node) {
    var attrs = graph.getNodeAttributes(node);
    if (activeIssues.size > 0) {
      var nodeIssues = attrs.issues || [];
      var visible = false;
      for (var i = 0; i < nodeIssues.length; i++) {
        if (activeIssues.has(nodeIssues[i])) { visible = true; break; }
      }
      if (!visible) return true;
    }
    var totalDeg = (attrs.in_degree || 0) + (attrs.out_degree || 0);
    if (attrs.role !== "contributor" && totalDeg < minDegree) return true;
    return false;
  }

  function groupOf(node) {
    return String(graph.getNodeAttribute(node, colorMode));
  }

  function inActiveGroup(node) {
    var group = hoveredGroup || pinnedGroup;
    return !group || groupOf(node) === group;
  }

  function renderLegend() {
    var mode = MODES[colorMode], groups = {};
    graph.forEachNode(function (key, attrs) {
      var g = groups[groupOf(key)] || (groups[groupOf(key)] = { color: attrs.color, size: 0 });
      g.size++;
    });
    var keys = Object.keys(groups).sort(function (a, b) {
      return mode.order ? mode.order.indexOf(a) - mode.order.indexOf(b) : groups[b].size - groups[a].size;
    });

    document.getElementById("legend-title").textContent = mode.title;
    var list = document.getElementById("legend-list");
    list.innerHTML = "";
    list.scrollLeft = 0;
    keys.forEach(function (group) {
      var li = document.createElement("li");
      var btn = document.createElement("button");
      btn.dataset.group = group;
      btn.setAttribute("aria-pressed", "false");
      btn.innerHTML = '<i style="background:' + groups[group].color + '"></i><span>' +
        esc(mode.name(group)) + '</span><b></b>';
      btn.addEventListener("click", function () {
        pinnedGroup = pinnedGroup === group ? null : group;
        hoveredGroup = null;
        list.querySelectorAll("button").forEach(function (b) {
          b.setAttribute("aria-pressed", String(b.dataset.group === pinnedGroup));
        });
        renderer.refresh();
      });
      btn.addEventListener("pointerenter", function (e) {
        if (e.pointerType !== "mouse") return;
        hoveredGroup = group;
        renderer.refresh();
      });
      btn.addEventListener("pointerleave", function () {
        if (!hoveredGroup) return;
        hoveredGroup = null;
        renderer.refresh();
      });
      li.appendChild(btn);
      list.appendChild(li);
    });
  }

  function setColorMode(mode) {
    colorMode = mode;
    pinnedGroup = hoveredGroup = null;
    graph.forEachNode(function (key, attrs) {
      graph.setNodeAttribute(key, "color", attrs["color_" + mode]);
    });
    document.querySelectorAll(".color-btn").forEach(function (btn) {
      btn.classList.toggle("active", btn.dataset.mode === mode);
    });
    renderLegend();
    updateStats();
  }

  function updateIssueFilter() {
    activeIssues.clear();
    var checkboxes = document.querySelectorAll(".issue-cb");
    var allChecked = true;
    checkboxes.forEach(function (cb) {
      if (cb.checked) {
        activeIssues.add(cb.value);
      } else {
        allChecked = false;
      }
    });
    if (allChecked) activeIssues.clear();
    renderer.refresh();
    updateStats();
  }

  function updateDegreeFilter(val) {
    minDegree = parseInt(val, 10);
    document.getElementById("degree-value").textContent = val;
    renderer.refresh();
    updateStats();
  }

  function handleSearch(query) {
    var suggestions = document.getElementById("search-suggestions");
    if (!query || query.length < 2) {
      suggestions.style.display = "none";
      return;
    }
    var q = query.toLowerCase();
    var matches = nodeLabels.filter(function (n) {
      return n.label.toLowerCase().indexOf(q) !== -1;
    }).slice(0, 10);

    if (matches.length === 0) {
      suggestions.style.display = "none";
      return;
    }

    suggestions.innerHTML = "";
    matches.forEach(function (m) {
      var div = document.createElement("div");
      div.className = "suggestion";
      div.textContent = m.label;
      div.addEventListener("click", function () {
        selectSearchResult(m.key);
        suggestions.style.display = "none";
        document.getElementById("search-input").value = m.label;
      });
      suggestions.appendChild(div);
    });
    suggestions.style.display = "block";
  }

  function applyDeepLink() {
    var nodeKey = new URLSearchParams(window.location.search).get("node");
    // Las figuras unificadas conservan sus enlaces anteriores.
    nodeKey = (graphData.metadata.aliases || {})[nodeKey] || nodeKey;
    if (!nodeKey || !graph.hasNode(nodeKey)) return;
    // Wait one frame so the renderer has computed node display data.
    requestAnimationFrame(function () {
      selectSearchResult(nodeKey);
    });
    var input = document.getElementById("search-input");
    if (input) input.value = graph.getNodeAttribute(nodeKey, "label") || nodeKey;
  }

  function selectSearchResult(nodeKey) {
    selectedNode = nodeKey;
    if (COMPACT.matches) {
      document.getElementById("search-input").value = graph.getNodeAttribute(nodeKey, "label");
    }
    showDetailPanel(nodeKey);
    history.replaceState(null, "", "?node=" + encodeURIComponent(nodeKey));

    // The camera works in the framed (normalized) coordinate system, not in
    // raw graph coordinates — getNodeDisplayData converts for us.
    var display = renderer.getNodeDisplayData(nodeKey);
    var camera = renderer.getCamera();
    if (display) {
      camera.animate({ x: display.x, y: display.y, ratio: 0.3 }, { duration: 500 });
    }
    updateFocus();
  }

  function showDetailPanel(nodeKey) {
    var attrs = graph.getNodeAttributes(nodeKey);
    var panel = document.getElementById("detail-panel");

    document.getElementById("detail-name").textContent = attrs.label || nodeKey;

    var year = attrs.birth_year;
    document.getElementById("detail-dates").innerHTML =
      year ? "<strong>Nacimiento:</strong> " + (year < 0 ? -year + " a. C." : year) : "";

    document.getElementById("detail-country").innerHTML =
      "<strong>País:</strong> " + esc(COUNTRIES[attrs.country] || attrs.country || "Desconocido");

    document.getElementById("detail-period").innerHTML =
      "<strong>Período:</strong> " + esc(PERIODS[attrs.period] || "Desconocido");

    document.getElementById("detail-community").innerHTML =
      "<strong>Comunidad:</strong> " + (attrs.community !== undefined ? attrs.community : "—");

    document.getElementById("detail-type").innerHTML =
      "<strong>Rol:</strong> " + (ROLES[attrs.role] || ROLES.cited);

    document.getElementById("detail-degree").innerHTML =
      "<strong>Citado por:</strong> " + (attrs.in_degree || 0) +
      " &nbsp; <strong>Cita:</strong> " + (attrs.out_degree || 0);

    var issueText = (attrs.issues || []).map(function (i) { return ISSUES[i] || i; }).join(", ") || "—";
    document.getElementById("detail-issues").innerHTML =
      "<strong>Números:</strong> " + issueText;

    var wdEl = document.getElementById("detail-wikidata");
    if (attrs.wikidata) {
      wdEl.innerHTML = '<a href="' + attrs.wikidata + '" target="_blank" rel="noopener">Wikidata &rarr;</a>';
    } else {
      wdEl.innerHTML = "";
    }

    var ficha = document.getElementById("detail-ficha");
    ficha.innerHTML = "";
    if (passages.fichas[nodeKey] !== undefined) {
      ficha.appendChild(fichaLink(nodeKey, "", "Ver ficha y pasajes →"));
    }

    var neighbors = graph.neighbors(nodeKey);
    var list = document.getElementById("neighbor-list");
    list.innerHTML = "";
    neighbors.sort(function (a, b) {
      var la = graph.getNodeAttribute(a, "label") || a;
      var lb = graph.getNodeAttribute(b, "label") || b;
      return la.localeCompare(lb);
    });
    neighbors.forEach(function (nkey) {
      var li = document.createElement("li");
      li.textContent = graph.getNodeAttribute(nkey, "label") || nkey;
      li.addEventListener("click", function () {
        selectSearchResult(nkey);
      });
      var link = passagesLink(nodeKey, nkey) || passagesLink(nkey, nodeKey);
      if (link) li.appendChild(link);
      list.appendChild(li);
    });

    panel.classList.remove("hidden");
    panel.scrollTop = 0;
  }

  function fichaLink(node, citing, text) {
    var a = document.createElement("a");
    a.href = "../figura/" + encodeURIComponent(node) + "/" + (citing ? "#de-" + encodeURIComponent(citing) : "");
    a.target = "_top";
    a.textContent = text;
    a.addEventListener("click", function (e) { e.stopPropagation(); });
    return a;
  }

  /** Enlace a los pasajes donde una figura es citada por otra. */
  function passagesLink(cited, citing) {
    var n = (passages.pasajes[cited] || {})[citing];
    return n ? fichaLink(cited, citing, n + (n === 1 ? " pasaje" : " pasajes")) : null;
  }

  function hideDetailPanel() {
    document.getElementById("detail-panel").classList.add("hidden");
  }

  function updateStats() {
    if (!graph) return;
    var visible = 0, byGroup = {};
    graph.forEachNode(function (key) {
      if (isNodeHidden(key)) return;
      visible++;
      byGroup[groupOf(key)] = (byGroup[groupOf(key)] || 0) + 1;
    });
    document.querySelectorAll("#legend-list button").forEach(function (btn) {
      var n = byGroup[btn.dataset.group] || 0;
      btn.querySelector("b").textContent = n;
      btn.classList.toggle("empty", !n);
    });
    document.getElementById("visible-count").textContent =
      visible + " / " + graph.order + " nodos visibles";
  }

  function initUI(data) {
    document.querySelectorAll(".color-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setColorMode(btn.dataset.mode);
      });
    });

    document.querySelectorAll(".issue-cb").forEach(function (cb) {
      cb.addEventListener("change", updateIssueFilter);
    });

    var slider = document.getElementById("degree-slider");
    slider.addEventListener("input", function () {
      updateDegreeFilter(slider.value);
    });

    var searchInput = document.getElementById("search-input");
    searchInput.addEventListener("input", function () {
      handleSearch(searchInput.value);
    });
    searchInput.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        searchInput.value = "";
        document.getElementById("search-suggestions").style.display = "none";
      }
    });

    document.addEventListener("click", function (e) {
      if (!document.getElementById("search-container").contains(e.target)) {
        document.getElementById("search-suggestions").style.display = "none";
      }
    });

    document.getElementById("close-panel").addEventListener("click", closeDetail);

    var filters = document.getElementById("filters-toggle");
    filters.addEventListener("click", function () {
      filters.setAttribute("aria-expanded", String(filters.getAttribute("aria-expanded") !== "true"));
      renderer.refresh();
    });

    activeIssues.clear();
  }
})();
