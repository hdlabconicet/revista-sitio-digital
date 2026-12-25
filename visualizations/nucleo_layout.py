"""Node sizes and the "núcleo" layout of the citation network.

The editors of the journal sit in the middle and the other published authors on
a ring, each surrounded by the figures only they cite; the figures shared by
several authors settle in between.
"""

import math
from collections import defaultdict

import numpy as np

SPACING = 8.6
GOLDEN_ANGLE = math.pi * (3 - math.sqrt(5))
INNER = (300, 165)   # half-axes of the space taken by the editors
OUTER = (700, 385)   # half-axes of the ring


def node_size(in_degree, out_degree, is_contributor):
    cited = 1.3 + 1.95 * math.sqrt(max(in_degree, 1))
    if is_contributor or out_degree >= 5:
        return round(max(cited, 5 + math.sqrt(out_degree)), 2)
    return round(cited, 2)


def compute_nucleo(nodes, edges, sizes, groups, centre, authors):
    """Return {node: (x, y)}.

    nodes: ordered node ids; edges: (source, target) pairs; sizes: {node: radius};
    groups: {node: community}; centre: {editor: (x, y)} in units of INNER;
    authors: nodes that cite someone. The result does not depend on chance.
    """
    neighbors = defaultdict(set)
    for s, t in edges:
        neighbors[s].add(t)
        neighbors[t].add(s)

    # Leaves: figures with a single connection, packed around their owner.
    owned = defaultdict(list)
    for k in nodes:
        if len(neighbors[k]) == 1:
            owner = next(iter(neighbors[k]))
            if len(neighbors[owner]) > 1:
                owned[owner].append(k)
    leaves = {k for group in owned.values() for k in group}
    main = [k for k in nodes if k not in leaves]
    index = {k: i for i, k in enumerate(main)}
    count = len(main)

    def core(k):
        return ((sizes[k] + 5) / SPACING) ** 2

    radius = np.array([
        SPACING * math.sqrt(len(owned[k]) + core(k)) + 3 if owned[k] else sizes[k]
        for k in main
    ])
    links = np.array([
        (index[s], index[t]) for s, t in edges
        if s in index and t in index and s != t
    ])
    degree = np.bincount(links.ravel(), minlength=count)

    def simulate(pos, pinned, steps=600, aspect=1.6, gravity=.006,
                 repulsion=2600., spring=.05, pad=9):
        pos = pos.copy()
        for step in range(steps):
            delta = pos[:, None] - pos[None]
            dist = np.sqrt((delta ** 2).sum(-1)) + 1e-6
            force = (
                delta / dist[..., None]
                * (repulsion * (1 + radius[None] / 25) / dist ** 1.5)[..., None]
                * (dist < 500)[..., None]
            ).sum(1) * .05
            v = pos[links[:, 1]] - pos[links[:, 0]]
            length = np.sqrt((v ** 2).sum(-1)) + 1e-6
            rest = radius[links[:, 0]] + radius[links[:, 1]] + 30
            weight = spring / np.minimum(degree[links[:, 0]], degree[links[:, 1]]) ** .6
            pull = (v / length[:, None]) * ((length - rest) * weight)[:, None]
            np.add.at(force, links[:, 0], pull)
            np.add.at(force, links[:, 1], -pull)
            force -= pos * np.array([gravity, gravity * aspect])
            norm = np.sqrt((force ** 2).sum(-1))
            force *= np.minimum(1, 14 / (norm + 1e-9))[:, None]
            pos += force * (1 - step / steps)
            # Push overlapping discs apart; the bigger one moves less.
            for _ in range(2 if step < steps - 60 else 8):
                delta = pos[:, None] - pos[None]
                dist = np.sqrt((delta ** 2).sum(-1)) + 1e-6
                overlap = radius[:, None] + radius[None] + pad - dist
                np.fill_diagonal(overlap, 0)
                overlap = np.maximum(overlap, 0)
                mass = radius ** 2
                share = mass[None] / (mass[:, None] + mass[None])
                pos += (delta / dist[..., None] * (overlap * share)[..., None]).sum(1) * .7
                pos[pinned[0]] = pinned[1]
        return pos

    # The editors go in the middle, at hand-picked places.
    pins = {index[k]: (INNER[0] * x, INNER[1] * y) for k, (x, y) in centre.items()}

    # Every other author goes on the ring, facing the editors they share most
    # figures with.
    def facing(k):
        x = y = 0
        for editor, (ex, ey) in centre.items():
            shared = len(neighbors[k] & neighbors[editor]) / math.sqrt(len(neighbors[editor]))
            x += shared * ex
            y += shared * ey
        return math.atan2(y, x) % (2 * math.pi)

    ring = [index[k] for k in authors if k in index and k not in centre]
    wanted = {i: facing(main[i]) for i in ring}
    ring.sort(key=lambda i: (wanted[i], main[i]))
    rx, ry = OUTER
    theta = np.linspace(0, 2 * math.pi, 4001)
    curve = np.c_[rx * np.cos(theta), ry * np.sin(theta)]
    arc = np.r_[0, np.cumsum(np.sqrt((np.diff(curve, axis=0) ** 2).sum(1)))]
    total = arc[-1]
    gap = (total - sum(2 * radius[i] for i in ring)) / len(ring)
    best = None
    for turn in np.linspace(0, 1, 120, endpoint=False):
        cursor = turn * total
        angles = {}
        for i in ring:
            cursor += radius[i] + gap / 2
            angles[i] = np.interp(cursor % total, arc, theta)
            cursor += radius[i] + gap / 2
        cost = sum(1 - math.cos(angles[i] - wanted[i]) for i in ring)
        if best is None or cost < best[0]:
            best = (cost, angles)
    for i, angle in best[1].items():
        pins[i] = (rx * math.cos(angle), ry * math.sin(angle))

    # The shared figures start between the authors who cite them and settle.
    start = np.array([
        np.mean([pins[index[n]] for n in sorted(neighbors[k])
                 if n in index and index[n] in pins] or [(0, 0)], axis=0)
        for k in main
    ]) * .8
    start += np.random.default_rng(1).normal(0, 12, start.shape)
    ids = list(pins)
    for i in ids:
        start[i] = pins[i]
    final = simulate(start, pinned=(ids, np.array([pins[i] for i in ids])))

    positions = {}
    for i, k in enumerate(main):
        positions[k] = final[i]
        phase = sum(map(ord, k)) % 63 / 10
        for j, leaf in enumerate(sorted(owned[k], key=lambda z: groups[z])):
            r = SPACING * math.sqrt(j + core(k) + .5)
            a = phase + j * GOLDEN_ANGLE
            positions[leaf] = final[i] + np.array([r * math.cos(a), r * math.sin(a)])
    return {k: (round(float(x), 1), round(float(y), 1)) for k, (x, y) in positions.items()}
