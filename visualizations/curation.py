"""Presentation-level corrections shared by the pipeline (TEI/curaduria.json).

The TEI sources are never modified: display names, merged duplicates, dates
and contributor roles are applied when the data is generated.
"""

import json

from .config import PROJECT_ROOT, TEI_DIR

CURATION = json.loads((TEI_DIR / "curaduria.json").read_text(encoding="utf-8"))
NAMES = CURATION["nombres"]
ALIASES = CURATION["alias"]
DATES = CURATION["fechas"]
EDITORS = CURATION["direccion"]  # place of each editor in the middle of the network
REPRODUCED = set(CURATION["autores_reproducidos"])

PUBLISHED_GRAPH = PROJECT_ROOT / "sigma-viz" / "data" / "sigma_graph.json"


def person_role(pid, byline_ids):
    """'contributor' wrote for SITIO; 'reprinted' was translated or reproduced."""
    if pid not in byline_ids:
        return "cited"
    return "reprinted" if pid in REPRODUCED else "contributor"


def load_published_nodes():
    """Nodes of the graph currently published: {key: attributes}."""
    if not PUBLISHED_GRAPH.exists():
        return {}
    data = json.loads(PUBLISHED_GRAPH.read_text(encoding="utf-8"))
    return {n["key"]: n["attributes"] for n in data["nodes"]}


def keep_community_numbers(communities):
    """Order communities so each keeps the number it has in the published graph.

    Louvain numbers its communities arbitrarily; matching them by overlap keeps
    "Comunidad 5" meaning the same thing after regenerating.
    """
    published = {k: a.get("community") for k, a in load_published_nodes().items()}
    n = len(communities)
    overlaps = []
    for i, members in enumerate(communities):
        counts = {}
        for m in members:
            old = published.get(m)
            if old is not None and old < n:
                counts[old] = counts.get(old, 0) + 1
        overlaps += [(c, old, i) for old, c in counts.items()]
    slots = [None] * n
    placed = set()
    for _, old, i in sorted(overlaps, key=lambda t: (-t[0], t[1], t[2])):
        if slots[old] is None and i not in placed:
            slots[old] = communities[i]
            placed.add(i)
    rest = iter([c for i, c in enumerate(communities) if i not in placed])
    return [s if s is not None else next(rest) for s in slots]
