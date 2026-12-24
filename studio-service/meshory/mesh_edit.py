"""Conservative binary STL editing with exact-coordinate vertex welding."""

import math
import shutil
import struct
import tempfile
from collections import defaultdict
from pathlib import Path

from .mesh import Cancelled, process_stl

MAX_EDIT_TRIANGLES = 50_000
MAX_HOLE_VERTICES = 256
MAX_SIMPLIFY_ITERATIONS = 18


def simplify_stl(source: Path, destination: Path, target_triangles: int, progress, cancelled) -> dict:
    """Find a bounded vertex-clustering result at or below a requested face count."""
    checked = process_stl(source, None, 1, (0, 0, 0), lambda _: None, cancelled)
    original_count = checked["triangles"]
    if not 1 <= target_triangles < original_count:
        raise ValueError("Target triangle count must be lower than the source and at least one")
    vertices = []
    with source.open("rb") as stream:
        stream.seek(84)
        for index in range(original_count):
            if index % 1024 == 0 and cancelled():
                raise Cancelled()
            record = struct.unpack("<12fH", stream.read(50))
            vertices.extend((tuple(record[3:6]), tuple(record[6:9]), tuple(record[9:12])))
    bounds = [max(point[axis] for point in vertices) - min(point[axis] for point in vertices)
              for axis in range(3)]
    diagonal = math.sqrt(math.fsum(value * value for value in bounds))
    if not math.isfinite(diagonal) or diagonal <= 0:
        raise ValueError("Cannot simplify a zero-size mesh")

    low = max(diagonal * 1e-9, 1e-9)
    high = diagonal
    best = None
    with tempfile.TemporaryDirectory(prefix="meshory-simplify-", dir=destination.parent) as work:
        workdir = Path(work)
        for attempt in range(MAX_SIMPLIFY_ITERATIONS):
            if cancelled():
                raise Cancelled()
            cell_size = (low + high) / 2
            candidate = workdir / f"candidate-{attempt}.stl"
            try:
                result = edit_stl(source, candidate, "cluster_stl", 1, 0.25, cell_size,
                                  lambda value: None, cancelled)
            except ValueError:
                candidate.unlink(missing_ok=True)
                high = cell_size
                progress(0.1 + 0.55 * (attempt + 1) / MAX_SIMPLIFY_ITERATIONS)
                continue
            if result["triangles"] <= target_triangles:
                if best is not None:
                    best[0].unlink(missing_ok=True)
                best = (candidate, result)
                high = cell_size
            else:
                candidate.unlink(missing_ok=True)
                low = cell_size
            progress(0.1 + 0.55 * (attempt + 1) / MAX_SIMPLIFY_ITERATIONS)
        if best is None:
            raise ValueError("Safe clustering could not reach the requested triangle count")
        if cancelled():
            raise Cancelled()
        shutil.copyfile(best[0], destination)
        result = dict(best[1])
    result["target_triangles"] = target_triangles
    result["source_triangles"] = original_count
    result["format"] = "stl"
    progress(1.0)
    return result


def _cross2(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_touch(a, b, c, d, epsilon):
    values = (_cross2(a, b, c), _cross2(a, b, d), _cross2(c, d, a), _cross2(c, d, b))
    if values[0] * values[1] < -epsilon * epsilon and values[2] * values[3] < -epsilon * epsilon:
        return True

    def on_segment(p, q, r, turn):
        return abs(turn) <= epsilon and min(p[0], q[0]) - epsilon <= r[0] <= max(p[0], q[0]) + epsilon \
            and min(p[1], q[1]) - epsilon <= r[1] <= max(p[1], q[1]) + epsilon

    return (on_segment(a, b, c, values[0]) or on_segment(a, b, d, values[1])
            or on_segment(c, d, a, values[2]) or on_segment(c, d, b, values[3]))


def _triangulate_planar_hole(vertices, boundary_loop):
    """Triangulate a bounded simple planar loop opposite its surface boundary."""
    if not 3 <= len(boundary_loop) <= MAX_HOLE_VERTICES:
        return None
    points = [vertices[index] for index in boundary_loop]
    origin = points[0]
    normal3 = [0.0, 0.0, 0.0]
    for current, following in zip(points, points[1:] + points[:1]):
        normal3[0] += (current[1] - following[1]) * (current[2] + following[2])
        normal3[1] += (current[2] - following[2]) * (current[0] + following[0])
        normal3[2] += (current[0] - following[0]) * (current[1] + following[1])
    length = math.hypot(*normal3)
    extent = max(max(point[axis] for point in points) - min(point[axis] for point in points)
                 for axis in range(3))
    if not length or not math.isfinite(length) or not extent:
        return None
    unit = tuple(value / length for value in normal3)
    planar_tolerance = max(1e-6, extent * 1e-5)
    if any(abs(sum((point[axis] - origin[axis]) * unit[axis] for axis in range(3))) > planar_tolerance
           for point in points):
        return None
    drop = max(range(3), key=lambda axis: abs(unit[axis]))
    axes = [axis for axis in range(3) if axis != drop]
    projected = [(point[axes[0]], point[axes[1]]) for point in points]
    epsilon = max(1e-12, extent * extent * 1e-12)
    area = sum(projected[i][0] * projected[(i + 1) % len(points)][1]
               - projected[(i + 1) % len(points)][0] * projected[i][1]
               for i in range(len(points)))
    if abs(area) <= epsilon:
        return None
    for first in range(len(points)):
        a, b = projected[first], projected[(first + 1) % len(points)]
        for second in range(first + 1, len(points)):
            if second == first or second == (first + 1) % len(points) or (second + 1) % len(points) == first:
                continue
            if _segments_touch(a, b, projected[second], projected[(second + 1) % len(points)], epsilon):
                return None

    # The cap boundary must oppose the existing mesh boundary direction.
    cap_loop = list(reversed(boundary_loop))
    projected = list(reversed(projected))
    winding = 1 if area < 0 else -1
    remaining = list(range(len(cap_loop)))
    triangles = []
    while len(remaining) > 3:
        ear = None
        for position, current in enumerate(remaining):
            previous = remaining[position - 1]
            following = remaining[(position + 1) % len(remaining)]
            a, b, c = projected[previous], projected[current], projected[following]
            if _cross2(a, b, c) * winding <= epsilon:
                continue
            blocked = False
            for candidate in remaining:
                if candidate in (previous, current, following):
                    continue
                point = projected[candidate]
                sides = (_cross2(a, b, point) * winding,
                         _cross2(b, c, point) * winding,
                         _cross2(c, a, point) * winding)
                if min(sides) >= -epsilon:
                    blocked = True
                    break
            if not blocked:
                ear = position
                triangles.append((cap_loop[previous], cap_loop[current], cap_loop[following]))
                break
        if ear is None:
            return None
        remaining.pop(ear)
    final = tuple(cap_loop[index] for index in remaining)
    if abs(_cross2(*(projected[index] for index in remaining))) <= epsilon:
        return None
    triangles.append(final)
    return triangles


def normal(points):
    a, b, c = points
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
    length = math.hypot(*cross)
    if not length or not math.isfinite(length):
        raise ValueError("Edit would produce a degenerate triangle")
    return tuple(x / length for x in cross)


def orient_faces(vertices, faces, progress, cancelled):
    """Make face winding consistent and orient closed components outward."""
    owners = defaultdict(list)
    for face_index, face in enumerate(faces):
        for a, b in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
            owners[tuple(sorted((a, b)))].append((face_index, a < b))
    if any(len(entries) > 2 for entries in owners.values()):
        raise ValueError("Cannot orient a mesh with nonmanifold edges")

    adjacent = [[] for _ in faces]
    boundary_faces = set()
    for entries in owners.values():
        if len(entries) == 1:
            boundary_faces.add(entries[0][0])
        else:
            (left, left_forward), (right, right_forward) = entries
            must_differ = left_forward == right_forward
            adjacent[left].append((right, must_differ))
            adjacent[right].append((left, must_differ))

    flips = [None] * len(faces)
    components = []
    for start in range(len(faces)):
        if flips[start] is not None:
            continue
        flips[start] = False
        stack = [start]
        component = []
        while stack:
            current = stack.pop()
            component.append(current)
            if len(component) % 1024 == 0:
                if cancelled():
                    raise Cancelled()
                progress(min(0.55, 0.1 + 0.45 * len(component) / len(faces)))
            for following, must_differ in adjacent[current]:
                expected = flips[current] ^ must_differ
                if flips[following] is None:
                    flips[following] = expected
                    stack.append(following)
                elif flips[following] != expected:
                    raise ValueError("Mesh winding constraints are contradictory")
        components.append(component)

    oriented = [((face[0], face[2], face[1]) if flips[index] else face)
                for index, face in enumerate(faces)]
    closed_components = 0
    changed = sum(flips)
    for component in components:
        if any(index in boundary_faces for index in component):
            continue
        closed_components += 1
        points = [vertices[vertex] for index in component for vertex in oriented[index]]
        origin = points[0]
        extent = max(max(point[axis] for point in points) - min(point[axis] for point in points)
                     for axis in range(3))
        if not math.isfinite(extent) or extent <= 0:
            raise ValueError("Closed component has no measurable volume")
        volume = 0.0
        for index in component:
            a, b, c = (tuple((vertices[vertex][axis] - origin[axis]) / extent for axis in range(3))
                       for vertex in oriented[index])
            volume += (a[0] * (b[1] * c[2] - b[2] * c[1])
                       + a[1] * (b[2] * c[0] - b[0] * c[2])
                       + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        if not math.isfinite(volume) or abs(volume) <= 1e-12:
            raise ValueError("Closed component has no reliable signed volume")
        if volume < 0:
            for index in component:
                oriented[index] = (oriented[index][0], oriented[index][2], oriented[index][1])
                changed += 1 if not flips[index] else -1
    return oriented, changed, closed_components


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
    unfilled = 0
    reoriented = 0
    closed_components = 0
    max_displacement = None
    rms_displacement = None
    if operation == "orient_stl":
        faces, reoriented, closed_components = orient_faces(vertices, faces, progress, cancelled)
    elif operation == "smooth_stl":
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
        deviations = [math.dist(point, clustered[mapping[index]])
                      for index, point in enumerate(vertices)]
        max_displacement = max(deviations, default=0.0)
        rms_displacement = math.sqrt(math.fsum(value * value for value in deviations) / len(deviations))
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
        boundary_edges = [directions[0] for directions in edges.values() if len(directions) == 1]
        boundary = defaultdict(set)
        outgoing, incoming = defaultdict(list), defaultdict(list)
        for a, b in boundary_edges:
            boundary[a].add(b)
            boundary[b].add(a)
            outgoing[a].append(b)
            incoming[b].append(a)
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
            if (not 3 <= len(component) <= MAX_HOLE_VERTICES
                    or any(len(boundary[v]) != 2 or len(outgoing[v]) != 1 or len(incoming[v]) != 1
                           for v in component)):
                unfilled += 1
                continue
            loop, current = [], start
            while current not in loop and len(loop) <= len(component):
                loop.append(current)
                current = outgoing[current][0]
                if current == start:
                    break
            if current != start or len(loop) != len(component):
                unfilled += 1
                continue
            cap = _triangulate_planar_hole(vertices, loop)
            if not cap or any(frozenset(face) in existing for face in cap):
                unfilled += 1
                continue
            try:
                for face in cap:
                    normal([vertices[v] for v in face])
            except ValueError:
                unfilled += 1
                continue
            for face in cap:
                faces.append(face)
                attributes.append(0)
                existing.add(frozenset(face))
            added += len(cap)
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
    result = {**checked, "added_triangles": added, "removed_triangles": removed,
              "unfilled_holes": unfilled, "reoriented_faces": reoriented,
              "closed_components": closed_components, "format": "stl"}
    if max_displacement is not None:
        result["max_vertex_displacement"] = max_displacement
        result["rms_vertex_displacement"] = rms_displacement
    return result
