"""Partition authored faces into ordinary CE visibility clusters and small cull batches."""
import math
from collections import defaultdict

GRID = 4


def cluster_index(x, y, half=4000):
    def cell(v):
        return max(0, min(GRID - 1, math.floor((v + half) * GRID / (2 * half))))
    return cell(y) * GRID + cell(x)


def partition(faces, half=4000):
    triangles = [tri for material in faces.values() for tri in material]
    if len(triangles) > 131072:
        raise ValueError('Island exceeds the engine surface bit vector')
    materials = []
    for index, material in enumerate(faces.values()):
        if len(material) * 3 > 65535:
            raise ValueError('A material exceeds its 16-bit vertex indices')
        materials.extend([index] * len(material))
    assigned = [[] for _ in range(GRID * GRID)]
    for index, tri in enumerate(triangles):
        xs, ys = zip(*[(p[0], p[1]) for p in tri])
        first = cluster_index(min(xs) - 1e-5, min(ys) - 1e-5, half)
        last = cluster_index(max(xs) + 1e-5, max(ys) + 1e-5, half)
        for row in range(first // GRID, last // GRID + 1):
            for column in range(first % GRID, last % GRID + 1):
                assigned[row * GRID + column].append(index)
    cells, cell_faces, groups, clusters = [], [], [], []
    for ids in assigned:
        first_cell, first_group = len(cells), len(groups)
        spatial = defaultdict(list)
        by_material = defaultdict(list)
        for index in ids:
            tri = triangles[index]
            center = tuple(math.floor(sum(p[k] for p in tri) / 72) for k in (0, 1))
            spatial[center].append(index)
            by_material[materials[index]].append(index)
        for batch in spatial.values():
            for start in range(0, len(batch), 128):
                selected = batch[start:start + 128]
                points = [p for index in selected for p in triangles[index]]
                bounds = tuple(v for axis in range(3) for v in
                               (min(p[axis] for p in points), max(p[axis] for p in points)))
                cells.append((bounds, len(selected)))
                cell_faces.extend(selected)
        for material, selected in by_material.items():
            groups.extend([0, material, len(selected), *selected])
        count = len(groups) - first_group
        if count > 32768:
            raise ValueError(f'Visibility cluster exceeds 32768 references: {count}')
        clusters.append((first_cell, len(cells) - first_cell, first_group, count))
    return clusters, cells, cell_faces, groups
