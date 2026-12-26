/**
 * Revista SITIO: mantiene los globos de assets/balloon.css dentro de la pantalla.
 *
 * El globo se centra sobre la palabra. Al abrirse, se mide dónde quedaría y se
 * lo corre hacia adentro si pasa de un borde, o hacia abajo si no entra arriba.
 */
(function () {
  "use strict";

  var MARGIN = 12;

  function place(el) {
    // Un punto invisible en el mismo lugar que toma el globo.
    var probe = document.createElement("i");
    probe.style.cssText = "position:absolute;left:50%;bottom:100%;width:0;height:0;overflow:hidden";
    el.appendChild(probe);
    var point = probe.getBoundingClientRect();
    el.removeChild(probe);

    var style = getComputedStyle(el, ":after");
    var half = parseFloat(style.width) / 2;
    if (!half) return;
    var width = document.documentElement.clientWidth;
    var dx = 0;
    if (point.left - half < MARGIN) dx = MARGIN - (point.left - half);
    if (point.left + half > width - MARGIN) dx = width - MARGIN - (point.left + half);
    el.style.setProperty("--globo-dx", Math.round(dx) + "px");

    var fits = point.top - parseFloat(style.height) - 11 >= 0;
    el.setAttribute("data-balloon-pos", fits ? "up" : "down");
  }

  document.addEventListener("mouseover", function (e) {
    var el = e.target.closest && e.target.closest("[data-balloon]");
    if (el && !el.contains(e.relatedTarget)) place(el);
  });
})();
