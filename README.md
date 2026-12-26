# Revista SITIO — Edición Crítica Digital

Edición digital de *Revista SITIO* (Buenos Aires, 1981-1987), una publicación literaria y cultural argentina dirigida por Ramón Alcalde, Eduardo Grüner, Luis Gusmán, Jorge Jinkis, Mario Levin y Luis Thonis. Aparecida durante los últimos años de la dictadura militar y la transición democrática, *SITIO* fue una de las revistas intelectuales clave del período, junto a *Punto de Vista* y *Babel*.

Frente a la tradición "culturalista" representada por revistas como *Contorno* y *Punto de Vista*, que abordaban la literatura principalmente como evidencia para el análisis social y cultural, *SITIO* propuso una reorientación radical: interpretar los fenómenos externos a través de la literatura, tratando la lectura como una práctica irreductible y no como un medio para acceder a un conocimiento extraliterario.

## Contenido

Esta edición digital comprende:

- **Codificación TEI-XML** de los seis números de la revista (1981-1987), con marcado de personas, lugares, obras y organizaciones citadas.
- **Visualizaciones interactivas** de la red de citas: explorador de red, comunidades intelectuales, biografías de figuras citadas, afinidades editoriales, flujos de citación y figuras de "resistencia".
- **Pipeline de análisis** en Python para regenerar las visualizaciones a partir de los archivos TEI fuente.

### Estructura del repositorio

```
revista-sitio-digital/
├── TEI/                    # Archivos TEI-XML fuente
│   ├── issue_1.xml ... issue_6.xml
│   ├── listPerson.xml
│   ├── listBibl.xml
│   ├── listPlaces2.xml
│   └── listEd2.xml
│
├── visualizations/         # Pipeline de análisis (Python)
│
├── sigma-viz/              # Explorador de red (Sigma.js)
├── map/                    # Comunidades intelectuales
├── timeline/               # Biografías de figuras
├── contributors/           # Afinidades editoriales
├── flows/                  # Flujos de citación
├── shadows/                # Resistencias
│
├── shared/                 # Estilos compartidos
└── server.py               # Servidor HTTP local para desarrollo
```

## Cómo usar

### Visualizar localmente

```bash
python server.py
```

Luego abrir `http://localhost:9000` en el navegador y navegar entre las visualizaciones.

### Regenerar las visualizaciones desde el XML

```bash
pip install lxml networkx numpy scipy pyvis pandas matplotlib seaborn
python -m visualizations.run_all
```

### Regenerar la edición de lectura desde el XML

Las páginas de lectura (`_txtxpagina/`), los índices de cada número (`_indices/`,
`_pages/02-edicion-digital.html`), las fichas e índices de figuras, obras y lugares
(`_fichas/`), los datos del buscador (`assets/data/busqueda.json`) y los pasajes que
enlaza la red (`sigma-viz/data/pasajes.json`) se generan a partir de los archivos TEI con:

```bash
python TEI/build_edition.py
```

La página de bibliografía (`_recursos/05-biblio.md`) se genera a partir de
`TEI/listBibl.xml` con:

```bash
python TEI/build_biblio.py
```

El recuadro «Leer junto a…» (`_data/lecturas.json`) se arma después, a partir de esas
páginas, con:

```bash
python TEI/lecturas.py
```

Conviene regenerar primero las visualizaciones y después la edición, porque las
fichas enlazan a las figuras del grafo.

### Corregir nombres sin tocar el XML

`TEI/curaduria.json` reúne las correcciones de presentación que se aplican al
generar la edición y las visualizaciones: nombres, fechas, personas duplicadas,
firmas de los índices y autores/as traducidos o reproducidos (que no se cuentan
como colaboradores/as).

## Editores digitales

Federico Cortés, Matei Chihaia, Juan Manuel Franca, Gimena del Rio Riande y Gabriel Calarco (eds.).

Citar esta edición como: Cortés, Federico, Chihaia, Matei, Franca, Juan Manuel, del Rio Riande, Gimena,
Calarco, Gabriel (eds.). (2026). *Revista SITIO. Edición crítica digital*. HD LAB.
https://hdlab.space/revista-sitio-digital/. ISSN 3072-7715.

## Licencia

Los materiales de esta edición están publicados bajo licencia [Creative Commons Atribución 4.0 Internacional (CC BY 4.0)](LICENSE).
