"""Index of mentions of the reading edition, and the pages built from it.

`Mentions` walks the parsed articles once, before they are rendered: it numbers
every mention of a person, place or work, so the reading page can carry an
anchor for it, and keeps the passage around it. With that it writes:

- `_fichas/figura|obra|lugar/<id>.html`: one page per entity, with its passages
- `_fichas/figuras|obras|lugares.html`: the three indexes
- `assets/data/busqueda.json`: the full text, for the search box in /explorar/
- `sigma-viz/data/pasajes.json`: passages per connection, for the network

Called from build_edition.py, which owns the TEI -> HTML conversion.
"""

import html
import json
import re
import unicodedata
from collections import Counter, defaultdict

import lxml.etree as ET

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
NS = {"tei": "http://www.tei-c.org/ns/1.0"}

PERSON, PLACE, WORK = "figura", "lugar", "obra"
PLURALS = {PERSON: "figuras", PLACE: "lugares", WORK: "obras"}
TAGS = {"persName": PERSON, "author": PERSON, "name": PERSON,
        "placeName": PLACE, "title": WORK}
QUOTES = {"q", "quote"}
BLOCKS = {"p", "l", "item", "head", "note", "quote", "epigraph", "lg", "ab", "cell"}
VISIBLE_PASSAGES = 3
VISIBLE_WORKS = 6

ROLES = {
    "contributor": "Colaborador/a de SITIO",
    "reprinted": "Autor/a traducido/a o reproducido/a en SITIO",
    "cited": "Figura citada",
}


# --- Helpers -----------------------------------------------------------------
def local(el):
    return ET.QName(el).localname if isinstance(el.tag, str) else ""


def esc(text):
    return html.escape(text or "", quote=False)


def attr(text):
    return html.escape(text or "", quote=True)


def squeeze(text):
    return re.sub(r"\s+", " ", text or "").strip()


def sort_key(text):
    text = unicodedata.normalize("NFD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def yaml(text):
    return "'" + (text or "").replace("'", "''") + "'"


def count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def text_without_notes(el):
    parts = [el.text or ""]
    for child in el:
        if local(child) != "note":
            parts.append(text_without_notes(child) if local(child) else "")
            if local(child) in ("lb", "l"):
                parts.append(" ")
        parts.append(child.tail or "")
    return "".join(parts)


def passage(el):
    """The mention in its context, as HTML with the mention marked."""
    block = next((a for a in el.iterancestors() if local(a) in BLOCKS), el.getparent())
    before, after = [], []
    side = before

    def walk(node):
        nonlocal side
        if node is el:
            side = after
            return
        if node is not block and local(node) == "note":
            return
        side.append(node.text or "")
        for child in node:
            if local(child):
                walk(child)
            side.append(child.tail or "")

    walk(block)
    pre = re.sub(r"\s+", " ", "".join(before)).lstrip()
    post = re.sub(r"\s+", " ", "".join(after)).rstrip()
    mention = squeeze(text_without_notes(el))
    if len(pre) > 130:
        pre = "…" + pre[-130:].split(" ", 1)[-1]
    if len(post) > 150:
        post = post[:150].rsplit(" ", 1)[0] + "…"
    if len(mention) > 220:
        mention = mention[:220].rsplit(" ", 1)[0] + "…"
    return f"{esc(pre)}<mark>{esc(mention)}</mark>{esc(post)}"


# --- Index -------------------------------------------------------------------
class Mentions:
    """persons, places, works: {id: data}; note_excluded: the edition's filter."""

    def __init__(self, persons, places, works, curation, note_excluded):
        self.entities = {PERSON: persons, PLACE: places, WORK: works}
        self.alias = curation["alias"]
        self.reprinted = set(curation["autores_reproducidos"])
        self.note_excluded = note_excluded
        self.found = defaultdict(list)    # (kind, id) -> mentions
        self.signed = defaultdict(list)   # person -> [(article, title)]
        self.paragraphs = []              # [article order, anchor, text]
        self.articles = []

    def ids(self, value):
        tokens = [t.lstrip("#") for t in (value or "").split()]
        return [self.alias.get(t, t) for t in tokens]

    def resolve(self, kind, value):
        """First known id in a @ref, or None."""
        return next((i for i in self.ids(value) if i in self.entities[kind]), None)

    def has_page(self, kind, ident):
        return (kind, ident) in self.found or (kind == PERSON and ident in self.signed)

    def signers(self, el):
        """Who writes the passage: the signers of the closest signed <div>."""
        for div in el.iterancestors("{*}div"):
            refs = [
                i for byline in div.findall("tei:byline", NS) for p in byline.iter()
                if local(p) in ("persName", "docAuthor") for i in self.ids(p.get("ref"))
            ]
            if refs:
                return list(dict.fromkeys(refs))
        return []

    def add_article(self, article, div, title_of):
        """Number the mentions of an article. article: dict with slug, title…"""
        order = len(self.articles)
        self.articles.append(article)

        for byline in div.iterfind(".//tei:byline", NS):
            title = title_of(byline.getparent()) or article["title"]
            for p in byline.iter():
                for i in self.ids(p.get("ref")) if local(p) else ():
                    entry = (article, title)
                    if i in self.entities[PERSON] and entry not in self.signed[i]:
                        self.signed[i].append(entry)

        excluded = {n for n in div.iter("{*}note") if self.note_excluded(n)}
        paragraphs = mentions = 0
        for el in div.iter():
            tag = local(el)
            if not tag or any(a in excluded for a in (el, *el.iterancestors())):
                continue
            if tag == "p":
                paragraphs += 1
                if not el.get(XML_ID):
                    el.set(XML_ID, f"p-{paragraphs}")
            if tag in ("p", "head", "lg") and not any(
                local(a) in ("p", "lg") for a in el.iterancestors()
            ):
                text = squeeze(text_without_notes(el))
                if text:
                    self.paragraphs.append(
                        [order, el.get(XML_ID) if tag == "p" else "", text])
            elif tag == "note":
                text = squeeze("".join(el.itertext()))
                near = next((a.get(XML_ID) for a in el.iterancestors("{*}p")), "")
                self.paragraphs.append([order, near or "", text])

            kind = WORK if tag in QUOTES and el.get("source") else TAGS.get(tag)
            if not kind or any(local(a) == "byline" for a in el.iterancestors()):
                continue
            value = el.get("source") if tag in QUOTES else el.get("ref")
            ident = self.resolve(kind, value)
            if not ident:
                continue
            paragraph = next((a.get(XML_ID) for a in el.iterancestors("{*}p")), None)
            if tag in QUOTES:
                anchor = paragraph or ""
            else:
                mentions += 1
                anchor = f"m-{mentions}"
                el.set("mention", anchor)
            self.found[kind, ident].append({
                "article": article,
                "anchor": anchor,
                "html": passage(el),
                "by": [s for s in self.signers(el) if s != ident],
                "place": (article["slug"], paragraph or anchor),
            })

    def drop_missing_anchors(self, slug, rendered):
        """Mentions in the article title are not in the body: link to the top."""
        present = set(re.findall(r'\bid="([^"]+)"', rendered))
        for mentions in self.found.values():
            for m in mentions:
                if m["article"]["slug"] == slug and m["anchor"] not in present:
                    m["anchor"] = ""
        order = next(i for i, a in enumerate(self.articles) if a["slug"] == slug)
        for p in self.paragraphs:
            if p[0] == order and p[1] not in present:
                p[1] = ""


# --- Pages -------------------------------------------------------------------
class Pages:
    def __init__(self, mentions, repo, graph_keys):
        self.m = mentions
        self.repo = repo
        self.graph_keys = graph_keys
        self.out = repo / "_fichas"
        self.written = set()
        self.persons = mentions.entities[PERSON]
        self.works = mentions.entities[WORK]
        self.places = mentions.entities[PLACE]

    # Everything is wrapped in {% raw %}: links are relative to the page.
    def write(self, path, title, permalink, body, subtitle="", section="", excerpt=""):
        target = self.out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "---\nlayout: ficha\n"
            f"title: {yaml(title)}\n"
            f"subtitle: {yaml(subtitle)}\n"
            f"section: {yaml(section)}\n"
            f"excerpt: {yaml(excerpt)}\n"
            f"permalink: {permalink}\n---\n"
            f"{{% raw %}}\n{body}\n{{% endraw %}}\n",
            encoding="utf-8",
        )
        self.written.add(target)

    def name(self, pid):
        return self.persons.get(pid, {}).get("name") or pid

    def issue(self, article):
        return f"N.º {article['issue']} ({article['year']})"

    def passages(self, mentions):
        groups = defaultdict(list)
        for m in mentions:
            groups[m["article"]["slug"], tuple(m["by"])].append(m)
        citing = Counter(s for m in mentions for s in m["by"])

        parts = [f'<h2 id="pasajes">{count(len(mentions), "pasaje", "pasajes")} en la revista</h2>']
        if len(citing) > 1:
            options = "".join(
                f'<option value="{attr(s)}">Citado por {esc(self.name(s))} ({n})</option>'
                for s, n in citing.most_common()
            )
            parts.append(
                '<p><select class="ficha-filtro" id="ficha-quien" aria-label="Filtrar por quien cita">'
                f'<option value="">Todos los textos</option>{options}</select></p>'
            )
        for (slug, by), group in groups.items():
            article = group[0]["article"]
            url = f"../../ed/{slug}/"
            items = [
                f'<p><a href="{url}{"#" + m["anchor"] if m["anchor"] else ""}">{m["html"]}</a></p>'
                for m in group
            ]
            signers = ", ".join(self.name(s) for s in by)
            parts.append(
                f'<section class="pasajes" data-by="{attr(" ".join(by))}">'
                f'<h3><a href="{url}">{esc(article["title"])}</a> <span>&middot; '
                f'{esc(signers) + " &middot; " if signers else ""}{self.issue(article)}'
                f" &middot; {len(group)}</span></h3>"
                + self.folded(items, VISIBLE_PASSAGES, "pasajes")
                + "</section>"
            )
        return "".join(parts)

    @staticmethod
    def folded(items, visible, noun):
        rest = items[visible:]
        shown = "".join(items[:visible])
        if not rest:
            return shown
        return f"{shown}<details><summary>Ver {len(rest)} {noun} más</summary>{''.join(rest)}</details>"

    @staticmethod
    def button(url, text, external=False):
        extra = ' target="_blank" rel="noopener"' if external else ""
        return f'<a class="ficha-boton" href="{attr(url)}"{extra}>{text}</a>'

    def role(self, pid):
        if pid not in self.m.signed:
            return ROLES["cited"]
        return ROLES["reprinted" if pid in self.m.reprinted else "contributor"]

    def person_pages(self):
        together = defaultdict(set)
        for (kind, ident), mentions in self.m.found.items():
            if kind == PERSON:
                for m in mentions:
                    together[m["place"]].add(ident)
        works_of = defaultdict(list)
        for wid, work in self.works.items():
            for author in work["author_ids"]:
                if (WORK, wid) in self.m.found:
                    works_of[author].append(wid)

        ids = sorted({i for k, i in self.m.found if k == PERSON} | set(self.m.signed))
        for pid in ids:
            info = self.persons[pid]
            mentions = self.m.found.get((PERSON, pid), [])
            body = []
            if pid in self.graph_keys:
                body.append(self.button(f"../../sigma-viz/?node={pid}", "Ver en la red de citas"))
            if info["wikidata"]:
                body.append(self.button(info["wikidata"], "Wikidata", external=True))
            if pid in self.m.signed:
                body.append("<h2>Textos en la revista</h2>" + "".join(
                    f'<div class="ficha-fila"><a href="../../ed/{a["slug"]}/">{esc(title)}</a>'
                    f"<b>{self.issue(a)}</b></div>" for a, title in self.m.signed[pid]))
            works = sorted(works_of[pid], key=lambda w: (-len(self.m.found[WORK, w]), w))
            if works:
                body.append("<h2>Obras citadas</h2>" + self.folded([
                    f'<div class="ficha-fila"><a href="../../obra/{w}/"><em>{esc(self.works[w]["title"])}</em></a>'
                    f'<span>{self.works[w]["year"]}</span>'
                    f'<b>{count(len(self.m.found[WORK, w]), "mención", "menciones")}</b></div>'
                    for w in works], VISIBLE_WORKS, "obras"))
            company = Counter(
                other for place in {m["place"] for m in mentions}
                for other in together[place] if other != pid)
            if company:
                closest = sorted(company.items(), key=lambda c: (-c[1], c[0]))[:12]
                body.append(
                    '<h2>Aparece en los mismos párrafos que</h2><div class="ficha-chips">'
                    + "".join(f'<a href="../{o}/">{esc(self.name(o))} <b>{n}</b></a>' for o, n in closest)
                    + "</div>")
            if mentions:
                body.append(self.passages(mentions))
            subtitle = " · ".join(x for x in (info["span"], self.role(pid)) if x)
            self.write(f"figura/{pid}.html", info["name"], f"/figura/{pid}/", "".join(body),
                       esc(subtitle), PERSON,
                       f"{info['name']} en Revista SITIO: {count(len(mentions), 'pasaje', 'pasajes')}.")
        return ids

    def work_pages(self):
        ids = [w for w in self.works if (WORK, w) in self.m.found]
        for wid in ids:
            work = self.works[wid]
            linked = [a for a in work["author_ids"] if a in self.persons]
            authors = ", ".join(
                f'<a href="../../figura/{a}/">{esc(self.name(a))}</a>'
                if self.m.has_page(PERSON, a) else esc(self.name(a)) for a in linked
            ) or esc(work["authors"])
            body = self.button(work["wikidata"], "Wikidata", True) if work["wikidata"] else ""
            self.write(f"obra/{wid}.html", work["title"], f"/obra/{wid}/",
                       body + self.passages(self.m.found[WORK, wid]),
                       " · ".join(x for x in (authors, work["year"]) if x), WORK,
                       f"{work['title']}: menciones en Revista SITIO.")
        return ids

    def place_pages(self):
        ids = [p for p in self.places if (PLACE, p) in self.m.found]
        for pid in ids:
            info = self.places[pid]
            name = info["name"] or pid
            body = self.button(info["uri"], info["source"], True) if info["uri"] else ""
            self.write(f"lugar/{pid}.html", name, f"/lugar/{pid}/",
                       body + self.passages(self.m.found[PLACE, pid]),
                       esc(info["country"]), PLACE, f"{name}: menciones en Revista SITIO.")
        return ids

    def index(self, kind, title, rows, subtitle):
        rows.sort(key=lambda r: r[0])
        parts = [
            '<p><input class="ficha-filtro" id="indice-filtro" type="search" placeholder="Filtrar…" '
            'aria-label="Filtrar el índice" autocomplete="off"> <label class="indice-orden">'
            '<input type="checkbox" id="indice-orden"> Ordenar por menciones</label></p>'
            '<div id="indice-lista">'
        ]
        current = None
        for key, row, n in rows:
            letter = key[:1].upper() if key[:1].isalpha() else "#"
            if letter != current:
                current = letter
                parts.append(f'<div class="indice-letra">{letter}</div>')
            parts.append(f'<div class="ficha-fila" data-n="{n}">{row}'
                         f'<b>{count(n, "mención", "menciones")}</b></div>')
        parts.append("</div>")
        slug = PLURALS[kind]
        self.write(f"{slug}.html", title, f"/{slug}/", "".join(parts), subtitle, "", subtitle)

    def write_all(self):
        persons, works, places = self.person_pages(), self.work_pages(), self.place_pages()

        def inverted(pid):
            name, surname = self.name(pid), self.persons[pid]["surname"]
            # "Portolés Buñuel" is shown as "Luis Buñuel": try shorter endings.
            while surname:
                if name.endswith(" " + surname):
                    return f"{surname}, {name[:-len(surname)].strip()}"
                surname = surname.partition(" ")[2]
            return name

        self.index(PERSON, "Figuras", [
            (sort_key(inverted(p)),
             f'<a href="../figura/{p}/">{esc(inverted(p))}</a><span>{self.persons[p]["span"]}</span>',
             len(self.m.found.get((PERSON, p), []))) for p in persons
        ], f"{len(persons)} personas que escriben en la revista o son mencionadas en ella.")
        rows = []
        for w in works:
            work = self.works[w]
            who = ", ".join(self.name(a) for a in work["author_ids"] if a in self.persons) or work["authors"]
            detail = " · ".join(x for x in (esc(who), work["year"]) if x)
            rows.append((work["sort"], f'<a href="../obra/{w}/"><em>{esc(work["title"])}</em></a>'
                         f"<span>{detail}</span>", len(self.m.found[WORK, w])))
        self.index(WORK, "Obras", rows, f"{len(works)} obras citadas o mencionadas en la revista.")
        self.index(PLACE, "Lugares", [
            (sort_key(self.places[p]["name"] or p),
             f'<a href="../lugar/{p}/">{esc(self.places[p]["name"] or p)}</a>'
             f'<span>{esc(self.places[p]["country"])}</span>',
             len(self.m.found[PLACE, p])) for p in places
        ], f"{len(places)} lugares mencionados en la revista.")

        # Remove the pages of entities that are no longer mentioned.
        for old in self.out.rglob("*.html"):
            if old not in self.written:
                old.unlink()

        search = {
            "textos": [[a["slug"], a["title"], a["authors"], self.issue(a)] for a in self.m.articles],
            "parrafos": self.m.paragraphs,
            "fichas": [[f"figura/{p}/", self.name(p), "figura"] for p in persons]
            + [[f"obra/{w}/", self.works[w]["title"], "obra"] for w in works]
            + [[f"lugar/{p}/", self.places[p]["name"] or p, "lugar"] for p in places],
        }
        self.dump(self.repo / "assets" / "data" / "busqueda.json", search)

        links = {"fichas": {p: len(self.m.found.get((PERSON, p), [])) for p in persons}, "pasajes": {}}
        for p in persons:
            citing = Counter(s for m in self.m.found.get((PERSON, p), []) for s in m["by"])
            if citing:
                links["pasajes"][p] = dict(citing)
        self.dump(self.repo / "sigma-viz" / "data" / "pasajes.json", links)
        print(f"Fichas: {len(persons)} figuras, {len(works)} obras, {len(places)} lugares")

    @staticmethod
    def dump(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
