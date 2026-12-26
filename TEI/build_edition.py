#!/usr/bin/env python3
"""Build the Revista SITIO reading edition from the TEI-XML sources.

For each issue, every top-level <body>/<div> (an article / section) becomes one
reading page written to `_txtxpagina/`, and a table of contents is written to
`_pages/02-edicion-digital.html` (permalink /indice/).

Inline annotations are preserved: people, places and works with a known @ref get
a balloon tooltip and a link to their own page, built by fichas.py together with
the indexes and the search data; <term> and <bibl> get light styling; editorial
<note> elements become collapsible asides.

Usage (from the repo root or the TEI/ directory):

    python TEI/build_edition.py

Dependencies: lxml (already used by the visualizations pipeline).
"""

import html
import json
import re
from pathlib import Path

import lxml.etree as ET

import build_biblio
import fichas

# --- Paths / constants -------------------------------------------------------
TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
NS = {"tei": TEI_NS}

TEI_DIR = Path(__file__).resolve().parent          # TEI/
REPO = TEI_DIR.parent                               # repo root
OUT_DIR = REPO / "_txtxpagina"
IDX_DIR = REPO / "_indices"
INDICE = REPO / "_pages" / "02-edicion-digital.html"

ISSUES = [
    {"key": "issue_1", "file": "issue_1.xml", "label": "1", "year": 1981,
     "slug": "numero-1", "cover": "Sitio-1_tapa.jpg",
     "ahira": "https://ahira.com.ar/ejemplares/sitio-no-1/"},
    {"key": "issue_2", "file": "issue_2.xml", "label": "2", "year": 1982,
     "slug": "numero-2", "cover": "Sitio-2_tapa-n.jpg",
     "ahira": "https://ahira.com.ar/ejemplares/sitio-no-2/"},
    {"key": "issue_3", "file": "issue_3.xml", "label": "3", "year": 1983,
     "slug": "numero-3", "cover": "Sitio-3_tapa-n.jpg",
     "ahira": "https://ahira.com.ar/ejemplares/sitio-no-3/"},
    {"key": "issue_4-5", "file": "issue_4-5.xml", "label": "4-5", "year": 1985,
     "slug": "numero-4-5", "cover": "Sitio-4-5_tapa.jpg",
     "ahira": "https://ahira.com.ar/ejemplares/sitio-no-4-5/"},
    {"key": "issue_6", "file": "issue_6.xml", "label": "6", "year": 1987,
     "slug": "numero-6", "cover": "Sitio-6_tapa-n.jpg",
     "ahira": "https://ahira.com.ar/ejemplares/sitio-no-6/"},
]

# Notes excluded from the reading edition. Types listed here are dropped
# wholesale; individual notes can be excluded via their xml:id or @target
# (without the leading '#') — note that most untyped (original) footnotes
# carry neither, so per-note curation of those requires adding ids to the TEI.
EXCLUDED_NOTE_TYPES = {"interpretation"}
EXCLUDED_NOTE_IDS = set()

PERSONS = {}  # populated by load_persons()

# Presentation corrections (names, dates, duplicates, signatures) that leave
# the TEI sources untouched.
CURATION = json.loads((TEI_DIR / "curaduria.json").read_text(encoding="utf-8"))

GRAPH_JSON = REPO / "sigma-viz" / "data" / "sigma_graph.json"
GRAPH_NODE_KEYS = set()  # populated by load_graph_keys(); keys == listPerson xml:ids


# --- Helpers -----------------------------------------------------------------
def local(el):
    return ET.QName(el).localname


def esc(text):
    return html.escape(text or "", quote=False)


def esc_attr(text):
    return html.escape(text or "", quote=True)


def collapse_ws(text):
    return re.sub(r"\s+", " ", (text or "")).strip()


def fmt_year(y):
    if y is None:
        return ""
    return f"{-y} a.C." if y < 0 else str(y)


def life_span(birth, death):
    if birth is not None and death is not None:
        return f"{fmt_year(birth)}–{fmt_year(death)}"
    if birth is not None:
        return f"n. {fmt_year(birth)}"
    if death is not None:
        return f"m. {fmt_year(death)}"
    return ""


def get_year(date_el):
    if date_el is None:
        return None
    for attr in ("when", "when-iso", "from", "notBefore", "to", "notAfter"):
        v = date_el.get(attr)
        if v:
            m = re.match(r"\s*(-?\d{1,4})", v)
            if m:
                return int(m.group(1))
    if date_el.text:
        m = re.search(r"(-?\d{3,4})", date_el.text)
        if m:
            return int(m.group(1))
    return None


def format_person_name(pn):
    if pn is None:
        return ""
    forenames = [collapse_ws(f.text) for f in pn.findall("tei:forename", NS) if f.text]
    surnames = [collapse_ws(s.text) for s in pn.findall("tei:surname", NS) if s.text]
    if forenames or surnames:
        return collapse_ws(" ".join(forenames + surnames))
    return collapse_ws("".join(pn.itertext()))


def load_persons():
    path = TEI_DIR / "listPerson.xml"
    root = ET.parse(str(path)).getroot()
    for person in root.findall(".//tei:person", NS):
        pid = person.get(XML_ID)
        if not pid:
            continue
        pn = person.find("tei:persName", NS)
        dates = CURATION["fechas"].get(pid, {})
        surnames = pn.findall("tei:surname", NS) if pn is not None else []
        wikidata = [
            i.text.strip() for i in person.findall(".//tei:idno", NS)
            if i.get("subtype") == "wikidata" and i.text
        ]
        PERSONS[pid] = {
            "name": CURATION["nombres"].get(pid) or format_person_name(pn),
            "birth": dates.get("birth", get_year(person.find("tei:birth/tei:date", NS))),
            "death": dates.get("death", get_year(person.find("tei:death/tei:date", NS))),
            "surname": collapse_ws(" ".join(s.text or "" for s in surnames)),
            "wikidata": wikidata[0] if wikidata else "",
        }
        PERSONS[pid]["span"] = life_span(PERSONS[pid]["birth"], PERSONS[pid]["death"])
    return PERSONS


def load_graph_keys():
    if GRAPH_JSON.exists():
        data = json.loads(GRAPH_JSON.read_text(encoding="utf-8"))
        for node in data.get("nodes", []):
            GRAPH_NODE_KEYS.add(node["key"])
            # Same (shorter) name as in the network: "James Joyce", not
            # "James Augustine Aloysius Joyce".
            label = node.get("attributes", node).get("label")
            if label and node["key"] in PERSONS:
                PERSONS[node["key"]]["name"] = label
    return GRAPH_NODE_KEYS


PLACES = {}  # populated by load_places(): id -> {name, country, uri, source}


def load_places():
    path = TEI_DIR / "listPlaces2.xml"
    if not path.exists():
        return PLACES
    root = ET.parse(str(path)).getroot()
    for place in root.findall(".//tei:place", NS):
        pid = place.get(XML_ID)
        if not pid:
            continue
        name_el = place.find("tei:placeName", NS)
        country_el = place.find(".//tei:country", NS)
        uri = source = ""
        for idno in place.findall(".//tei:idno", NS):
            sub = idno.get("subtype") or ""
            if idno.text and sub in ("wikidata", "geonames"):
                # Prefer GeoNames; Wikidata is the fallback.
                if not uri or sub == "geonames":
                    uri = idno.text.strip()
                    source = "Wikidata" if sub == "wikidata" else "GeoNames"
        PLACES[pid] = {
            "name": collapse_ws("".join(name_el.itertext())) if name_el is not None else "",
            "country": collapse_ws("".join(country_el.itertext())) if country_el is not None else "",
            "uri": uri,
            "source": source,
        }
    return PLACES


WORKS = {}  # populated by load_works(): id -> {title, authors, author_ids, …}


def load_works():
    root = ET.parse(str(TEI_DIR / "listBibl.xml")).getroot()
    for bibl in root.findall(".//tei:bibl", NS):
        wid = bibl.get(XML_ID)
        title = bibl.find("tei:title", NS)
        if not wid or title is None:
            continue
        title = collapse_ws("".join(title.itertext())).strip("“”\"")
        year = build_biblio.get_year(bibl)
        refs = " ".join(a.get("ref") or "" for a in bibl.findall("tei:author", NS)).split()
        wikidata = [
            i.text.strip() for i in bibl.findall("tei:idno", NS)
            if "wikidata" in (i.get("subtype") or "") and i.text
        ]
        WORKS[wid] = {
            "title": title,
            "sort": build_biblio.sort_key(title),
            "authors": build_biblio.format_authors(bibl),
            "author_ids": [CURATION["alias"].get(r.lstrip("#"), r.lstrip("#")) for r in refs],
            "year": fmt_year(int(year)) if year else "",
            "wikidata": wikidata[0] if wikidata else "",
        }
    return WORKS


# --- Editorial corrections ---------------------------------------------------
def settle_choices(body):
    """Keep one reading per <choice>, so that titles, passages and the search
    never print two. Errata show the correction and regularisations the original;
    the other reading stays in @tip, for the tooltip."""
    for el in body.iter("{*}choice"):
        kinds = {local(child): child for child in el}
        if "corr" in kinds:
            keep, drop = kinds["corr"], kinds["sic"]
            original = collapse_ws("".join(drop.itertext()))
            tip = f"En la revista: «{original}»" if original else "Falta en la revista"
        else:
            keep, drop = kinds["orig"], kinds["reg"]
            tip = collapse_ws("".join(drop.itertext()))
        el.remove(drop)
        el.text = keep.tail = None
        el.set("tip", tip)


CHOICE_TIP = re.compile(r'(<span class="tei-choice") data-balloon="([^"]*)" data-balloon-pos="up"')


def absorb_choice_tips(tip, inner):
    """Inside an annotated name or title there is one tooltip: the outer one."""
    tips = [esc_attr(tip)] + [m[1] for m in CHOICE_TIP.findall(inner)]
    return " · ".join(tips), CHOICE_TIP.sub(r"\1", inner)


# --- TEI -> HTML -------------------------------------------------------------
def render_children(el):
    out = []
    if el.text:
        out.append(esc(el.text))
    for child in el:
        out.append(render_node(child))
        if child.tail:
            out.append(esc(child.tail))
    return "".join(out)


def person_span(el, inner):
    ref = (el.get("ref") or "").split()
    pid = ref[0].lstrip("#") if ref else ""
    pid = CURATION["alias"].get(pid, pid)
    info = PERSONS.get(pid)
    if not (info and info.get("name")):
        # Fictional characters and other unresolved names: plain text — an
        # underline is a promise that something responds.
        return inner
    tip = info["name"]
    if info["span"]:
        tip = f"{tip} ({info['span']})"
    if INDEX.has_page(fichas.PERSON, pid):
        return entity_link(el, fichas.PERSON, pid, "ann ann-person ann-linked",
                           f"{tip} · Ver ficha", inner)
    tip, inner = absorb_choice_tips(tip, inner)
    return (
        f'<span class="ann ann-person" data-balloon="{tip}" '
        f'data-balloon-pos="up">{inner}</span>'
    )


def entity_link(el, kind, ident, classes, tip, inner):
    # Reading pages live at {baseurl}/ed/<slug>/, so ../../ resolves to the
    # site root regardless of baseurl (the body is inside {% raw %}).
    anchor = f' id="{el.get("mention")}"' if el.get("mention") else ""
    tip, inner = absorb_choice_tips(tip, inner)
    return (
        f'<a class="{classes}"{anchor} href="../../{kind}/{esc_attr(ident)}/" '
        f'data-balloon="{tip}" data-balloon-pos="up">{inner}</a>'
    )


def place_span(el, inner):
    pid = INDEX.resolve(fichas.PLACE, el.get("ref"))
    if not pid or not INDEX.has_page(fichas.PLACE, pid):
        return inner
    info = PLACES[pid]
    tip_parts = []
    if info.get("name") and collapse_ws(info["name"]) != collapse_ws(
        re.sub(r"<[^>]+>", "", inner)
    ):
        tip_parts.append(info["name"])
    if info.get("country"):
        tip_parts.append(info["country"])
    tip_parts.append("Ver ficha")
    return entity_link(el, fichas.PLACE, pid, "ann ann-place ann-linked",
                       " · ".join(tip_parts), inner)


def work_span(el, inner):
    wid = INDEX.resolve(fichas.WORK, el.get("ref"))
    inner = f'<em class="tei-title">{inner}</em>'
    if not wid:
        return inner
    work = WORKS[wid]
    title = work["title"]
    if len(title) > 70:
        title = title[:70].rsplit(" ", 1)[0] + "…"
    tip = (f"{work['authors']}. " if work["authors"] else "") + title
    if work["year"]:
        tip += f" ({work['year']})"
    return entity_link(el, fichas.WORK, wid, "ann ann-work ann-linked", f"{tip} · Ver ficha", inner)


def note_excluded(el):
    if (el.get("type") or "") in EXCLUDED_NOTE_TYPES:
        return True
    ident = el.get(XML_ID) or (el.get("target") or "").lstrip("#")
    return bool(ident) and ident in EXCLUDED_NOTE_IDS


INDEX = fichas.Mentions(PERSONS, PLACES, WORKS, CURATION, note_excluded)


# Notes render as superscript calls in the text; their content is gathered
# here (reset per article) and emitted as a "Notas" section at the end.
ARTICLE_NOTES = []

FN_LABELS = {
    "translator": "N. del T.",
    "editorial": "N. del E.",
    "historical_context": "N. del E.",
}


def register_footnote(el, backref=True):
    num = len(ARTICLE_NOTES) + 1
    content = render_flow(el)
    label = FN_LABELS.get(el.get("type") or "")
    if label:
        tag = f'<span class="fn-label">[{label}]</span> '
        if content.startswith("<p"):
            gt = content.index(">") + 1
            content = content[:gt] + tag + content[gt:]
        else:
            content = tag + content
    ARTICLE_NOTES.append({"num": num, "content": content, "backref": backref})
    if backref:
        return (
            f'<sup class="fn-ref" id="fnref-{num}">'
            f'<a href="#fn-{num}">{num}</a></sup>'
        )
    return ""


def render_note(el):
    # Editorial summaries are abstracts: they stay in place as a collapsible
    # box. Every other note becomes a numbered footnote; notes hanging
    # directly from a <div> have no inline anchor, so they are listed without
    # a marker or back-link.
    if (el.get("type") or "") == "summary":
        return (
            '<details class="ed-note ed-summary"><summary>Resumen editorial'
            f"</summary>{render_flow(el)}</details>"
        )
    parent = el.getparent()
    if parent is not None and local(parent) in ("div", "body"):
        register_footnote(el, backref=False)
        return ""
    return register_footnote(el, backref=True)


def render_notes_section():
    if not ARTICLE_NOTES:
        return ""
    items = []
    for note in ARTICLE_NOTES:
        content = note["content"]
        if note["backref"]:
            back = (
                f' <a class="fn-back" href="#fnref-{note["num"]}" '
                'aria-label="Volver al texto">&#8617;</a>'
            )
            if content.endswith("</p>"):
                content = content[:-4] + back + "</p>"
            else:
                content += back
        items.append(f'<li id="fn-{note["num"]}">{content}</li>')
    return (
        '<section class="fn-notes"><h3 class="tei-head">Notas</h3>'
        f'<ol class="fn-list">{"".join(items)}</ol></section>'
    )


QUOTE_MARKS = "“«\"‘'"


def cit_is_inline(el):
    # <q> is the TEI's inline quotation element: a <cit> built on <q> (e.g.
    # enumerations like (“…”, cap. I; “…”, cap. XII)) stays in the sentence.
    kinds = [local(c) for c in el]
    return "q" in kinds and "quote" not in kinds


def render_inline_quote(el):
    # A q/quote rendered in inline position: keep its own “…” marks, or let
    # the HTML <q> element supply marks when the text has none.
    inner = render_children(el)
    text = collapse_ws("".join(el.itertext()))
    if text[:1] in QUOTE_MARKS:
        return f'<span class="tei-q">{inner}</span>'
    return f"<q>{inner}</q>"


def render_cit_inline(el):
    parts = [esc(el.text)] if el.text else []
    for child in el:
        if local(child) in ("q", "quote"):
            parts.append(render_inline_quote(child))
        else:
            parts.append(render_node(child))
        if child.tail:
            parts.append(esc(child.tail))
    return f'<span class="tei-cit-inline">{"".join(parts)}</span>'


def render_cit(el):
    if cit_is_inline(el):
        return render_cit_inline(el)
    # A <cit> pairs a quotation with its source: one <figure> holding the
    # <blockquote> and a <figcaption> for the <bibl>, in document order
    # (a handful of cits are bibl-first intro phrases).
    parts = []
    for child in el:
        t = local(child)
        if t == "bibl":
            parts.append(
                f'<figcaption class="tei-cit-source">{render_children(child)}</figcaption>'
            )
        elif t in ("quote", "q"):
            parts.append(f"<blockquote>{render_children(child)}</blockquote>")
        else:
            parts.append(render_node(child))
    return f'<figure class="tei-cit">{"".join(parts)}</figure>'


# Elements that render as blocks and therefore cannot live inside a <p>.
# (Non-summary notes render as inline footnote calls, so they flow normally.)
BLOCK_IN_P = {"cit", "quote", "lg", "list"}
# Sentence punctuation left dangling after a displayed quote or note.
TAIL_PUNCT = re.compile(r"^[.,;:!?…)\]»”]+")


def is_block_note(child):
    return local(child) == "note" and (child.get("type") or "") == "summary"


def absorb_punct(block_html, punct):
    # Tuck trailing sentence punctuation inside the quote block (after the
    # quotation or its source caption) instead of orphaning it at the start
    # of the next paragraph.
    p = esc(punct)
    idx = max(block_html.rfind("</figcaption>"), block_html.rfind("</blockquote>"))
    if idx == -1:
        return block_html + p
    return block_html[:idx] + p + block_html[idx:]


def render_flow(el, pid=None):
    # Block quotes sit mid-sentence in the TEI, but block elements inside <p>
    # are invalid HTML (browsers close the paragraph early and the rest
    # becomes stray text). Split the flow around them, wrap inline runs in
    # real <p>, and re-attach dangling punctuation to the quote block.
    # Used for paragraphs and for footnote/summary contents alike.
    parts = []
    buf = [esc(el.text)] if el.text else []
    state = {"first_done": False}

    def flush():
        text = "".join(buf)
        del buf[:]
        if not text.strip():
            return
        attrs = ""
        if not state["first_done"] and pid:
            attrs += f' id="{esc_attr(pid)}"'
        if state["first_done"]:
            attrs += ' class="tei-p-cont"'
        state["first_done"] = True
        parts.append(f"<p{attrs}>{text}</p>")

    for child in el:
        tag = local(child)
        if tag == "note" and note_excluded(child):
            if child.tail:
                buf.append(esc(child.tail))
            continue
        # A quote right after an opening bracket is parenthetical: it must
        # stay in the sentence no matter how it was encoded.
        if tag in ("cit", "quote") and "".join(buf).rstrip()[-1:] in "([«“¿¡":
            if tag == "cit":
                buf.append(render_cit_inline(child))
            else:
                buf.append(render_inline_quote(child))
            if child.tail:
                buf.append(esc(child.tail))
            continue
        if (tag in BLOCK_IN_P and not (tag == "cit" and cit_is_inline(child))) or is_block_note(child):
            block_html = render_node(child)
            tail = child.tail or ""
            punct = ""
            stripped = tail.lstrip()
            m = TAIL_PUNCT.match(stripped)
            if m:
                punct = m.group(0)
                tail = stripped[len(punct):]
            if punct and tag == "note":
                # The summary box displaces its content: the mark belongs to
                # the surrounding sentence (or to a preceding quote block).
                if "".join(buf).strip():
                    buf.append(esc(punct))
                elif parts and max(
                    parts[-1].rfind("</figcaption>"), parts[-1].rfind("</blockquote>")
                ) != -1:
                    parts[-1] = absorb_punct(parts[-1], punct)
                else:
                    buf.append(esc(punct))
                punct = ""
            flush()
            if punct:
                block_html = absorb_punct(block_html, punct)
            parts.append(block_html)
            if tail:
                buf.append(esc(tail))
        else:
            buf.append(render_node(child))
            if child.tail:
                buf.append(esc(child.tail))
    flush()
    return "".join(parts)


def render_node(el):
    tag = local(el)
    if tag in ("lb",):
        return "<br/>"
    if tag in ("pb", "fw", "teiHeader"):
        return ""
    if tag == "note":
        return "" if note_excluded(el) else render_note(el)
    if tag == "head":
        # Footnote calls are phrasing content, so they can stay in the <h3>.
        return f'<h3 class="tei-head">{render_children(el)}</h3>'
    if tag == "cit":
        return render_cit(el)
    if tag == "p":
        return render_flow(el, el.get(XML_ID))
    inner = render_children(el)

    if tag == "persName" or (tag in ("author", "name") and el.get("ref")):
        return person_span(el, inner)
    if tag == "placeName":
        return place_span(el, inner)
    if tag == "choice":
        return (f'<span class="tei-choice" data-balloon="{esc_attr(el.get("tip"))}" '
                f'data-balloon-pos="up">{inner}</span>')
    if tag == "orgName":
        # No authority data for organizations: plain text.
        return inner
    if tag == "term":
        return f'<em class="tei-term">{inner}</em>'
    if tag == "bibl":
        return f'<span class="tei-bibl">{inner}</span>'
    if tag == "title":
        return work_span(el, inner)
    if tag == "foreign":
        return f'<em class="tei-foreign">{inner}</em>'
    if tag == "hi":
        rend = (el.get("rend") or "").lower()
        if "bold" in rend or "strong" in rend:
            return f"<strong>{inner}</strong>"
        return f"<em>{inner}</em>"
    if tag == "quote":
        return f'<blockquote class="tei-quote">{inner}</blockquote>'
    if tag in ("q", "said"):
        # Most <q> in this corpus carry their own “…” marks; the HTML <q>
        # element adds marks of its own, so only use it for bare text.
        text = collapse_ws("".join(el.itertext()))
        if text[:1] in QUOTE_MARKS:
            return f'<span class="tei-q">{inner}</span>'
        return f"<q>{inner}</q>"
    if tag == "byline":
        return f'<p class="tei-byline">{inner}</p>'
    if tag == "lg":
        return f'<div class="tei-lg">{inner}</div>'
    if tag == "l":
        return f'<span class="tei-l">{inner}</span><br/>'
    if tag == "list":
        return f'<ul class="tei-list">{inner}</ul>'
    if tag == "item":
        return f"<li>{inner}</li>"
    if tag == "note":
        return render_note(el, inner)
    if tag == "ref":
        target = el.get("target") or ""
        return f'<a href="{esc_attr(target)}">{inner}</a>'
    if tag == "div":
        dtype = el.get("type") or ""
        xmlid = el.get(XML_ID)
        classes = "tei-div" + (f" tei-{dtype}" if dtype else "")
        idattr = f' id="{esc_attr(xmlid)}"' if xmlid else ""
        return f'<div class="{classes}"{idattr}>{inner}</div>'
    # Unknown / transparent wrappers: emit children only.
    return inner


TYPE_LABELS = {
    "group": "Miscelánea",
    "editorial": "Editorial",
    "text": "Texto",
    "essay": "Ensayo",
    "poem": "Poesía",
    "letter": "Correspondencia",
    "review": "Reseñas",
}


TITLE_EXCLUDE = {"note", "bibl"}


def own_title(div):
    """Title of a piece inside an article, or an empty string."""
    head = div.find("tei:head", NS)
    return collapse_ws(head_title_text(head)) if head is not None else ""


def head_title_text(el):
    # Like itertext(), but skips note/bibl subtrees (their text is not part of
    # the title) while keeping every element's tail.
    parts = [el.text or ""]
    for child in el:
        if local(child) not in TITLE_EXCLUDE:
            parts.append(head_title_text(child))
        parts.append(child.tail or "")
    return "".join(parts)


def article_title(div):
    for child in div:
        if local(child) == "head":
            title = collapse_ws(head_title_text(child))
            title = re.sub(r"\s+([.,;:!?])", r"\1", title)
            title = re.sub(r"(?<!\.)\.$", "", title)
            return title
    dtype = div.get("type") or ""
    return TYPE_LABELS.get(dtype, "Sección")


def article_authors(div):
    # Firmas del artículo: bylines (y docAuthor) en cualquier nivel; los divs
    # de tipo grupo (misceláneas, reseñas) reúnen las firmas de sus piezas.
    names = []
    for el in div.iter():
        if local(el) in ("byline", "docAuthor"):
            text = collapse_ws("".join(el.itertext()))
            text = re.sub(r"^por\s+", "", text, flags=re.I).strip(" .,;:")
            # The index shows normalised names; the byline in the text itself
            # keeps the original spelling.
            text = CURATION["firmas"].get(text, text)
            if text and text not in names:
                names.append(text)
    if not names:
        return ""
    if len(names) > 3:
        return ", ".join(names[:3]) + " y otros"
    if len(names) > 1:
        return ", ".join(names[:-1]) + " y " + names[-1]
    return names[0]


def render_article_body(div):
    parts = []
    if div.text:
        parts.append(esc(div.text))
    skipped_title = False
    for child in div:
        if not skipped_title and local(child) == "head":
            skipped_title = True
            # The title <head> is dropped (the page layout prints the title),
            # but any footnote attached to it must survive in the notes
            # section (there is no title text to anchor a marker to).
            for sub in child:
                if local(sub) == "note" and not note_excluded(sub):
                    register_footnote(sub, backref=False)
            if child.tail:
                parts.append(esc(child.tail))
            continue
        parts.append(render_node(child))
        if child.tail:
            parts.append(esc(child.tail))
    return "".join(parts)


def yaml_quote(text):
    return "'" + (text or "").replace("'", "''") + "'"


# --- Main --------------------------------------------------------------------
def main():
    load_persons()
    print(f"Loaded {len(PERSONS)} persons from listPerson.xml")
    load_graph_keys()
    print(f"Loaded {len(GRAPH_NODE_KEYS)} node keys from sigma_graph.json")
    load_places()
    print(f"Loaded {len(PLACES)} places from listPlaces2.xml")

    load_works()
    print(f"Loaded {len(WORKS)} works from listBibl.xml")

    OUT_DIR.mkdir(exist_ok=True)
    IDX_DIR.mkdir(exist_ok=True)
    # Remove previously generated pages so the build stays in sync.
    for old in OUT_DIR.glob("*.html"):
        old.unlink()
    for old in IDX_DIR.glob("*.html"):
        old.unlink()

    # First pass: read every issue and index its mentions, so that the pages
    # know what they can link to.
    articles = []
    for issue in ISSUES:
        path = TEI_DIR / issue["file"]
        if not path.exists():
            print(f"  WARNING: {issue['file']} not found, skipping")
            continue
        body = ET.parse(str(path)).getroot().find(".//tei:body", NS)
        if body is None:
            print(f"  WARNING: no <body> in {issue['file']}")
            continue
        settle_choices(body)
        for i, div in enumerate([c for c in body if local(c) == "div"], start=1):
            article = {
                "slug": f"{issue['key']}-{i:02d}",
                "title": article_title(div),
                "authors": article_authors(div),
                "issue": issue["label"],
                "year": issue["year"],
            }
            INDEX.add_article(article, div, own_title)
            articles.append((issue, article, div))

    # Second pass: render.
    order = 0
    for issue in ISSUES:
        entries = []
        for owner, article, div in articles:
            if owner is not issue:
                continue
            order += 1
            slug, title, authors = article["slug"], article["title"], article["authors"]
            permalink = f"/ed/{slug}/"
            del ARTICLE_NOTES[:]
            body_html = render_article_body(div) + render_notes_section()
            INDEX.drop_missing_anchors(slug, body_html)

            page = (
                "---\n"
                "layout: textoporpagina\n"
                f"title: {yaml_quote(title)}\n"
                f"author: {yaml_quote(authors)}\n"
                f"permalink: {permalink}\n"
                f"issue: {yaml_quote(issue['label'])}\n"
                f"issue_num: {yaml_quote(issue['label'])}\n"
                f"issue_slug: {yaml_quote(issue['slug'])}\n"
                f"year: {issue['year']}\n"
                f"order: {order}\n"
                "type: texto\n"
                "---\n"
                "{% raw %}\n"
                f'<article class="tei-text">\n{body_html}\n</article>\n'
                "{% endraw %}\n"
            )
            (OUT_DIR / f"{slug}.html").write_text(page, encoding="utf-8")
            entries.append((title, permalink, authors))

        write_issue_index(issue, entries)
        print(f"  {issue['file']}: {len(entries)} articles")

    write_landing()
    fichas.Pages(INDEX, REPO, GRAPH_NODE_KEYS).write_all()
    print(f"Done: {order} reading pages across {len(ISSUES)} issues.")


def write_issue_index(issue, entries):
    lines = [
        "---",
        "layout: page",
        f"title: {yaml_quote('Número ' + issue['label'] + ' (' + str(issue['year']) + ')')}",
        f"permalink: /indice/{issue['slug']}/",
        "---",
        "",
        '<div class="prose" markdown="0">',
        '<p class="issue-meta">',
        f'  <a href="{{{{ site.baseurl }}}}/indice/">&larr; Todos los números</a>',
        '  &middot;',
        f'  <a href="{esc_attr(issue["ahira"])}" target="_blank" rel="noopener">'
        "Facsímil en AHIRA &nearr;</a>",
        "</p>",
        '<ol class="indice-list">',
    ]
    for title, permalink, authors in entries:
        href = "{{ site.baseurl }}" + permalink
        author_html = (
            f' <span class="indice-autor">&mdash; {esc(authors)}</span>' if authors else ""
        )
        lines.append(f'  <li><a href="{href}">{esc(title)}</a>{author_html}</li>')
    lines += ["</ol>", "</div>"]
    out = IDX_DIR / f"{issue['slug']}.html"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_landing():
    lines = [
        "---",
        "layout: page",
        "title: Edición digital",
        "permalink: /indice/",
        "type: texto",
        "---",
        "",
        '<div class="prose" markdown="0">',
        '<div class="alert alert-warning" role="alert">',
        '  <strong>Anotaciones.</strong> Para anotar esta edición, use el botón '
        '<strong>&laquo;Anotar&raquo;</strong> de la barra de navegación: seleccione el '
        "texto de su interés para resaltarlo y asociarle notas.",
        "</div>",
        "",
        "<p>Edición crítica digital de los seis números de <i>Revista SITIO</i> "
        "(Buenos Aires, 1981&ndash;1987), codificada en TEI-XML. Las personas, los lugares y "
        'las obras de cada texto llevan a su ficha; también se los puede '
        '<a href="{{ site.baseurl }}/explorar/">explorar y buscar</a> en toda la revista.</p>',
        "",
        '<div class="tapa-grid">',
    ]
    for issue in ISSUES:
        cover = "{{ site.baseurl }}/assets/imagenes/" + issue["cover"]
        lines += [
            '  <div class="tapa-card">',
            f'    <a href="{{{{ site.baseurl }}}}/indice/{issue["slug"]}/">',
            f'      <img src="{cover}" alt="Tapa de SITIO n.º {issue["label"]} '
            f'({issue["year"]})" loading="lazy">',
            f'      <h3>Número {issue["label"]} <span class="tapa-year">'
            f'({issue["year"]})</span></h3>',
            "    </a>",
            "  </div>",
        ]
    lines += ["</div>", "</div>"]
    INDICE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote índice: {INDICE.relative_to(REPO)}")


if __name__ == "__main__":
    main()
