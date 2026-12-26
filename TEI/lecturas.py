"""Genera _data/lecturas.json: el recuadro «Leer junto a…» al pie de cada texto.

Lee las páginas ya generadas por build_edition.py (_txtxpagina/ y _fichas/figura/);
no usa ni modifica los XML. Volver a correrlo después de build_edition.py:

    python TEI/lecturas.py

Dos textos se sugieren si uno nombra a quien firma el otro, o si comparten figuras
(dos o más, o una poco frecuente en la revista). Los créditos de traducción no cuentan.
"""
import collections
import html
import json
import math
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MAX_TARJETAS = 3
PUNTAJE_MINIMO = 0.05
PESO_MENCION = 0.25

# Menciones sin una frase citable (firmas, títulos, notas): texto redactado a mano.
NOTAS = {
    ("issue_1-01", "leo_strauss"): "«Por eso Leo Strauss. Porque sólo es imposible dejar de decir.»",
    ("issue_1-18", "sylvia_molloy"): "«Ya lo ha observado agudamente Sylvia Molloy: “El lector adulto suele aceptar la falta de límites…”»",
    ("issue_1-18", "ana_barrenechea"): "Cita el estudio de Barrenechea sobre lo fantástico.",
    ("issue_1-25", "nestor_perlongher"): "Incluye una carta de Perlongher.",
    ("issue_2-13", "sylvia_molloy"): "Incluye una reseña de En breve cárcel, de Sylvia Molloy.",
    ("issue_2-13", "noemi_ulla"): "Incluye una reseña de Urdimbre, de Noemí Ulla.",
    ("issue_2-19", "leonidas_lamborghini"): "Incluye una carta de Leónidas Lamborghini.",
    ("issue_2-19", "ana_barrenechea"): "Incluye una carta de Ana María Barrenechea.",
    ("issue_4-5-20", "sylvia_molloy"): "«Sylvia Molloy observó en Darío la relación entre el blanco y el cuerpo de la mujer.»",
    ("issue_3-10", "witold_gombrowicz"): "Lleva un epígrafe de Gombrowicz.",
}
# «Jorge y Luis», en una carta: la identificación de Luis está por confirmar.
OMITIR = {("issue_1-25", "luis_thonis")}

FIRMA = re.compile(r'<p class="tei-(?:byline|signed)".*?</p>', re.S)
PERSONA = re.compile(r'<a class="ann ann-person[^>]*figura/([^/"]+)/[^>]*>')
TRADUCTOR = re.compile(
    r"(tradujo:|\btraducido por|\btraducci[oó]n( y [a-z ]+)?( de|:)|\btrad\.?,? de|\bversi[oó]n española de)\s*$", re.I)
FIN_FRASE = r'[.!?…]["”»)]?'


def plano(fragmento):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragmento))).strip()


def campo(cabecera, nombre):
    m = re.search(rf"^{nombre}: *(.*)$", cabecera, re.M)
    valor = m[1].strip() if m else ""
    return valor[1:-1].replace("''", "'") if valor[:1] == "'" else valor


def leer_textos():
    textos = {}
    for archivo in sorted((REPO / "_txtxpagina").glob("issue_*.html")):
        _, cabecera, cuerpo = archivo.read_text(encoding="utf-8").split("---", 2)
        firmas = " ".join(FIRMA.findall(cuerpo))
        sin_firmas = FIRMA.sub("", cuerpo)
        menciones = collections.Counter()
        for m in PERSONA.finditer(sin_firmas):
            previo = sin_firmas[max(0, m.start() - 700):m.start()].split(">", 1)[-1]
            if not TRADUCTOR.search(re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", previo))[-45:]):
                menciones[m[1]] += 1
        textos[archivo.stem] = {
            "titulo": campo(cabecera, "title"), "autor": campo(cabecera, "author"),
            "numero": f"N.º {campo(cabecera, 'issue_num')} ({campo(cabecera, 'year')})",
            "firman": dict.fromkeys(PERSONA.findall(firmas)), "menciones": menciones,
            "cuerpo": re.sub(r"<sup.*?</sup>", "", re.split(r'<section class="fn-notes"', sin_firmas)[0], flags=re.S),
        }
    return textos


def frases(cuerpo, persona):
    """Frases donde se nombra a la persona, de la más a la menos citable."""
    halladas = []
    for parrafo in re.findall(r"<p\b[^>]*>(.*?)</p>", cuerpo, re.S):
        for m in PERSONA.finditer(parrafo):
            if m[1] != persona:
                continue
            antes, despues = plano(parrafo[:m.start()]), plano(parrafo[m.start():])
            crudo = parrafo[:m.start()]
            texto = antes + (" " if crudo.rstrip() != crudo else "") + despues
            pos = len(antes) + 1
            inicio = max([x.end() for x in re.finditer(r"(?<![A-Z])(?<!\b[A-Za-z])" + FIN_FRASE + r"\s+", texto[:pos])] or [0])
            fin = re.search(r"(?<![ (][A-Z])" + FIN_FRASE + r"(\s|$)", texto[pos + 3:])
            frase = texto[inicio:pos + 3 + fin.end() if fin else len(texto)].strip()
            if len(frase) > 190:
                desde = max(0, pos - inicio - 85)
                hasta = min(len(frase), desde + 175)
                corte = frase[desde:hasta]
                if desde:
                    corte = "…" + corte.split(" ", 1)[-1]
                if hasta < len(frase):
                    corte = corte.rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
                frase = corte
            if len(frase) < 45:
                continue
            puntos = -abs(len(frase) - 140)
            puntos -= 40 if frase[0] == "…" else 0
            puntos -= 30 if frase[-1] == "…" else 0
            puntos -= 60 if re.search(r"\bp\.|op\. cit|ed\.|\d{4}|Trad", frase) else 0
            puntos -= 25 if frase.count("(") != frase.count(")") else 0
            halladas.append((puntos, frase))
    return [f for _, f in sorted(halladas, reverse=True)]


def construir(textos, nombres):
    frecuencia = collections.Counter(p for t in textos.values() for p in t["menciones"])
    firmados = collections.Counter(p for t in textos.values() for p in t["firman"])
    peso = {p: math.log(len(textos) / n) ** 2 for p, n in frecuencia.items()}
    norma = {k: sum(peso[p] for p in t["menciones"]) ** 0.5 for k, t in textos.items()}

    def nombrados(de, en):
        """Quienes firman `de` y son nombrados en `en` (solo firmas poco frecuentes)."""
        firman = textos[de]["firman"]
        return [p for p in firman if p not in textos[en]["firman"]
                and len(firman) <= 2 and firmados[p] <= 4 and p in textos[en]["menciones"]]

    salida = {}
    for a, ta in textos.items():
        candidatos = []
        for b, tb in textos.items():
            if a == b:
                continue
            comunes = [p for p in ta["menciones"].keys() & tb["menciones"].keys()
                       if p in nombres and p not in ta["firman"] and p not in tb["firman"]]
            comunes.sort(key=lambda p: (frecuencia[p], -min(ta["menciones"][p], tb["menciones"][p]), p))
            aca, alla = nombrados(b, a), nombrados(a, b)
            if not (len(comunes) >= 2 or any(frecuencia[p] <= 3 for p in comunes) or aca or alla):
                continue
            puntaje = sum(peso[p] for p in comunes) / (norma[a] * norma[b] + 8)
            puntaje += PESO_MENCION * (bool(aca) + bool(alla))
            if puntaje >= PUNTAJE_MINIMO:
                candidatos.append((-round(puntaje, 6), b, comunes, aca, alla))
        tarjetas, usadas = [], set()
        for _, b, comunes, aca, alla in sorted(candidatos)[:MAX_TARJETAS]:
            motivo = None
            for lugar, texto, persona in [("alla", b, p) for p in alla[:1]] + [("aca", a, p) for p in aca[:1]]:
                if (texto, persona) in OMITIR:
                    continue
                if (texto, persona) in NOTAS:
                    motivo = (lugar, NOTAS[texto, persona])
                    break
                libres = [f for f in frases(textos[texto]["cuerpo"], persona) if f not in usadas]
                if libres:
                    usadas.add(libres[0])
                    motivo = (lugar, f"«{libres[0]}»")
                    break
            if not motivo and not comunes:
                continue
            tarjeta = {"id": b, "titulo": textos[b]["titulo"], "autor": textos[b]["autor"], "numero": textos[b]["numero"]}
            if motivo:
                lugar, texto = motivo
                if texto[0] == "«":
                    tarjeta["cita"] = texto
                    if lugar == "aca":
                        tarjeta["en_este_texto"] = True
                else:
                    tarjeta["nota"] = f"Este texto {texto[0].lower()}{texto[1:]}" if lugar == "aca" else texto
            if comunes:
                tarjeta["comunes"] = ", ".join(nombres[p] for p in comunes[:3])
                if len(comunes) > 3:
                    tarjeta["mas"] = len(comunes) - 3
            tarjetas.append(tarjeta)
        if tarjetas:
            salida[a] = tarjetas
    return salida


def main():
    nombres = {f.stem: campo(f.read_text(encoding="utf-8").split("---", 2)[1], "title")
               for f in (REPO / "_fichas" / "figura").glob("*.html")}
    salida = construir(leer_textos(), nombres)
    destino = REPO / "_data" / "lecturas.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(salida)} textos, {sum(map(len, salida.values()))} sugerencias")


if __name__ == "__main__":
    main()
