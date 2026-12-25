"""Export enriched network to Sigma.js JSON format with the "núcleo" layout.

Reads the GEXF from the integrated analysis, adds community assignments
and issue presence data, computes layout, and writes sigma_graph.json.

Usage:
    python -m visualizations.export_sigma
"""

import json
import networkx as nx
from datetime import datetime

from .config import (
    ISSUE_FILES, OUTPUT_DIR, HISTORICAL_PERIODS, NETWORK_COLORS,
    NETWORK_COMMUNITY_ORDER, NETWORK_PERIOD_RAMP, NETWORK_REGIONS, NETWORK_UNKNOWN,
)
from .curation import ALIASES, EDITORS, person_role
from .nucleo_layout import compute_nucleo, node_size
from .tei_parser import (
    byline_person_ids, extract_citations, get_root, load_person_data,
)


def load_enriched_graph():
    """Load the full-corpus enriched network GEXF."""
    gexf_path = OUTPUT_DIR / "full_corpus" / "integrated" / "enriched_network.gexf"
    G = nx.read_gexf(str(gexf_path))
    print(f"  Loaded GEXF: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    return G


def load_community_assignments():
    """Load community assignments from network analysis."""
    communities_path = OUTPUT_DIR / "full_corpus" / "network" / "communities.json"
    with open(communities_path, 'r', encoding='utf-8') as f:
        communities = json.load(f)

    node_community = {}
    for comm in communities:
        cid = comm['community_id']
        for member in comm['members']:
            node_community[member['id']] = cid
    return node_community


def compute_issue_presence():
    """Determine which issues each person appears in, and who signs texts."""
    node_issues = {}
    signers = set()
    for issue_id, filename in ISSUE_FILES.items():
        root = get_root(filename)
        data = extract_citations(root, issue_id)
        signers |= byline_person_ids(root)
        all_ids = data['cited_person_ids'] | data['author_ids']
        for pid in all_ids:
            if pid not in node_issues:
                node_issues[pid] = []
            node_issues[pid].append(issue_id)
    return node_issues, signers


def blend(a, b, t):
    """Mix two #rrggbb colours."""
    pairs = ((int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5))
    return '#' + ''.join(f'{round(x + (y - x) * t):02x}' for x, y in pairs)


def build_palettes():
    """Colours for each community, region and historical period."""
    community = dict(zip(NETWORK_COMMUNITY_ORDER, NETWORK_COLORS))
    region = dict(zip(NETWORK_REGIONS, NETWORK_COLORS))
    start, middle, end = NETWORK_PERIOD_RAMP
    period = {}
    for i, (_, _, name) in enumerate(HISTORICAL_PERIODS):
        t = i / (len(HISTORICAL_PERIODS) - 1) * 2
        period[name] = blend(start, middle, t) if t <= 1 else blend(middle, end, t - 1)
    return community, region, period


def export_sigma_json(output_path):
    """Main export function: GEXF -> sigma_graph.json."""
    print("Exporting Sigma.js graph data...")

    G = load_enriched_graph()
    communities = load_community_assignments()
    issue_presence, signers = compute_issue_presence()
    persons = load_person_data()
    roles = {n: person_role(n, signers) for n in G}
    sizes = {
        n: node_size(G.in_degree(n), G.out_degree(n), roles[n] == 'contributor')
        for n in G
    }
    print("  Computing layout...")
    positions = compute_nucleo(
        list(G), list(G.edges()), sizes,
        {n: communities.get(n, 0) for n in G},
        EDITORS, [n for n in G if G.out_degree(n)],
    )
    community_colors, region_colors, period_colors = build_palettes()

    nodes = []
    for node_id in G.nodes():
        data = G.nodes[node_id]
        pos = positions[node_id]
        comm = communities.get(node_id, 0)
        issues = issue_presence.get(node_id, [])

        region = data.get('region', 'Other/Unknown')
        period = data.get('period', 'Unknown')

        birth_year = data.get('birth_year', '')
        if birth_year:
            try:
                birth_year = int(float(birth_year))
            except (ValueError, TypeError):
                birth_year = ''

        nodes.append({
            'key': node_id,
            'attributes': {
                'label': data.get('label', node_id),
                'x': pos[0],
                'y': pos[1],
                'size': sizes[node_id],
                'role': roles[node_id],
                'country': data.get('country', 'Unknown'),
                'region': region,
                'period': period,
                'birth_year': birth_year,
                'wikidata': persons.get(node_id, {}).get('wikidata') or '',
                'community': comm,
                'issues': issues,
                'in_degree': G.in_degree(node_id),
                'out_degree': G.out_degree(node_id),
                'color_community': community_colors.get(comm, NETWORK_UNKNOWN),
                'color_region': region_colors.get(region, NETWORK_UNKNOWN),
                'color_period': period_colors.get(period, NETWORK_UNKNOWN),
            }
        })

    edges = []
    for i, (source, target, data) in enumerate(G.edges(data=True)):
        edges.append({
            'key': f'e_{i}',
            'source': source,
            'target': target,
            'attributes': {
                'weight': data.get('weight', 1),
            }
        })

    sigma_data = {
        'nodes': nodes,
        'edges': edges,
        'metadata': {
            'total_nodes': len(nodes),
            'total_edges': len(edges),
            'num_communities': max(communities.values()) + 1 if communities else 0,
            'contributors': sum(r == 'contributor' for r in roles.values()),
            'reprinted': sum(r == 'reprinted' for r in roles.values()),
            'signers': len(signers),
            'aliases': ALIASES,
            'issues': list(ISSUE_FILES.keys()),
            'generated': datetime.now().isoformat(),
        }
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(sigma_data, f, ensure_ascii=False, separators=(',', ':'))

    size_kb = output_path.stat().st_size / 1024
    print(f"  Exported: {output_path} ({size_kb:.0f} KB)")
    print(f"  {len(nodes)} nodes, {len(edges)} edges")


if __name__ == "__main__":
    from .config import PROJECT_ROOT
    output = PROJECT_ROOT / "sigma-viz" / "data" / "sigma_graph.json"
    export_sigma_json(output)
