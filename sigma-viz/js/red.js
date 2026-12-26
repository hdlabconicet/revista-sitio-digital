/**
 * Revista SITIO — Capa de dibujo de la red.
 *
 * Sigma se ocupa de la cámara, los eventos y los filtros; esta capa pinta en un
 * canvas propio las líneas curvas (con el color de quien cita), los nodos con
 * borde y las etiquetas sin superposición.
 */
window.RedSitio = (function () {
  "use strict";

  var INK = "#2b2826";
  var CLEAR = "rgba(0,0,0,0)";
  var FONT = "'Segoe UI', Roboto, sans-serif";

  function rgb(hex) {
    return [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16); });
  }

  var mixCache = {};
  /** Oscurece un color hacia la tinta de los textos. */
  function shade(color, amount) {
    var key = color + amount;
    if (!mixCache[key]) {
      var a = rgb(color), b = rgb(INK);
      mixCache[key] = "rgb(" + a.map(function (v, i) {
        return Math.round(v + (b[i] - v) * amount);
      }).join(",") + ")";
    }
    return mixCache[key];
  }

  /**
   * options: { container, nodeReducer, edgeReducer, upright }
   * upright() indica si el grafo está girado para una pantalla vertical.
   * Los reductores devuelven { hidden, color, dimmed } y { hidden, focused }.
   */
  function create(graph, options) {
    var container = options.container;
    var nodeState = {};
    var edgeState = {};
    var hovered = null;

    // Los tamaños se piensan para una ventana amplia y se reducen en la portada.
    function scale() {
      var w = container.clientWidth, h = container.clientHeight;
      var fit = options.upright() ? Math.min(h / 1200, w / 640) : Math.min(w / 1200, h / 640);
      return Math.max(0.5, Math.min(1.25, fit));
    }

    function drawHover(ctx, data) {
      if (!data.label) return;
      ctx.font = "600 13px " + FONT;
      var width = ctx.measureText(data.label).width;
      var x = data.x + data.size + 5;
      // Cerca del borde derecho, el cartel va del otro lado del nodo.
      if (x + width + 14 > container.clientWidth) x = data.x - data.size - 19 - width;
      ctx.fillStyle = INK;
      ctx.fillRect(x, data.y - 12, width + 14, 24);
      ctx.fillStyle = "#fff";
      ctx.textBaseline = "middle";
      ctx.fillText(data.label, x + 7, data.y + 1);
      ctx.textBaseline = "alphabetic";
    }

    var renderer = new Sigma(graph, container, {
      minCameraRatio: 0.1,
      maxCameraRatio: 10,
      stagePadding: 24,
      labelRenderer: function () {},
      hoverRenderer: drawHover,
      // Sigma conserva la geometría (para detectar el mouse) pero no pinta.
      nodeReducer: function (node, data) {
        var state = options.nodeReducer(node, data);
        var size = data.size * scale();
        nodeState[node] = { hidden: state.hidden, dimmed: state.dimmed, color: state.color, size: size };
        return Object.assign({}, data, {
          hidden: !!state.hidden,
          highlighted: !!state.highlighted,
          label: state.dimmed ? "" : data.label,
          size: size,
          color: CLEAR,
        });
      },
      edgeReducer: function (edge, data) {
        edgeState[edge] = options.edgeReducer(edge, data);
        return Object.assign({}, data, { hidden: true });
      },
    });

    var canvas = document.createElement("canvas");
    canvas.className = "red-canvas";
    container.insertBefore(canvas, container.firstChild);
    var ctx = canvas.getContext("2d");

    var bySize = graph.nodes().sort(function (a, b) {
      return graph.getNodeAttribute(b, "size") - graph.getNodeAttribute(a, "size");
    });
    var edges = graph.edges().map(function (e) {
      return { key: e, source: graph.source(e), target: graph.target(e) };
    });
    var isLeaf = {};
    graph.forEachNode(function (n) { isLeaf[n] = graph.neighbors(n).length === 1; });

    renderer.on("enterNode", function (e) { hovered = e.node; });
    renderer.on("leaveNode", function () { hovered = null; });

    function drawEdges(points, focus) {
      // Un solo trazo por color y tipo de línea.
      var batches = {};
      edges.forEach(function (e) {
        var state = edgeState[e.key];
        if (!state || state.hidden) return;
        var color = graph.getNodeAttribute(e.source, "color");
        var leaf = isLeaf[e.source] || isLeaf[e.target];
        var key = color + leaf;
        var batch = batches[key] || (batches[key] = { color: color, leaf: leaf, path: new Path2D() });
        var s = points[e.source], t = points[e.target];
        batch.path.moveTo(s.x, s.y);
        if (leaf) {
          batch.path.lineTo(t.x, t.y);
        } else {
          var dx = t.x - s.x, dy = t.y - s.y;
          batch.path.quadraticCurveTo(
            (s.x + t.x) / 2 - dy * 0.14, (s.y + t.y) / 2 + dx * 0.14, t.x, t.y);
        }
      });
      ctx.lineWidth = focus ? 1.2 : 0.8;
      Object.keys(batches).forEach(function (key) {
        var batch = batches[key];
        ctx.strokeStyle = shade(batch.color, 0.22);
        ctx.globalAlpha = focus ? 0.75 : batch.leaf ? 0.3 : 0.26;
        ctx.stroke(batch.path);
      });
      ctx.globalAlpha = 1;
    }

    function drawNodes(points, zoom, width, height) {
      // Los atenuados van primero, para que no tapen a los destacados.
      var dimmed = function (n) { return !!(nodeState[n] && nodeState[n].dimmed); };
      var order = bySize.filter(dimmed).concat(bySize.filter(function (n) { return !dimmed(n); }));
      order.forEach(function (n) {
        var state = nodeState[n];
        if (!state || state.hidden) return;
        var p = points[n], r = state.size * zoom;
        if (p.x < -r || p.y < -r || p.x > width + r || p.y > height + r) return;
        ctx.beginPath();
        ctx.arc(p.x, p.y, r, 0, 2 * Math.PI);
        ctx.fillStyle = state.color;
        ctx.fill();
        if (state.dimmed) return;
        ctx.strokeStyle = shade(state.color, 0.42);
        ctx.lineWidth = r > 8 ? 1.6 : r > 3 ? 1 : 0.7;
        ctx.stroke();
      });
    }

    /** De mayor a menor; se omite la etiqueta que pisaría a otra. */
    function drawLabels(points, zoom, width, height, focus) {
      var k = scale();
      var minSize = focus ? 3 : k < 0.7 ? 8.5 : 5.6;
      var taken = [];
      bySize.forEach(function (n) {
        var state = nodeState[n];
        if (!state || state.hidden) return;
        var r = state.size * zoom;
        if (r <= 7) return;
        var p = points[n], h = r * 0.7;
        taken.push({ x0: p.x - h, y0: p.y - h, x1: p.x + h, y1: p.y + h, node: n });
      });

      ctx.lineJoin = "round";
      ctx.textBaseline = "middle";
      bySize.forEach(function (n) {
        var state = nodeState[n];
        if (!state || state.hidden || state.dimmed || n === hovered) return;
        if (state.size / k * zoom < minSize) return;
        var contributor = graph.getNodeAttribute(n, "role") === "contributor";
        var text = graph.getNodeAttribute(n, "label");
        var p = points[n], r = state.size * zoom;
        ctx.font = contributor ? "600 12.5px " + FONT : "11.5px " + FONT;
        var w = ctx.measureText(text).width;
        var spots = [
          [p.x + r + 4, p.y], [p.x - r - 4 - w, p.y],
          [p.x - w / 2, p.y + r + 9], [p.x - w / 2, p.y - r - 9],
        ];
        for (var i = 0; i < spots.length; i++) {
          var box = { x0: spots[i][0] - 2, y0: spots[i][1] - 7, x1: spots[i][0] + w + 2, y1: spots[i][1] + 7 };
          if (box.x0 < 0 || box.x1 > width || box.y0 < 0 || box.y1 > height) continue;
          var clash = taken.some(function (o) {
            return o.node !== n && box.x0 < o.x1 && box.x1 > o.x0 && box.y0 < o.y1 && box.y1 > o.y0;
          });
          if (clash) continue;
          taken.push(box);
          ctx.strokeStyle = "rgba(255,255,255,.88)";
          ctx.lineWidth = 3.5;
          ctx.strokeText(text, spots[i][0], spots[i][1]);
          ctx.fillStyle = contributor ? INK : "#5a534d";
          ctx.fillText(text, spots[i][0], spots[i][1]);
          break;
        }
      });
    }

    function draw() {
      var width = container.clientWidth, height = container.clientHeight;
      var dpr = window.devicePixelRatio || 1;
      var pw = Math.round(width * dpr), ph = Math.round(height * dpr);
      if (canvas.width !== pw || canvas.height !== ph) {
        canvas.width = pw;
        canvas.height = ph;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      var zoom = 1 / Math.sqrt(renderer.getCamera().ratio);
      var points = {};
      graph.forEachNode(function (n, a) {
        points[n] = renderer.graphToViewport({ x: a.x, y: a.y });
      });
      var focus = edges.some(function (e) { return edgeState[e.key] && edgeState[e.key].focused; });
      drawEdges(points, focus);
      drawNodes(points, zoom, width, height);
      drawLabels(points, zoom, width, height, focus);
    }

    renderer.on("afterRender", draw);
    renderer.refresh();
    return renderer;
  }

  return { create: create };
})();
