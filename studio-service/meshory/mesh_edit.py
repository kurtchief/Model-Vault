"""Conservative binary STL editing with exact-coordinate vertex welding."""

import math
import struct
from collections import defaultdict
from pathlib import Path

from .mesh import Cancelled, process_stl

MAX_EDIT_TRIANGLES = 50_000


def normal(points):
    a, b, c = points
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
    length = math.hypot(*cross)
    if not length or not math.isfinite(length):
        raise ValueError("Edit would produce a degenerate triangle")
    return tuple(x / length for x in cross)


def edit_stl(source: Path, destination: Path, operation: str, iterations: int, strength: float, cell_size: float,
             progress, cancelled) -> dict:
    def checkpoint(value):
        if cancelled():
            raise Cancelled()
        progress(value)

    with source.open("rb") as stream:
        header = stream.read(84)
        if len(header) != 84:
            raise ValueError("Expected a binary STL")
        count = struct.unpack_from("<I", header, 80)[0]
        if not 0 < count <= MAX_EDIT_TRIANGLES or source.stat().st_size != 84 + count * 50:
            raise ValueError("Mesh editing supports up to 50,000 complete binary STL triangles")
        vertices, lookup, faces, attributes = [], {}, [], []
        edges = defaultdict(list)
        for i in range(count):
            if i % 1024 == 0:
                checkpoint(0.1 * i / count)
            record = struct.unpack("<12fH", stream.read(50))
            if not all(math.isfinite(v) for v in record[:12]):
                raise ValueError("STL contains non-finite coordinates")
            points = [tuple(record[3+3*j+k] for k in range(3)) for j in range(3)]
            normal(points)
            face = []
            for point in points:
                if point not in lookup:
                    lookup[point] = len(vertices)
                    vertices.append(point)
                face.append(lookup[point])
            faces.append(tuple(face))
            attributes.append(record[12])
            for a,b in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
                edges[tuple(sorted((a,b)))].append((a,b))

    added = 0
    removed = 0
    if operation == "smooth_stl":
        neighbors = [set() for _ in vertices]
        pinned = set()
        for (a,b), directions in edges.items():
            neighbors[a].add(b)
            neighbors[b].add(a)
            if len(directions) != 2 or directions[0] != directions[1][::-1]:
                pinned.update((a,b))
        original_normals = [normal([vertices[v] for v in face]) for face in faces]
        for iteration in range(iterations):
            checkpoint(0.1 + 0.6 * iteration / iterations)
            updated = []
            for i, point in enumerate(vertices):
                if i % 1024 == 0 and cancelled():
                    raise Cancelled()
                if i in pinned or not neighbors[i]:
                    updated.append(point)
                    continue
                average = [sum(vertices[n][axis] for n in neighbors[i]) / len(neighbors[i]) for axis in range(3)]
                updated.append(tuple(point[a] + strength * (average[a] - point[a]) for a in range(3)))
            vertices = updated
        for face, previous in zip(faces, original_normals):
            current = normal([vertices[v] for v in face])
            if sum(a*b for a,b in zip(current, previous)) <= 0:
                raise ValueError("Smoothing would invert a triangle")
    elif operation == "cluster_stl":
        if not math.isfinite(cell_size) or cell_size <= 0:
            raise ValueError("A positive clustering cell size is required")
        origin = tuple(min(p[a] for p in vertices) for a in range(3))
        groups, mapping = {}, []
        for i, point in enumerate(vertices):
            if i % 1024 == 0:
                checkpoint(0.1 + 0.25 * i / len(vertices))
            key = tuple(math.floor((point[a] - origin[a]) / cell_size) for a in range(3))
            if key not in groups:
                groups[key] = (len(groups), [])
            index, members = groups[key]
            members.append(point)
            mapping.append(index)
        clustered = [tuple(sum(p[a] for p in members) / len(members) for a in range(3))
                     for _, members in groups.values()]
        kept, kept_attributes, seen_faces = [], [], set()
        for i, face in enumerate(faces):
            if i % 1024 == 0:
                checkpoint(0.35 + 0.35 * i / len(faces))
            mapped = tuple(mapping[v] for v in face)
            key = frozenset(mapped)
            if len(key) < 3 or key in seen_faces:
                continue
            try:
                before = normal([vertices[v] for v in face])
                after = normal([clustered[v] for v in mapped])
            except ValueError:
                continue
            if sum(a*b for a,b in zip(before, after)) <= 0:
                continue
            kept.append(mapped)
            kept_attributes.append(attributes[i])
            seen_faces.add(key)
        if not kept:
            raise ValueError("Clustering removed every triangle; choose a smaller cell size")
        removed = len(faces) - len(kept)
        vertices, faces, attributes = clustered, kept, kept_attributes
    elif operation == "fill_triangle_holes":
        boundary = defaultdict(list)
        for directions in edges.values():
            if len(directions) == 1:
                a,b = directions[0]
                boundary[a].append(b)
                boundary[b].append(a)
        seen = set()
        existing = {frozenset(face) for face in faces}
        for start in boundary:
            if start in seen:
                continue
            component, stack = set(), [start]
            while stack:
                v = stack.pop()
                if v in component:
                    continue
                component.add(v)
                stack.extend(boundary[v])
            seen.update(component)
            if len(component) != 3 or any(len(boundary[v]) != 2 for v in component):
                continue
            a,b,c = sorted(component)
            directed = [edges[tuple(sorted(pair))][0] for pair in ((a,b),(b,c),(c,a))]
            if directed != [(a,b),(b,c),(c,a)] and directed != [(b,a),(c,b),(a,c)]:
                continue
            face = (a,c,b) if directed[0] == (a,b) else (a,b,c)
            if frozenset(face) in existing:
                continue
            normal([vertices[v] for v in face])
            faces.append(face)
            attributes.append(0)
            existing.add(frozenset(face))
            added += 1
    else:
        raise ValueError("Unsupported mesh edit")

    with destination.open("xb") as output:
        output.write(b"Meshory Studio".ljust(80,b"\0") + struct.pack("<I",len(faces)))
        for i, face in enumerate(faces):
            if i % 1024 == 0:
                checkpoint(0.7 + 0.2 * i / len(faces))
            points = [vertices[v] for v in face]
            output.write(struct.pack("<12fH", *normal(points), *(x for p in points for x in p), attributes[i]))
    checked = process_stl(destination, None, 1, (0,0,0), lambda p: progress(0.9 + p*0.1), cancelled)
    if checked["degenerate_triangles"]:
        raise ValueError("Edited STL contains degenerate triangles after rounding")
    return {**checked, "added_triangles": added, "removed_triangles": removed, "format": "stl"}
