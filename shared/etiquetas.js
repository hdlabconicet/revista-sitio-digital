// Nombres en español de los valores que traen los datos de las visualizaciones.
var ETIQUETAS = (function () {
  "use strict";

  // El período se asigna según el año de nacimiento.
  var PERIODS = {
    "Antiquity (Archaic)": "Antigüedad arcaica",
    "Classical Antiquity": "Antigüedad clásica",
    "Hellenistic/Roman": "Época helenística y romana",
    "Medieval": "Edad Media",
    "Renaissance": "Renacimiento",
    "Early Modern": "Edad Moderna",
    "Revolutionary Era": "Era de las revoluciones (1789-1848)",
    "Long 19th Century": "Segunda mitad del siglo XIX (1848-1914)",
    "World Wars Era": "Guerras mundiales (1914-1945)",
    "Contemporary": "Contemporáneo (desde 1945)",
    "Unknown": "Desconocido",
  };

  var COUNTRIES = {
    "France": "Francia", "Germany": "Alemania", "Italy": "Italia",
    "United Kingdom": "Reino Unido", "United States": "Estados Unidos",
    "Spain": "España", "Greece": "Grecia", "Ireland": "Irlanda",
    "Switzerland": "Suiza", "Poland": "Polonia", "Netherlands": "Países Bajos",
    "Russia": "Rusia", "Denmark": "Dinamarca", "Belgium": "Bélgica",
    "Mexico": "México", "Hungary": "Hungría", "Peru": "Perú", "Brazil": "Brasil",
    "Czech Republic": "República Checa", "Japan": "Japón", "Romania": "Rumania",
    "Sweden": "Suecia", "Norway": "Noruega", "Unknown": "Desconocido",
  };

  var REGIONS = {
    "Latin America": "América Latina", "Western Europe": "Europa occidental",
    "Eastern Europe": "Europa oriental", "North America": "América del Norte",
    "Southern Europe / Classical": "Europa meridional y mundo clásico",
    "Scandinavia": "Escandinavia", "Asia": "Asia", "Middle East": "Medio Oriente",
    "Other/Unknown": "Otras o sin datos",
  };

  return { PERIODS: PERIODS, COUNTRIES: COUNTRIES, REGIONS: REGIONS };
})();
